from typing import TYPE_CHECKING

import django.apps
import pytest
from django.db import connection

from tilavarauspalvelu.enums import ApplicationFormType
from tilavarauspalvelu.management.commands.create_test_data import create_test_data
from tilavarauspalvelu.models import (
    AgeGroup,
    ApplicationRound,
    ApplicationSection,
    EmailMessage,
    Equipment,
    IntendedUse,
    ParticipantGender,
    PersonalInfoViewLog,
    PriceComponent,
    Reservation,
    ReservationDenyReason,
    ReservationPurpose,
    ReservationStatistic,
    ReservationUnit,
    ReservationUnitCancellationRule,
    ReservationUnitImage,
    ReservationUnitPricing,
    ReservationUnitType,
    SalesItem,
    Sport,
    TaxLevel,
    TaxPercentage,
    TermsOfUse,
    UnitGroup,
)
from tilavarauspalvelu.services.pricing.application_round_options import application_round_price_options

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

models_with_archived_options: list[type[models.Model]] = [
    AgeGroup,
    Equipment,
    IntendedUse,
    ParticipantGender,
    ReservationDenyReason,
    ReservationPurpose,
    ReservationUnitCancellationRule,
    ReservationUnitType,
    SalesItem,
    Sport,
    TaxLevel,
    TermsOfUse,
    UnitGroup,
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

    for model in models_with_archived_options:
        assert model._default_manager.filter(is_archived=True).exists(), f"Model {model.__name__} has no archived rows"
        assert model._default_manager.filter(is_archived=False).exists(), f"Model {model.__name__} has no active rows"

    assert Reservation.objects.filter(purpose__is_archived=True, age_group__is_archived=True).exists()
    assert ReservationUnit.objects.filter(
        reservation_unit_type__is_archived=True,
        cancellation_rule__is_archived=True,
        service_specific_terms__is_archived=True,
        intended_uses__is_archived=True,
        equipments__is_archived=True,
    ).exists()
    assert ApplicationSection.objects.filter(
        sport__is_archived=True,
        participant_gender__is_archived=True,
        age_group__is_archived=True,
    ).exists()
    assert PriceComponent.objects.filter(tax_level__is_archived=True, sales_item__is_archived=True).exists()

    for application_round in ApplicationRound.objects.all():
        option_names = [option.name for option in application_round_price_options(application_round)]
        if application_round.application_form == ApplicationFormType.SPORTS_FORM:
            assert option_names == ["Aikuiset", "Juniorit"], application_round.name
        else:
            assert option_names == [], application_round.name
