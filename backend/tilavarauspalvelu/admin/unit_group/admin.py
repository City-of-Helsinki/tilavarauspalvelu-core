from typing import TYPE_CHECKING

from django.contrib import admin
from django.db import models
from django.utils.translation import gettext_lazy as _
from modeltranslation.admin import TranslationAdmin

from tilavarauspalvelu.models import UnitGroup

if TYPE_CHECKING:
    from django.http import HttpRequest


__all__ = [
    "UnitGroupAdmin",
]


@admin.register(UnitGroup)
class UnitGroupAdmin(TranslationAdmin):
    # Functions
    search_fields = ["name"]
    search_help_text = _("Search by name")

    # List
    list_display = [
        "name",
        "number_of_units",
        "is_archived",
    ]
    list_filter = ["is_archived"]
    ordering = ["name"]

    # Form
    fields = [
        "name",
        "units",
        "is_archived",
    ]
    filter_horizontal = ["units"]

    def get_queryset(self, request: HttpRequest) -> models.QuerySet:
        return (
            super()
            .get_queryset(request)
            .annotate(
                number_of_units=models.Count("units"),
            )
        )

    @admin.display(description=_("Number of units"), ordering="number_of_units")
    def number_of_units(self, obj: UnitGroup) -> int:
        return getattr(obj, "number_of_units", -1)
