import copy
from typing import Any

from django import forms
from django.contrib import admin
from django.core.exceptions import ValidationError
from django.forms.models import BaseInlineFormSet, inlineformset_factory
from modeltranslation.admin import TranslationStackedInline
from tinymce.widgets import TinyMCE

from tilavarauspalvelu.admin.helpers import hide_archived_options
from tilavarauspalvelu.enums import PaymentType
from tilavarauspalvelu.models import PriceComponent, PricingGroup, ReservationUnitPricingGroup
from tilavarauspalvelu.services.pricing.application_round_options import check_pricing_change_keeps_round_options
from tilavarauspalvelu.services.pricing.coverage import check_pricing_group_coverage
from tilavarauspalvelu.services.pricing.sales_items import check_sales_items_for_online_payments
from utils.utils import only_django_validation_errors

__all__ = [
    "PriceComponentInline",
    "PricingGroupAdminForm",
    "ReservationUnitPricingGroupInline",
]


RESERVATION_UNITS_PREFIX = "reservation_unit_pricing_groups"


class PricingGroupAdminForm(forms.ModelForm):
    instance: PricingGroup

    class Meta:
        model = PricingGroup
        fields: list[str] = []  # Use fields from ModelAdmin

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        hide_archived_options(self, field_names=["unit_group"])


class PriceComponentForm(forms.ModelForm):
    instance: PriceComponent

    class Meta:
        model = PriceComponent
        fields: list[str] = []  # Use fields from Inline
        widgets = {
            "material_price_description": TinyMCE(mce_attrs={"height": "150px"}),
        }

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        hide_archived_options(self, field_names=["tax_level", "sales_item"])


class PriceComponentFormSet(BaseInlineFormSet):
    """
    Apply the edit rules of the API to the components.
    Check the coverage of the whole pricing group, with the reservation unit rows of the same form.
    """

    form = PriceComponentForm
    instance: PricingGroup

    def clean(self) -> None:
        super().clean()
        if any(self.errors):
            return

        saved_components: dict[int, PriceComponent] = {}
        if self.instance.pk is not None:
            saved_components = {component.pk: component for component in self.instance.components.all()}

        components: list[PriceComponent] = []
        for form in self.forms:
            if not form.cleaned_data:
                continue

            component = form.instance
            saved_component = saved_components.get(component.pk)

            if self._should_delete_form(form):  # type: ignore[attr-defined]  # Not in the Django stubs.
                if saved_component is not None:
                    with only_django_validation_errors():
                        saved_component.validators.validate_can_delete()
                continue

            with only_django_validation_errors():
                if saved_component is None:
                    component.validators.validate_new_begins_in_future(has_saved_components=bool(saved_components))
                else:
                    saved_component.validators.validate_change(_with_changes(saved_component, form))
                component.validators.validate_sales_item_matches_tax_level()
                component.validators.validate_option_belongs_to_pricing_group_unit_group()
                if component.pk is None or "price_option" in form.changed_data:
                    component.validators.validate_option_is_active()

            components.append(component)

        reservation_unit_rows = self._reservation_unit_rows()
        errors = check_pricing_group_coverage(
            components=components,
            reservation_unit_begin_dates=[row.begins for row in reservation_unit_rows],
        )
        if errors:
            raise ValidationError([error.message for error in errors])

        sales_item_errors = check_sales_items_for_online_payments(
            components=components,
            online_reservation_unit_names=[
                row.reservation_unit.name
                for row in reservation_unit_rows
                if row.reservation_unit.payment_type in PaymentType.requires_verkkokauppa
            ],
        )
        if sales_item_errors:
            raise ValidationError([error.message for error in sales_item_errors])

        round_errors = check_pricing_change_keeps_round_options(
            pricing_group=self.instance,
            components=components,
            reservation_unit_rows=reservation_unit_rows,
        )
        if round_errors:
            raise ValidationError([error.message for error in round_errors])

    def _reservation_unit_rows(self) -> list[ReservationUnitPricingGroup]:
        reservation_unit_formset = ReservationUnitPricingGroupDataFormSet(
            data=self.data,
            instance=self.instance,
            prefix=RESERVATION_UNITS_PREFIX,
        )
        if not reservation_unit_formset.is_valid():
            # The reservation unit inline shows its own errors. Check against the saved rows meanwhile.
            if self.instance.pk is None:
                return []
            return list(self.instance.reservation_unit_pricing_groups.all())

        return [
            form.instance
            for form in reservation_unit_formset.forms
            if form.cleaned_data and not reservation_unit_formset._should_delete_form(form)  # type: ignore[attr-defined]  # noqa: SLF001
        ]


def _with_changes(saved_component: PriceComponent, form: forms.ModelForm[PriceComponent]) -> PriceComponent:
    """
    Copy the saved component with only the fields that the user changed.
    The form gives None for an empty translated text, and the saved component can have "" for it.
    """
    changed_component = copy.copy(saved_component)
    for field_name in form.changed_data:
        setattr(changed_component, field_name, getattr(form.instance, field_name))
    return changed_component


class PriceComponentInline(TranslationStackedInline):
    model = PriceComponent
    fields = [
        "kind",
        "valid_from",
        "valid_until",
        "price_option",
        "amount",
        "price_unit",
        "tax_level",
        "sales_item",
        "can_apply_for_discount",
        "material_price_description",
    ]
    form = PriceComponentForm
    formset = PriceComponentFormSet
    extra = 0


class ReservationUnitPricingGroupFormSet(BaseInlineFormSet):
    instance: PricingGroup

    def clean(self) -> None:
        super().clean()
        if any(self.errors):
            return

        reservation_unit_ids = [
            form.cleaned_data["reservation_unit"].pk
            for form in self.forms
            if form.cleaned_data and not self._should_delete_form(form)  # type: ignore[attr-defined]
        ]
        with only_django_validation_errors():
            self.instance.validators.validate_own_group_has_one_reservation_unit(reservation_unit_ids)


ReservationUnitPricingGroupDataFormSet = inlineformset_factory(
    parent_model=PricingGroup,
    model=ReservationUnitPricingGroup,
    fields=["reservation_unit", "begins"],
    extra=0,
)


class ReservationUnitPricingGroupInline(admin.TabularInline):
    model = ReservationUnitPricingGroup
    fields = [
        "reservation_unit",
        "begins",
    ]
    formset = ReservationUnitPricingGroupFormSet
    autocomplete_fields = ["reservation_unit"]
    extra = 0
