from __future__ import annotations

from typing import TYPE_CHECKING

from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from tilavarauspalvelu.models import FeatureFlag

if TYPE_CHECKING:
    from django.http import HttpRequest


@admin.register(FeatureFlag)
class FeatureFlagAdmin(admin.ModelAdmin):
    # List
    list_display = [
        "name",
        "note",
        "state",
        "active_for_everyone_from",
        "active_for_superusers",
        "updated_at",
    ]
    list_editable = [
        "state",
    ]
    search_fields = [
        "name",
        "note",
    ]
    list_filter = [
        "state",
    ]

    # Form
    fieldsets = [
        (
            None,
            {
                "fields": [
                    "name",
                    "note",
                    "state",
                    "active_for_everyone_from",
                ],
            },
        ),
        (
            _("Users"),
            {
                "fields": [
                    "active_for_superusers",
                    "users",
                ],
            },
        ),
        (
            None,
            {
                "fields": [
                    "created_at",
                    "updated_at",
                ],
            },
        ),
    ]
    readonly_fields = [
        "name",
        "created_at",
        "updated_at",
    ]
    autocomplete_fields = [
        "users",
    ]

    # Flags are created on their first read in the code, from the names in 'FeatureFlagName'.
    def has_add_permission(self, request: HttpRequest) -> bool:
        return False
