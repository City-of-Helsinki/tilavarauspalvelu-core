from typing import Any

from django import forms

from tilavarauspalvelu.admin.helpers import hide_archived_options
from tilavarauspalvelu.enums import UserRoleChoice
from tilavarauspalvelu.models import UnitRole

__all__ = [
    "UnitRoleAdminForm",
]


class UnitRoleAdminForm(forms.ModelForm):
    class Meta:
        model = UnitRole
        fields: list[str] = []  # Use fields from ModelAdmin

    role = forms.ChoiceField(
        # Exclude NOTIFICATION_MANAGER from the role choices in the admin form
        choices=[role for role in UserRoleChoice.choices if role[0] != UserRoleChoice.NOTIFICATION_MANAGER],
        widget=forms.Select,
    )

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        hide_archived_options(self, field_names=["unit_groups"])
