from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

from django.db import models
from django.utils.translation import gettext_lazy as _
from lazy_managers import LazyModelAttribute, LazyModelManager

if TYPE_CHECKING:
    from lazy_managers import LazyAttribute

    from tilavarauspalvelu.models import PriceOption, PricingGroup, Unit, UnitRole
    from tilavarauspalvelu.models._base import ManyToManyRelatedManager, OneToManyRelatedManager
    from tilavarauspalvelu.models.price_option.queryset import PriceOptionQuerySet
    from tilavarauspalvelu.models.pricing_group.queryset import PricingGroupQuerySet
    from tilavarauspalvelu.models.unit.queryset import UnitQuerySet
    from tilavarauspalvelu.models.unit_role.queryset import UnitRoleQuerySet

    from .actions import UnitGroupActions
    from .queryset import UnitGroupManager
    from .validators import UnitGroupValidator


__all__ = [
    "UnitGroup",
]


class UnitGroup(models.Model):
    name = models.CharField(max_length=255)
    is_used_for_pricing = models.BooleanField(default=False)

    units: ManyToManyRelatedManager[Unit, UnitQuerySet] = models.ManyToManyField(  # type: ignore[assignment]
        "tilavarauspalvelu.Unit",
        related_name="unit_groups",
    )

    # Translated field hints
    name_fi: str | None
    name_sv: str | None
    name_en: str | None

    objects: ClassVar[UnitGroupManager] = LazyModelManager.new()
    actions: LazyAttribute[UnitGroupActions] = LazyModelAttribute.new()
    validators: LazyAttribute[UnitGroupValidator] = LazyModelAttribute.new()

    unit_roles: ManyToManyRelatedManager[UnitRole, UnitRoleQuerySet]
    pricing_groups: OneToManyRelatedManager[PricingGroup, PricingGroupQuerySet]
    price_options: OneToManyRelatedManager[PriceOption, PriceOptionQuerySet]

    class Meta:
        db_table = "unit_group"
        base_manager_name = "objects"
        verbose_name = _("unit group")
        verbose_name_plural = _("unit groups")
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["is_used_for_pricing"],
                condition=models.Q(is_used_for_pricing=True),
                name="unit_group_unique_is_used_for_pricing",
                violation_error_message=_("Only one unit group can be used for pricing."),
            ),
        ]

    def __str__(self) -> str:
        return self.name
