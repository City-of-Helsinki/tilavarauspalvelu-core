from __future__ import annotations

import datetime
from typing import Any

from django import forms
from django.contrib.admin import widgets
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _
from django.utils.translation import pgettext_lazy
from tinymce.widgets import TinyMCE

from tilavarauspalvelu.enums import ApplicationRoundStatusChoice
from tilavarauspalvelu.models import ApplicationRound, ReservationUnit
from tilavarauspalvelu.services.pricing.application_round_options import check_application_round_change
from tilavarauspalvelu.services.pricing.application_round_payments import find_paid_reservation_unit_pks
from utils.date_utils import utc_datetime
from utils.fields.forms import SplitDateTimeWithDefaultTimeField
from utils.utils import only_django_validation_errors


class ApplicationRoundAdminForm(forms.ModelForm):
    status = forms.CharField(
        widget=forms.TextInput(attrs={"class": "readonly", "disabled": True, "required": False}),
        required=False,
        disabled=True,
        label=_("Status"),
        help_text=_(
            "%(upcoming)s: Applications cannot yet be made in the round. <br>"
            "%(open)s: Applications can be made in the round. <br>"
            "%(in_allocation)s: Applications in the round are being allocated. <br>"
            "%(handled)s: All application have been allocated. <br>"
            "%(results_sent)s: All application results have been sent to users. <br>"
        )
        % {
            "upcoming": ApplicationRoundStatusChoice.UPCOMING.label,
            "open": ApplicationRoundStatusChoice.OPEN.label,
            "in_allocation": ApplicationRoundStatusChoice.IN_ALLOCATION.label,
            "handled": ApplicationRoundStatusChoice.HANDLED.label,
            "results_sent": ApplicationRoundStatusChoice.RESULTS_SENT.label,
        },
    )

    confirmation_deadline = SplitDateTimeWithDefaultTimeField(
        default_time=datetime.time(23, 59),
        widget=widgets.AdminSplitDateTime(),
        required=False,
        label=_("Confirmation deadline"),
        help_text=_(
            "Applicants must confirm their paid applications by this date and time. "
            "If the time is empty, it is 23:59. Required before the results of a paid round are sent."
        ),
    )

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        instance: ApplicationRound | None = kwargs.get("instance")
        if instance:
            kwargs.setdefault("initial", {})
            kwargs["initial"]["status"] = ApplicationRoundStatusChoice(instance.status).label
        reservation_units_field: forms.ModelMultipleChoiceField = self.base_fields["reservation_units"]  # type: ignore[assignment]
        reservation_units_field.queryset = ReservationUnit.objects.select_related("unit").all()
        self.base_fields["terms_of_use"].required = True
        super().__init__(*args, **kwargs)

    def clean(self) -> dict[str, Any]:
        super().clean()
        cleaned_data = self.cleaned_data

        if self.instance.pk is not None and "application_form" in self.changed_data:
            self.validate_application_form_can_change()

        reservation_units = cleaned_data.get("reservation_units")
        if reservation_units is not None:
            saved_reservation_unit_pks: set[int] = set()
            if self.instance.pk is not None:
                saved_reservation_unit_pks = set(self.instance.reservation_units.values_list("pk", flat=True))

            for reservation_unit in reservation_units:
                if reservation_unit.pk in saved_reservation_unit_pks:
                    continue

                try:
                    with only_django_validation_errors():
                        reservation_unit.validators.validate_can_be_added_to_application_round()
                except ValidationError as error:
                    self.add_error("reservation_units", error)

        price_option_fields = {"reservation_units", "reservation_period_begin_date", "reservation_period_end_date"}
        if self.instance.pk is not None and not price_option_fields.intersection(self.changed_data):
            return cleaned_data

        reservation_units = cleaned_data.get("reservation_units")
        period_begin = cleaned_data.get("reservation_period_begin_date")
        period_end = cleaned_data.get("reservation_period_end_date")
        if reservation_units is None or period_begin is None or period_end is None:
            return cleaned_data

        self.validate_not_mixed_paid_and_free(
            reservation_units=list(reservation_units),
            period_begin=period_begin,
            period_end=period_end,
        )

        errors = check_application_round_change(
            application_round_pk=self.instance.pk,
            reservation_unit_pks=[reservation_unit.pk for reservation_unit in reservation_units],
            period_begin=period_begin,
            period_end=period_end,
        )
        if errors:
            raise ValidationError([error.message for error in errors])

        return cleaned_data

    def validate_not_mixed_paid_and_free(
        self,
        *,
        reservation_units: list[ReservationUnit],
        period_begin: datetime.date,
        period_end: datetime.date,
    ) -> None:
        # This runs only when the round is saved here. A later pricing change can still make a saved round mixed.
        # TILA-4781 adds support for rounds with both paid and free reservation units.
        paid_pks = find_paid_reservation_unit_pks(
            reservation_unit_pks=[reservation_unit.pk for reservation_unit in reservation_units],
            period_begin=period_begin,
            period_end=period_end,
        )
        paid_names = sorted(unit.name for unit in reservation_units if unit.pk in paid_pks)
        free_names = sorted(unit.name for unit in reservation_units if unit.pk not in paid_pks)
        if not paid_names or not free_names:
            return

        msg = _(
            "An application round cannot have both paid and free reservation units. "
            "Paid in the reservation period: %(paid)s. Free in the reservation period: %(free)s."
        ) % {"paid": ", ".join(paid_names), "free": ", ".join(free_names)}
        self.add_error("reservation_units", msg)

    def validate_application_form_can_change(self) -> None:
        # The required fields of an application depend on the form, so draft applications must not see it change.
        if self.instance.application_period_begins_at <= utc_datetime():
            msg = _("Application form cannot be changed after the application period has begun.")
            self.add_error("application_form", msg)
            return

        if self.instance.applications.exists():
            msg = _("Application form cannot be changed when the application round has applications.")
            self.add_error("application_form", msg)

    class Meta:
        model = ApplicationRound
        fields: list[str] = []  # Use fields from ModelAdmin
        widgets = {
            "criteria": TinyMCE(),
            "notes_when_applying": TinyMCE(),
        }
        labels = {
            "name": _("Name"),
            "name_fi": _("Name (Finnish)"),
            "name_en": _("Name (English)"),
            "name_sv": _("Name (Swedish)"),
            "reservation_units": _("Reservation units"),
            "application_period_begins_at": _("Application period begin date and time"),
            "application_period_ends_at": _("Application period end date and time"),
            "reservation_period_begin_date": _("Reservation period begin date"),
            "reservation_period_end_date": _("Reservation period end date"),
            "public_display_begins_at": _("Public display begin date and time"),
            "public_display_ends_at": _("Public display end date and time"),
            "handled_at": _("Handled date"),
            "sent_at": _("Sent date"),
            "subscription_merchant": _("Subscription merchant"),
            "purposes": _("IntendedUses"),
            "application_form": _("Application form"),
            "terms_of_use": pgettext_lazy("ApplicationRound", "Terms of use"),
            "criteria": _("Application criteria"),
            "criteria_fi": _("Application criteria (Finnish)"),
            "criteria_en": _("Application criteria (English)"),
            "criteria_sv": _("Application criteria (Swedish)"),
            "notes_when_applying": _("Notes when applying"),
            "notes_when_applying_fi": _("Notes when applying (Finnish)"),
            "notes_when_applying_en": _("Notes when applying (English)"),
            "notes_when_applying_sv": _("Notes when applying (Swedish)"),
        }
        help_texts = {
            "name": _("Name that describes the application round."),
            "name_fi": _("Name that describes the application round in Finnish."),
            "name_en": _("Name that describes the application round in English."),
            "name_sv": _("Name that describes the application round in Swedish."),
            "reservation_units": _("Reservation units that can be applied for in this application round."),
            "application_period_begins_at": _("Start date and time of the period when application can be sent."),
            "application_period_ends_at": _("End date and time of the period when application can be sent."),
            "reservation_period_begin_date": _("Start date of the period to which the reservations will be made."),
            "reservation_period_end_date": _("End date of the period to which the reservations will be made."),
            "public_display_begins_at": _("Start date and time when application round is visible to public."),
            "public_display_ends_at": _("End date and time when application round is visible to public."),
            "handled_at": _("When the application round was handled."),
            "sent_at": _("When the application round applications were sent to applicants."),
            "subscription_merchant": _(
                "Payment merchant for the subscriptions of paid applications. "
                "Required before the results of a paid round are sent."
            ),
            "purposes": _("IntendedUses that are allowed in this application period."),
            "application_form": _(
                "Which application form is used in this application round. "
                "Cannot be changed after the application period has begun or when the round has applications."
            ),
            "terms_of_use": _("Terms of use for the application round."),
            "criteria": _("Application criteria for the application round."),
            "criteria_fi": _("Application criteria for the application round in Finnish."),
            "criteria_en": _("Application criteria for the application round in English."),
            "criteria_sv": _("Application criteria for the application round in Swedish."),
            "notes_when_applying": _("Text to show to applicants while they fill out their application."),
            "notes_when_applying_fi": _("Text to show to applicants while they fill out their application."),
            "notes_when_applying_en": _("Text to show to applicants while they fill out their application."),
            "notes_when_applying_sv": _("Text to show to applicants while they fill out their application."),
        }
