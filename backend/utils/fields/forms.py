from __future__ import annotations

from typing import TYPE_CHECKING, Any

from django import forms
from django.core.validators import EMPTY_VALUES

from utils.date_utils import local_end_of_day, local_start_of_day

if TYPE_CHECKING:
    import datetime
    from collections.abc import Sequence

    from django.db import models


__all__ = [
    "SplitDateTimeWithDefaultTimeField",
    "TextChoicesFormField",
    "TextMultipleChoiceFormField",
    "TimezoneAwareDateField",
]


class TimezoneAwareDateField(forms.DateField):
    def __init__(self, **kwargs: Any) -> None:
        self.use_end_of_day = kwargs.pop("use_end_of_day", False)
        super().__init__(**kwargs)

    def to_python(self, value: datetime.date | datetime.datetime | str | None) -> datetime.datetime | None:
        date = super().to_python(value)

        if date is None:
            return None

        if self.use_end_of_day:
            return local_end_of_day(date)
        return local_start_of_day(date)


class SplitDateTimeWithDefaultTimeField(forms.SplitDateTimeField):
    """A split date and time field where an empty time becomes the default time. The date is still required."""

    def __init__(self, *, default_time: datetime.time, **kwargs: Any) -> None:
        self.default_time = default_time
        super().__init__(require_all_fields=False, **kwargs)
        time_field = self.fields[1]
        time_field.required = False

    def compress(self, data_list: Sequence[Any] | None) -> datetime.datetime | None:
        if not data_list:
            return super().compress(None)

        date, time = data_list
        if date not in EMPTY_VALUES and time in EMPTY_VALUES:
            time = self.default_time

        return super().compress((date, time))


class TextChoicesFieldMixin:
    def __init__(self, enum: type[models.TextChoices], **kwargs: Any) -> None:
        self.enum = enum
        kwargs["choices"] = enum.choices
        super().__init__(**kwargs)


class TextChoicesFormField(TextChoicesFieldMixin, forms.ChoiceField):
    """Custom field for handling enums better in GraphQL filters."""


class TextMultipleChoiceFormField(TextChoicesFieldMixin, forms.MultipleChoiceField):
    """Same as `TextChoicesField` but supports multiple choices."""
