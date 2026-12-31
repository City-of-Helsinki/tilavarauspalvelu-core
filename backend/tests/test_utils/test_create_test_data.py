from typing import TYPE_CHECKING

import django.apps
import pytest
from django.db import connection
from lookup_property import L

from tilavarauspalvelu.enums import (
    ApplicationFormType,
    ApplicationStatusChoice,
    ApplicationSubscriptionStatus,
    PriceComponentKind,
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
    PricingGroup,
    Reservation,
    ReservationPriceLine,
    ReservationStatistic,
    ReservationUnit,
    ReservationUnitImage,
    ReservationUnitPricing,
    ReservationUnitPricingGroup,
    TaxPercentage,
    UnitGroup,
)
from tilavarauspalvelu.services.pricing.application_round_options import application_round_price_options
from utils.date_utils import local_date, local_date_of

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

    # Autovacuum does not count the rows of this open transaction, so it can record the tables as empty.
    # ANALYZE sees these rows, so the queries below get plans for the real table sizes and do not run for hours.
    with connection.cursor() as cursor:
        cursor.execute("ANALYZE")

    for model in all_models:
        if model in models_that_should_be_empty:
            continue
        assert model._default_manager.exists(), f"Model {model.__name__} is empty"

    paid_components_with_material_price = PriceComponent.objects.filter(amount__gt=0).exclude(
        material_price_description_fi=""
    )
    assert paid_components_with_material_price.exists()
    assert paid_components_with_material_price.filter(material_price_description_fi__contains="<ul>").exists()

    assert PriceComponent.objects.filter(kind=PriceComponentKind.SURCHARGE, amount__gt=0).exists()
    assert ReservationPriceLine.objects.filter(price_component__kind=PriceComponentKind.SURCHARGE).exists()
    duration_surcharge = PriceComponent.objects.get(
        kind=PriceComponentKind.SURCHARGE,
        min_total_duration__isnull=False,
    )
    assert duration_surcharge.min_total_duration is not None
    duration_surcharge_units = ReservationUnit.objects.filter(
        reservation_unit_pricing_groups__pricing_group=duration_surcharge.pricing_group,
    )
    assert duration_surcharge_units.exists()
    assert not duration_surcharge_units.filter(
        max_reservation_duration__lt=duration_surcharge.min_total_duration,
    ).exists()

    for application_round in ApplicationRound.objects.all():
        option_names = [option.name for option in application_round_price_options(application_round)]
        if application_round.application_form == ApplicationFormType.SPORTS_FORM:
            assert option_names == ["Aikuiset", "Juniorit"], application_round.name
        else:
            assert option_names == [], application_round.name

    pricing_unit_group = UnitGroup.objects.used_for_pricing().get()
    pricing_option_names = [option.name for option in pricing_unit_group.price_options.all()]
    assert pricing_option_names == ["Aikuiset", "Juniorit", "Urheilutapahtumat"]

    sports_event_names = [option.name for option in pricing_unit_group.price_options.filter(is_sports_event=True)]
    assert sports_event_names == ["Urheilutapahtumat"]

    shared_groups_in_use = PricingGroup.objects.filter(
        unit_group=pricing_unit_group,
        reservation_unit_pricing_groups__isnull=False,
    )
    assert shared_groups_in_use.exists()
    unused_shared_groups = PricingGroup.objects.filter(
        unit_group=pricing_unit_group,
        reservation_unit_pricing_groups__isnull=True,
    )
    assert unused_shared_groups.exists()

    future_shared_rows = ReservationUnitPricingGroup.objects.filter(
        pricing_group__unit_group=pricing_unit_group,
        begins__gt=local_date(),
    )
    assert future_shared_rows.exists()
    assert not future_shared_rows.filter(reservation_unit__payment_type__isnull=True).exists()

    future_own_rows_after_shared_group = ReservationUnitPricingGroup.objects.filter(
        pricing_group__unit_group__isnull=True,
        begins__gt=local_date(),
        reservation_unit__reservation_unit_pricing_groups__pricing_group__unit_group=pricing_unit_group,
        reservation_unit__reservation_unit_pricing_groups__begins__lte=local_date(),
    )
    assert future_own_rows_after_shared_group.exists()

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
