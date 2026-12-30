from typing import Any

from django import forms
from django.core.exceptions import ValidationError

from tilavarauspalvelu.admin.helpers import hide_archived_options
from tilavarauspalvelu.models import PriceOption
from tilavarauspalvelu.services.pricing.application_round_options import check_price_option_change_keeps_round_options

__all__ = [
    "PriceOptionAdminForm",
]


class PriceOptionAdminForm(forms.ModelForm):
    instance: PriceOption

    class Meta:
        model = PriceOption
        fields: list[str] = []  # Use fields from ModelAdmin

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        hide_archived_options(self, field_names=["unit_group"])

    def clean(self) -> dict[str, Any]:
        super().clean()
        cleaned_data = self.cleaned_data

        round_option_fields = {"unit_group", "is_active"}
        if self.instance.pk is not None and not round_option_fields.intersection(self.changed_data):
            return cleaned_data

        unit_group = cleaned_data.get("unit_group")
        if unit_group is None:
            return cleaned_data

        changed_option = PriceOption(
            pk=self.instance.pk,
            name=cleaned_data.get("name_fi") or self.instance.name,
            unit_group=unit_group,
            is_active=cleaned_data.get("is_active", False),
        )
        errors = check_price_option_change_keeps_round_options(changed_option)
        if errors:
            raise ValidationError([error.message for error in errors])

        return cleaned_data
