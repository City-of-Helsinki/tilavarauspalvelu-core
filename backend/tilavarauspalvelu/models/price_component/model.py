from __future__ import annotations

import datetime
from typing import TYPE_CHECKING, ClassVar

from django.db import models
from django.utils.translation import gettext_lazy as _
from django_nh3.models import Nh3CharField
from lazy_managers import LazyModelAttribute, LazyModelManager

from tilavarauspalvelu.enums import PriceComponentKind, PriceUnit
from tilavarauspalvelu.typing import error_codes
from utils.auditlog_util import AuditLogger
from utils.fields.model import TextChoicesField

if TYPE_CHECKING:
    from lazy_managers import LazyAttribute

    from .actions import PriceComponentActions
    from .queryset import PriceComponentManager
    from .validators import PriceComponentValidator


__all__ = [
    "PriceComponent",
]


class PriceComponent(models.Model):
    pricing_group = models.ForeignKey(
        "tilavarauspalvelu.PricingGroup",
        related_name="components",
        on_delete=models.CASCADE,
    )
    kind = TextChoicesField(enum=PriceComponentKind, default=PriceComponentKind.BASE)

    valid_from = models.DateField()
    valid_until = models.DateField(null=True, blank=True)  # Exclusive

    # Null means that the component applies to every price option.
    price_option = models.ForeignKey(
        "tilavarauspalvelu.PriceOption",
        related_name="price_components",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
    )

    # Gross amount, VAT included
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    price_unit = TextChoicesField(enum=PriceUnit)

    can_apply_for_discount = models.BooleanField(default=False)
    # Whether adjustment components can change the amount of this component. The adjustment kind is not built yet.
    is_adjustable = models.BooleanField(default=True)

    # Conditions. The component applies to a reservation only when every condition that is set matches it.
    min_total_duration = models.DurationField(null=True, blank=True)  # Inclusive
    max_total_duration = models.DurationField(null=True, blank=True)  # Exclusive

    material_price_description = Nh3CharField(
        blank=True,
        default="",
        max_length=1000,  # Double of the limit of 500 chars in order to accommodate HTML tags
    )

    tax_level = models.ForeignKey(
        "tilavarauspalvelu.TaxLevel",
        related_name="price_components",
        on_delete=models.PROTECT,
    )
    # The SAP material of the price, when it is paid online. A price that is paid on site is not in SAP.
    sales_item = models.ForeignKey(
        "tilavarauspalvelu.SalesItem",
        related_name="price_components",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
    )

    # Translated field hints
    material_price_description_fi: str | None
    material_price_description_en: str | None
    material_price_description_sv: str | None

    objects: ClassVar[PriceComponentManager] = LazyModelManager.new()
    actions: LazyAttribute[PriceComponentActions] = LazyModelAttribute.new()
    validators: LazyAttribute[PriceComponentValidator] = LazyModelAttribute.new()

    class Meta:
        db_table = "price_component"
        base_manager_name = "objects"
        verbose_name = _("price component")
        verbose_name_plural = _("price components")
        ordering = ["pricing_group", "valid_from", "pk"]
        constraints = [
            models.CheckConstraint(
                name="price_component_amount_not_negative",
                condition=models.Q(amount__gte=0),
                violation_error_message="Amount cannot be negative.",
                violation_error_code=error_codes.PRICE_COMPONENT_AMOUNT_NEGATIVE,
            ),
            models.CheckConstraint(
                name="price_component_valid_from_before_valid_until",
                condition=models.Q(valid_until__isnull=True) | models.Q(valid_from__lt=models.F("valid_until")),
                violation_error_message="Valid from must be before valid until.",
                violation_error_code=error_codes.PRICE_COMPONENT_VALID_UNTIL_NOT_AFTER_VALID_FROM,
            ),
            # Staff can raise the price of a reservation only when the customer has applied for a discount.
            # A free price has no sales item, so it cannot be paid online if its price is raised.
            models.CheckConstraint(
                name="price_component_discount_only_when_paid",
                condition=models.Q(can_apply_for_discount=False) | models.Q(amount__gt=0),
                violation_error_message="A free price component cannot allow applying for a discount.",
                violation_error_code=error_codes.PRICE_COMPONENT_DISCOUNT_WHEN_FREE,
            ),
            models.CheckConstraint(
                name="price_component_base_is_adjustable",
                condition=~models.Q(kind=PriceComponentKind.BASE) | models.Q(is_adjustable=True),
                violation_error_message="A base component must be adjustable.",
                violation_error_code=error_codes.PRICE_COMPONENT_BASE_NOT_ADJUSTABLE,
            ),
            models.CheckConstraint(
                name="price_component_total_duration_positive",
                condition=(
                    (models.Q(min_total_duration__isnull=True) | models.Q(min_total_duration__gt=datetime.timedelta(0)))
                    & (
                        models.Q(max_total_duration__isnull=True)
                        | models.Q(max_total_duration__gt=datetime.timedelta(0))
                    )
                ),
                violation_error_message="Total duration conditions must be greater than zero.",
                violation_error_code=error_codes.PRICE_COMPONENT_TOTAL_DURATION_NOT_POSITIVE,
            ),
            models.CheckConstraint(
                name="price_component_min_total_duration_before_max",
                condition=(
                    models.Q(min_total_duration__isnull=True)
                    | models.Q(max_total_duration__isnull=True)
                    | models.Q(min_total_duration__lt=models.F("max_total_duration"))
                ),
                violation_error_message="Minimum total duration must be less than maximum total duration.",
                violation_error_code=error_codes.PRICE_COMPONENT_MIN_TOTAL_DURATION_NOT_BEFORE_MAX,
            ),
            # Only one base component per price option can be active at a time,
            # so a condition cannot choose between them.
            models.CheckConstraint(
                name="price_component_base_has_no_conditions",
                condition=(
                    ~models.Q(kind=PriceComponentKind.BASE)
                    | models.Q(min_total_duration__isnull=True, max_total_duration__isnull=True)
                ),
                violation_error_message="A base component cannot have conditions.",
                violation_error_code=error_codes.PRICE_COMPONENT_BASE_HAS_CONDITIONS,
            ),
            models.CheckConstraint(
                name="price_component_surcharge_with_total_duration_is_fixed",
                condition=(
                    ~models.Q(kind=PriceComponentKind.SURCHARGE)
                    | models.Q(min_total_duration__isnull=True, max_total_duration__isnull=True)
                    | models.Q(price_unit=PriceUnit.FIXED)
                ),
                violation_error_message="A surcharge with a total duration condition must have a fixed price.",
                violation_error_code=error_codes.PRICE_COMPONENT_TOTAL_DURATION_SURCHARGE_NOT_FIXED,
            ),
        ]

    def __str__(self) -> str:
        return f"{self.kind} {self.amount} {self.price_unit} from {self.valid_from}"


AuditLogger.register(PriceComponent)
