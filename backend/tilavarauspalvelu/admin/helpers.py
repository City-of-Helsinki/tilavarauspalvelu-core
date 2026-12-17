from typing import TYPE_CHECKING

from django import forms
from django.contrib import admin
from django.db import models

if TYPE_CHECKING:
    from collections.abc import Iterable

    from django.http import HttpRequest
    from django.urls import URLPattern


class ImmutableModelAdmin(admin.ModelAdmin):
    """Base class for admin.ModelAdmin classes that should not allow adding, changing or deleting objects."""

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: models.Model | None = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: models.Model | None = None) -> bool:
        return False

    def get_urls(self) -> list[URLPattern]:
        urls = super().get_urls()
        urls.pop(1)  # Remove the /add/ view URL
        urls.pop(2)  # Remove the /delete/ view URL
        return urls


def hide_archived_options(form: forms.BaseModelForm, *, field_names: Iterable[str]) -> None:
    """
    Hide archived rows from the options of the given select fields.
    The values that the object has now stay as options, so that the form can still be saved without changing them.
    """
    for field_name in field_names:
        field = form.fields.get(field_name)
        # Read-only fields are not in the form.
        if not isinstance(field, forms.ModelChoiceField) or field.queryset is None:
            continue

        current_value = form.initial.get(field_name)
        if current_value is None:
            current_values = []
        elif isinstance(current_value, list | tuple | models.QuerySet):
            current_values = list(current_value)
        else:
            current_values = [current_value]

        current_pks = [value.pk if isinstance(value, models.Model) else value for value in current_values]
        field.queryset = field.queryset.filter(models.Q(is_archived=False) | models.Q(pk__in=current_pks))
