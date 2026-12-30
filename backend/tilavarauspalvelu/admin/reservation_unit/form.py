import datetime
import json
from typing import TYPE_CHECKING, Any

from django import forms
from django.contrib import admin
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.forms.formsets import DELETION_FIELD_NAME
from django.forms.models import BaseInlineFormSet
from django.urls import reverse
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _
from subforms.fields import DynamicArrayField
from tinymce.widgets import TinyMCE

from tilavarauspalvelu.admin.helpers import hide_archived_options
from tilavarauspalvelu.enums import AccessType, ReservationKind
from tilavarauspalvelu.integrations.keyless_entry import PindoraClient
from tilavarauspalvelu.models import (
    PriceComponent,
    PricingGroup,
    ReservationUnit,
    ReservationUnitAccessType,
    ReservationUnitPricingGroup,
)
from tilavarauspalvelu.services.pricing.sales_items import validate_sales_items_for_payment_type
from utils.date_utils import local_date
from utils.external_service.errors import ExternalServiceError
from utils.utils import only_django_validation_errors

if TYPE_CHECKING:
    from django.http import HttpRequest


# Access type


class ReservationUnitAccessTypeForm(forms.ModelForm):
    instance: ReservationUnitAccessType

    class Meta:
        model = ReservationUnitAccessType
        fields: list[str] = []  # Use fields from Inline
        labels = {
            "access_type": _("Access type"),
            "begin_date": _("Access type begin date"),
        }
        help_texts = {
            "access_type": _("How is the reservee able to enter the space in their reservation unit?"),
            "begin_date": _("Begin date of this access type"),
        }

    @only_django_validation_errors()
    def clean(self) -> None:
        cleaned_data = super().clean()
        if not cleaned_data:
            return

        editing: bool = getattr(self.instance, "pk", None) is not None

        if editing and cleaned_data.get(DELETION_FIELD_NAME, False):
            self.validate_deletion()
            return

        access_type: str = cleaned_data["access_type"]
        begin_date: datetime.date = cleaned_data["begin_date"]
        reservation_unit: ReservationUnit = cleaned_data["reservation_unit"]

        if editing:
            self.instance.validators.validate_not_past(begin_date)
            self.instance.validators.validate_not_moved_to_past(begin_date)
        else:
            ReservationUnitAccessType.validators.validate_new_not_in_past(begin_date)

        if reservation_unit.pk is None:
            ReservationUnitAccessType.validators.validate_not_access_code(access_type)

        need_to_check_pindora = access_type == AccessType.ACCESS_CODE and (
            not editing or self.instance.access_type != AccessType.ACCESS_CODE
        )

        if need_to_check_pindora:
            try:
                PindoraClient.get_reservation_unit(reservation_unit)
            except ExternalServiceError as error:
                self.add_error("access_type", str(error))
                return

    def validate_deletion(self) -> None:
        self.instance.validators.validate_deleted_not_active_or_past()


class ReservationUnitAccessTypeFormSet(BaseInlineFormSet):
    form = ReservationUnitAccessTypeForm
    instance: ReservationUnit

    def clean(self) -> None:
        today = local_date()
        only_begun = (True for form in self.forms if form.cleaned_data.get("begin_date", datetime.date.max) <= today)
        has_active = next(only_begun, None) is not None
        if not has_active:
            msg = _("At least one active access type is required.")
            raise ValidationError(msg)

    @transaction.atomic
    def save(self, commit: bool = True) -> list[ReservationUnitAccessType]:  # noqa: FBT001, FBT002
        access_types = super().save(commit=commit)
        self.instance.actions.update_access_types_for_reservations()
        return access_types

    def _should_delete_form(self, form: ReservationUnitAccessTypeForm) -> bool:
        # Required so errors from `validate_deletion` are not ignored.
        return (not form.errors) and super()._should_delete_form(form)  # type: ignore[misc]


class ReservationUnitAccessTypeInline(admin.TabularInline):
    model = ReservationUnitAccessType
    fields = [
        "access_type",
        "begin_date",
    ]
    form = ReservationUnitAccessTypeForm
    formset = ReservationUnitAccessTypeFormSet
    show_change_link = True
    extra = 0


# Pricing


class PricingGroupOfReservationUnitInline(admin.TabularInline):
    """The pricing groups that the reservation unit uses. The prices are edited on the page of the pricing group."""

    model = ReservationUnitPricingGroup
    fields = (
        "pricing_group_link",
        "begins",
    )
    readonly_fields = fields
    ordering = ["begins"]
    extra = 0

    def has_add_permission(self, request: HttpRequest, obj: ReservationUnit | None = None) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: ReservationUnit | None = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: ReservationUnit | None = None) -> bool:
        return False

    @admin.display(description=PricingGroup._meta.verbose_name)
    def pricing_group_link(self, obj: ReservationUnitPricingGroup) -> str:
        url = reverse("admin:tilavarauspalvelu_pricinggroup_change", args=[obj.pricing_group_id])
        return format_html('<a href="{}">{}</a>', url, obj.pricing_group)


