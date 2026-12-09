from typing import TYPE_CHECKING

import django.apps
import pytest
from lookup_property import L

from tilavarauspalvelu.enums import (
    ApplicationFormType,
    ApplicationStatusChoice,
    ApplicationSubscriptionStatus,
    ReservationCancelReasonChoice,
    ReservationKind,
    ReservationStateChoice,
)
from tilavarauspalvelu.management.commands.create_test_data import create_test_data
from tilavarauspalvelu.models import (
    Application,
    ApplicationRound,
    ApplicationSection,
    EmailMessage,
    PersonalInfoViewLog,
    PriceComponent,
    Reservation,
    ReservationStatistic,
    ReservationUnit,
    ReservationUnitImage,
    ReservationUnitPricing,
    TaxPercentage,
)
from tilavarauspalvelu.services.pricing.application_round_options import application_round_price_options
from utils.date_utils import local_date_of

if TYPE_CHECKING:
    from django.db import models
    from pytest_django import Settings

models_that_should_be_empty: list[type[models.Model]] = [
    EmailMessage,
    PersonalInfoViewLog,
    ReservationStatistic,
    ReservationUnitImage,
    # The old pricing models are not used. They are removed in TILA-4558.
    ReservationUnitPricing,
    TaxPercentage,
]


@pytest.mark.django_db
@pytest.mark.slow
def test_create_test_data(settings: Settings) -> None:
    settings.MOCK_VERKKOKAUPPA_API_ENABLED = False
    settings.UPDATE_RESERVATION_UNIT_THUMBNAILS = True

    all_models = list(django.apps.apps.app_configs["tilavarauspalvelu"].get_models())

    for model in all_models:
        assert not model._default_manager.exists(), f"Model {model.__name__} is not empty"

    create_test_data(flush=False, number_of_days_that_have_reservations=3)

    for model in all_models:
        if model in models_that_should_be_empty:
            continue
        assert model._default_manager.exists(), f"Model {model.__name__} is empty"

    paid_components_with_material_price = PriceComponent.objects.filter(amount__gt=0).exclude(
        material_price_description_fi=""
    )
    assert paid_components_with_material_price.exists()
    assert paid_components_with_material_price.filter(material_price_description_fi__contains="<ul>").exists()

    for application_round in ApplicationRound.objects.all():
        option_names = [option.name for option in application_round_price_options(application_round)]
        if application_round.application_form == ApplicationFormType.SPORTS_FORM:
            assert option_names == ["Aikuiset", "Juniorit"], application_round.name
        else:
            assert option_names == [], application_round.name

    for application_round in ApplicationRound.objects.filter(application_form=ApplicationFormType.SPORTS_FORM):
        assert application_round.confirmation_deadline is not None, application_round.name

    # The unconfirmed reservations must be cancelled before they begin.
    for application_round in ApplicationRound.objects.filter(confirmation_deadline__isnull=False):
        assert application_round.confirmation_deadline is not None
        deadline_date = local_date_of(application_round.confirmation_deadline)
        assert deadline_date < application_round.reservation_period_begin_date, application_round.name

    not_confirmed_reservations = Reservation.objects.filter(
        state=ReservationStateChoice.CANCELLED,
        cancel_reason=ReservationCancelReasonChoice.NOT_CONFIRMED,
    )
    assert not_confirmed_reservations.exists()

    for application_form in [ApplicationFormType.DEFAULT_FORM, ApplicationFormType.SPORTS_FORM]:
        paid_applications_with_results_sent = Application.objects.filter(
            L(status=ApplicationStatusChoice.RESULTS_SENT),
            L(requires_confirmation=True),
            application_round__application_form=application_form,
        )
        assert paid_applications_with_results_sent.filter(subscription__isnull=True).exists(), application_form
        for subscription_status in ApplicationSubscriptionStatus:
            subscriptions = paid_applications_with_results_sent.filter(subscription__status=subscription_status)
            assert subscriptions.exists(), (application_form, subscription_status)

        # Each paid application has paid reservations with price lines.
        for application in paid_applications_with_results_sent:
            reservations = Reservation.objects.filter(
                reservation_series__allocated_time_slot__reservation_unit_option__application_section__application=application,
            )
            assert reservations.exists(), (application_form, application.pk)
            assert not reservations.filter(price_lines__isnull=True).exists(), (application_form, application.pk)
            assert not reservations.filter(L(total_price__lte=0)).exists(), (application_form, application.pk)

        # The sports form rounds have price options, so each paid sports section has one.
        if application_form == ApplicationFormType.SPORTS_FORM:
            sections = ApplicationSection.objects.filter(application__in=paid_applications_with_results_sent)
            assert not sections.filter(price_option__isnull=True).exists(), application_form

    paid_seasonal_reservation_units_with_own_pricing = ReservationUnit.objects.filter(
        reservation_kind=ReservationKind.SEASON,
        reservation_unit_pricing_groups__pricing_group__unit_group__isnull=True,
        reservation_unit_pricing_groups__pricing_group__components__amount__gt=0,
    )
    assert paid_seasonal_reservation_units_with_own_pricing.exists()