# Reservation unit


class ReservationUnitAdminForm(forms.ModelForm):
    instance: ReservationUnit

    access_type = forms.ChoiceField(choices=AccessType.choices, required=False)

    pindora_response = forms.CharField(
        widget=forms.Textarea(attrs={"disabled": True, "cols": "40", "rows": "1"}),
        required=False,
    )

    search_terms = DynamicArrayField(
        required=False,
        label=_("Search terms"),
        help_text=_(
            "Additional search terms that will bring up this reservation unit when making text searches "
            "in the customer UI. These terms should be added to make sure search results using text search in "
            "links from external sources work regardless of the UI language."
        ),
    )

    class Meta:
        model = ReservationUnit
        fields: list[str] = []  # Use fields from ModelAdmin
        widgets = {
            "description": TinyMCE(),
            "notes_when_applying": TinyMCE(),
            "reservation_pending_instructions": TinyMCE(),
            "reservation_confirmed_instructions": TinyMCE(),
            "reservation_cancelled_instructions": TinyMCE(),
        }
        labels = {
            "ext_uuid": _("External UUID"),
            "name": _("Name"),
            "name_fi": _("Name (Finnish)"),
            "name_en": _("Name (English)"),
            "name_sv": _("Name (Swedish)"),
            "description": _("Description"),
            "description_fi": _("Description (Finnish)"),
            "description_en": _("Description (English)"),
            "description_sv": _("Description (Swedish)"),
            "spaces": _("Spaces"),
            "resources": _("Resources"),
            "intended_uses": _("Intended uses"),
            "reservation_unit_type": _("Reservation unit type"),
            "equipments": _("Equipments"),
            "notes_when_applying": _("Notes when applying"),
            "notes_when_applying_fi": _("Notes when applying (Finnish)"),
            "notes_when_applying_en": _("Notes when applying (English)"),
            "notes_when_applying_sv": _("Notes when applying (Swedish)"),
            "payment_terms": _("Payment terms"),
            "cancellation_terms": _("Cancellation terms"),
            "service_specific_terms": _("Service specific terms"),
            "pricing_terms": _("Pricing terms"),
            "reservation_pending_instructions": _("Reservation pending instructions"),
            "reservation_pending_instructions_fi": _("Reservation pending instructions (Finnish)"),
            "reservation_pending_instructions_en": _("Reservation pending instructions (English)"),
            "reservation_pending_instructions_sv": _("Reservation pending instructions (Swedish)"),
            "reservation_confirmed_instructions": _("Reservation confirmed instructions"),
            "reservation_confirmed_instructions_fi": _("Reservation confirmed instructions (Finnish)"),
            "reservation_confirmed_instructions_en": _("Reservation confirmed instructions (English)"),
            "reservation_confirmed_instructions_sv": _("Reservation confirmed instructions (Swedish)"),
            "reservation_cancelled_instructions": _("Reservation cancelled instructions"),
            "reservation_cancelled_instructions_fi": _("Reservation cancelled instructions (Finnish)"),
            "reservation_cancelled_instructions_en": _("Reservation cancelled instructions (English)"),
            "reservation_cancelled_instructions_sv": _("Reservation cancelled instructions (Swedish)"),
            "unit": _("Unit"),
            "contact_information": _("Contact information"),
            "max_reservation_duration": _("Max reservation duration"),
            "min_reservation_duration": _("Min reservation duration"),
            "is_draft": _("Is draft"),
            "max_persons": _("Max persons"),
            "min_persons": _("Min persons"),
            "surface_area": _("Surface area"),
            "buffer_time_before": _("Buffer time before"),
            "buffer_time_after": _("Buffer time after"),
            "origin_hauki_resource": _("Origin hauki resource"),
            "cancellation_rule": _("Cancellation rule"),
            "reservation_start_interval": _("Reservation start interval"),
            "reservations_max_days_before": _("Reservations max days before"),
            "reservations_min_days_before": _("Reservations min days before"),
            "reservation_begins_at": _("Reservation begins"),
            "reservation_ends_at": _("Reservation ends"),
            "publish_begins_at": _("Publish begins"),
            "publish_ends_at": _("Publish ends"),
            "reservation_form": _("Reservation form"),
            "max_reservations_per_user": _("Max reservations per user"),
            "require_adult_reservee": _("Require adult reservee"),
            "require_reservation_handling": _("Require reservation handling"),
            "authentication": _("Authentication"),
            "reservation_kind": _("Reservation kind"),
            "reservation_block_whole_day": _("Reservation block whole day"),
            "is_archived": _("Is archived"),
            "rank": _("Order number"),
            "payment_type": _("Payment type"),
            "payment_merchant": _("Payment merchant"),
            "payment_accounting": _("Payment accounting"),
            "payment_product": _("Payment product"),
            "search_terms": _("Search terms"),
            "pindora_response": _("Pindora API response"),
        }
        help_texts = {
            "ext_uuid": _("ID for external systems to use"),
            "name": _("Name"),
            "name_fi": _("Name (Finnish)"),
            "name_en": _("Name (English)"),
            "name_sv": _("Name (Swedish)"),
            "description": _("Description"),
            "description_fi": _("Description (Finnish)"),
            "description_en": _("Description (English)"),
            "description_sv": _("Description (Swedish)"),
            "spaces": _("Spaces"),
            "resources": _("Resources"),
            "intended_uses": _("Intended uses"),
            "reservation_unit_type": _("Reservation unit type"),
            "equipments": _("Equipments"),
            "notes_when_applying": _("Notes when applying"),
            "notes_when_applying_fi": _("Notes when applying (Finnish)"),
            "notes_when_applying_en": _("Notes when applying (English)"),
            "notes_when_applying_sv": _("Notes when applying (Swedish)"),
            "payment_terms": _("Payment terms for the reservation unit."),
            "cancellation_terms": _("Cancellation terms for the reservation unit."),
            "service_specific_terms": _("Service specific terms for the reservation unit."),
            "pricing_terms": _("Pricing terms for the reservation unit."),
            "reservation_pending_instructions": _("Additional instructions for pending reservation"),
            "reservation_pending_instructions_fi": _("Additional instructions for pending reservation (Finnish)"),
            "reservation_pending_instructions_en": _("Additional instructions for pending reservation (English)"),
            "reservation_pending_instructions_sv": _("Additional instructions for pending reservation (Swedish)"),
            "reservation_confirmed_instructions": _("Additional instructions for confirmed reservation"),
            "reservation_confirmed_instructions_fi": _("Additional instructions for confirmed reservation (Finnish)"),
            "reservation_confirmed_instructions_en": _("Additional instructions for confirmed reservation (English)"),
            "reservation_confirmed_instructions_sv": _("Additional instructions for confirmed reservation (Swedish)"),
            "reservation_cancelled_instructions": _("Additional instructions for cancelled reservation"),
            "reservation_cancelled_instructions_fi": _("Additional instructions for cancelled reservations (Finnish)"),
            "reservation_cancelled_instructions_en": _("Additional instructions for cancelled reservations (English)"),
            "reservation_cancelled_instructions_sv": _("Additional instructions for cancelled reservations (Swedish)"),
            "unit": _("Unit"),
            "contact_information": _("Contact information"),
            "max_reservation_duration": _("Max reservation duration"),
            "min_reservation_duration": _("Min reservation duration"),
            "is_draft": _("Is this in draft state"),
            "max_persons": _("Maximum number of persons"),
            "min_persons": _("Minimum number of persons"),
            "surface_area": _("Surface area"),
            "buffer_time_before": _("Buffer time before reservation"),
            "buffer_time_after": _("Buffer time after reservation"),
            "origin_hauki_resource": _("Origin hauki resource"),
            "cancellation_rule": _("Cancellation rule"),
            "reservation_start_interval": _(
                "Determines the interval for the start time of the reservation. "
                "For example an interval of 15 minutes means a reservation can "
                "begin at minutes 15, 30, 60, or 90."
            ),
            "reservations_max_days_before": _("Minimum days before reservations can be made"),
            "reservations_min_days_before": _("Maximum number of days before reservations can be made"),
            "reservation_begins_at": _("Time when making reservations become possible for this reservation unit."),
            "reservation_ends_at": _("Time when making reservations become not possible for this reservation unit"),
            "publish_begins_at": _("Time after this reservation unit should be publicly visible in UI."),
            "publish_ends_at": _("Time after this reservation unit should not be publicly visible in UI."),
            "reservation_form": _("Which reservation form is used for this reservation unit?"),
            "max_reservations_per_user": _("Maximum number of active reservations per user"),
            "require_adult_reservee": _(
                "Do reservations to this reservation unit require the reservee to be a legal adult?",
            ),
            "require_reservation_handling": _(
                "Do reservations to this reservation unit need to be handled before they're confirmed."
            ),
            "authentication": _("Authentication required for reserving this reservation unit."),
            "reservation_kind": _("What kind of reservations are to be booked with this reservation unit."),
            "reservation_block_whole_day": _("Reservation block whole day"),
            "is_archived": _("Is reservation unit archived."),
            "rank": _("Order number to be use in api sorting."),
            "payment_merchant": _("Merchant used for payments"),
            "payment_accounting": _("Payment accounting information"),
            "payment_product": _("Product used for payments"),
            "search_terms": _(
                "Additional search terms that will bring up this reservation unit when making text searches "
                "in the customer UI. These terms should be added to make sure search results using text search in "
                "links from external sources work regardless of the UI language."
            ),
            "pindora_response": _("Response from Pindora API"),
        }

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)

        hide_archived_options(
            self,
            field_names=[
                "reservation_unit_type",
                "cancellation_rule",
                "equipments",
                "intended_uses",
                "payment_terms",
                "cancellation_terms",
                "service_specific_terms",
                "pricing_terms",
            ],
        )

        editing: bool = getattr(self.instance, "pk", None) is not None
        if not editing:
            return

        if self.instance.access_types.all().active_or_future().filter(access_type=AccessType.ACCESS_CODE).exists():
            pindora_field = self.fields["pindora_response"]
            pindora_field.initial = self.get_pindora_response(self.instance)
            pindora_field.widget.attrs.update({"cols": "100", "rows": "10"})

    def get_pindora_response(self, obj: ReservationUnit) -> str | None:
        try:
            response = PindoraClient.get_reservation_unit(reservation_unit=obj)
        except ExternalServiceError as error:
            return str(error)

        return json.dumps(response, default=str, indent=2)

    @only_django_validation_errors()
    def clean(self) -> None:
        cleaned_data = super().clean()
        if not cleaned_data:
            return

        if "payment_type" in self.changed_data:
            validate_sales_items_for_payment_type(
                reservation_unit=self.instance,
                payment_type=cleaned_data.get("payment_type"),
            )

        is_draft = cleaned_data.get("is_draft", False)
        reservation_kind = ReservationKind(cleaned_data["reservation_kind"])

        if self.instance.pk is not None:
            self.instance.validators.validate_not_removed_from_pending_application_rounds(
                is_draft=is_draft,
                is_archived=cleaned_data.get("is_archived", False),
                reservation_kind=reservation_kind,
            )

        if not is_draft and reservation_kind.allows_direct:
            cancellation_terms = cleaned_data.get("cancellation_terms")
            if not cancellation_terms:
                msg = _("Cancellation terms are required for direct booking")
                raise ValidationError({"cancellation_terms": msg})

            service_specific_terms = cleaned_data.get("service_specific_terms")
            if not service_specific_terms:
                msg = _("Service specific terms are required for direct booking")
                raise ValidationError({"service_specific_terms": msg})

            pricing_terms = cleaned_data.get("pricing_terms")
            if not pricing_terms and self._can_apply_for_discount():
                msg = _("Pricing terms are required for direct booking if the reservee can apply for free of charge")
                raise ValidationError({"pricing_terms": msg})

            payment_terms = cleaned_data.get("payment_terms")
            if not payment_terms and self._has_paid_price():
                msg = _("Payment terms are required for direct booking of paid reservation units")
                raise ValidationError({"payment_terms": msg})

    def _can_apply_for_discount(self) -> bool:
        """A price that is in effect today or in the future allows the reservee to apply for a discount."""
        if self.instance.pk is None:
            return False

        today = local_date()
        rows = list(self.instance.reservation_unit_pricing_groups.order_by("begins"))
        past_or_active_rows = [row for row in rows if row.begins <= today]
        current_rows = past_or_active_rows[-1:] + [row for row in rows if row.begins > today]

        return PriceComponent.objects.filter(
            models.Q(valid_until__isnull=True) | models.Q(valid_until__gt=today),
            pricing_group__in={row.pricing_group_id for row in current_rows},
            can_apply_for_discount=True,
        ).exists()

    def _has_paid_price(self) -> bool:
        """
        The reservation unit has a paid price that is in effect today or in the future.

        Only the pricing group in effect today and the future pricing groups count,
        and each one only for the time that the reservation unit uses it.
        """
        if self.instance.pk is None:
            return False

        today = local_date()
        rows = list(self.instance.reservation_unit_pricing_groups.order_by("begins"))
        past_or_active_rows = [row for row in rows if row.begins <= today]
        current_rows = past_or_active_rows[-1:] + [row for row in rows if row.begins > today]

        paid_components = list(
            PriceComponent.objects.filter(
                pricing_group_id__in={row.pricing_group_id for row in current_rows},
                amount__gt=0,
            )
        )

        for index, row in enumerate(current_rows):
            used_from = max(row.begins, today)
            next_row = current_rows[index + 1] if index + 1 < len(current_rows) else None
            used_until = next_row.begins if next_row is not None else None

            for component in paid_components:
                if component.pricing_group_id != row.pricing_group_id:
                    continue
                ends_after_use_begins = component.valid_until is None or component.valid_until > used_from
                begins_before_use_ends = used_until is None or component.valid_from < used_until
                if ends_after_use_begins and begins_before_use_ends:
                    return True

        return False
