import datetime
from contextlib import contextmanager
from decimal import Decimal
from http import HTTPStatus
from typing import TYPE_CHECKING
from unittest.mock import patch

import pytest
from celery.exceptions import SoftTimeLimitExceeded
from django.core.cache import cache
from django.db import DEFAULT_DB_ALIAS, connections
from django.urls import reverse
from freezegun import freeze_time

from tilavarauspalvelu.enums import (
    ApplicationRoundStatusChoice,
    ApplicationSectionStatusChoice,
    ApplicationStatusChoice,
    RejectionReadinessChoice,
    Weekday,
)
from tilavarauspalvelu.management.commands.data_creation.create_robot_test_data import remove_existing_data
from tilavarauspalvelu.models import (
    AllocatedTimeSlot,
    Application,
    ApplicationRound,
    ApplicationSection,
    Equipment,
    EquipmentCategory,
    GeneralRole,
    IntendedUse,
    OriginHaukiResource,
    PaymentAccounting,
    PaymentProduct,
    PriceComponent,
    PricingGroup,
    RejectedOccurrence,
    Reservation,
    ReservationSeries,
    ReservationUnit,
    ReservationUnitAccessType,
    ReservationUnitCancellationRule,
    ReservationUnitHierarchy,
    ReservationUnitOption,
    ReservationUnitPricingGroup,
    Space,
    SuitableTimeRange,
    TaxLevel,
    TaxLevelRate,
    TermsOfUse,
    Unit,
    UnitGroup,
    UnitRole,
    User,
)
from tilavarauspalvelu.services.pricing.application_round_prices import check_application_round_prices
from tilavarauspalvelu.tasks import create_robot_test_data_task
from utils.date_utils import local_date, local_datetime
from utils.db import advisory_lock_is_held, advisory_transaction_lock

from tests.factories import (
    ApplicationFactory,
    ApplicationRoundFactory,
    ApplicationSectionFactory,
    ReservationFactory,
    ReservationUnitFactory,
    ReservationUnitOptionFactory,
    UnitFactory,
    UserFactory,
)
from tests.helpers import exact

if TYPE_CHECKING:
    from collections.abc import Generator
    from unittest.mock import NonCallableMock

    from pytest_django import Settings
    from rest_framework.test import APIClient


@pytest.fixture
def clear_robot_test_data_flags(settings: Settings) -> Generator[None]:
    cache.delete(key=settings.ROBOT_TEST_DATA_RATE_LIMIT_KEY)
    try:
        yield
    finally:
        cache.delete(key=settings.ROBOT_TEST_DATA_RATE_LIMIT_KEY)


# View


@pytest.mark.django_db
@pytest.mark.usefixtures("clear_robot_test_data_flags")
def test_robot_test_data_create_view(api_client: APIClient, settings: Settings) -> None:
    path = reverse("robot_test_data")

    headers = {
        "Authorization": settings.ROBOT_TEST_DATA_TOKEN,
    }

    with mock_data_generation() as mock:
        response = api_client.post(path, headers=headers)

    assert response.status_code == HTTPStatus.NO_CONTENT, response.content

    assert mock.called is True


@pytest.mark.usefixtures("clear_robot_test_data_flags")
def test_robot_test_data_create_view__missing_token(api_client: APIClient) -> None:
    path = reverse("robot_test_data")

    headers: dict[str, str] = {}

    with mock_data_generation() as mock:
        response = api_client.post(path, headers=headers)

    assert response.status_code == HTTPStatus.UNAUTHORIZED, response.status_code
    assert response.json() == {
        "detail": "Missing authorization header",
        "code": "permission_denied",
    }

    assert mock.called is False


@pytest.mark.usefixtures("clear_robot_test_data_flags")
def test_robot_test_data_create_view__incorrect_token(api_client: APIClient) -> None:
    path = reverse("robot_test_data")

    headers = {
        "Authorization": "foo",
    }

    with mock_data_generation() as mock:
        response = api_client.post(path, headers=headers)

    assert response.status_code == HTTPStatus.UNAUTHORIZED, response.status_code
    assert response.json() == {
        "detail": "Invalid authorization header",
        "code": "permission_denied",
    }

    assert mock.called is False


@pytest.mark.usefixtures("clear_robot_test_data_flags")
@freeze_time(local_datetime(2025, 1, 1, 12))
def test_robot_test_data_create_view__rate_limit(api_client: APIClient, settings: Settings) -> None:
    path = reverse("robot_test_data")

    settings.ROBOT_TEST_DATA_CREATION_RATE_LIMIT_SECONDS = 60

    now = int(local_datetime(2025, 1, 1, 11, 59, 1).timestamp())
    cache.set(key=settings.ROBOT_TEST_DATA_RATE_LIMIT_KEY, value=now, timeout=None)

    headers = {
        "Authorization": settings.ROBOT_TEST_DATA_TOKEN,
    }

    with mock_data_generation() as mock:
        response = api_client.post(path, headers=headers)

    assert response.status_code == HTTPStatus.TOO_MANY_REQUESTS, response.status_code
    assert response.json() == {
        "detail": "Robot test data creation is rate limited",
        "code": "too_many_requests",
    }
    assert response.headers["Retry-After"] == "1"

    assert mock.called is False


@pytest.mark.django_db
@pytest.mark.usefixtures("clear_robot_test_data_flags")
def test_robot_test_data_create_view__lock(api_client: APIClient, settings: Settings) -> None:
    path = reverse("robot_test_data")

    headers = {
        "Authorization": settings.ROBOT_TEST_DATA_TOKEN,
    }

    with advisory_transaction_lock(settings.ROBOT_TEST_DATA_LOCK_ID) as lock_taken, mock_data_generation() as mock:
        assert lock_taken is True
        response = api_client.post(path, headers=headers)

    assert response.status_code == HTTPStatus.TOO_EARLY, response.status_code
    assert response.json() == {
        "detail": "Robot test data creation is already in progress",
        "code": "too_early",
    }

    assert mock.called is False


# Command


@pytest.mark.slow
@pytest.mark.django_db
def test_create_robot_test_data() -> None:
    create_robot_test_data_task.delay()

    assert Unit.objects.count() == 2
    assert UnitGroup.objects.count() == 1
    assert ReservationUnit.objects.count() == 30
    assert Space.objects.count() == 31
    assert ReservationUnitPricingGroup.objects.count() == 30
    assert PricingGroup.objects.count() == 30
    assert PriceComponent.objects.count() == 30
    assert PaymentProduct.objects.count() == 11
    assert ReservationUnitAccessType.objects.count() == 30
    assert User.objects.count() == 45
    assert ApplicationRound.objects.count() == 6
    assert Reservation.objects.count() == 38
    assert UnitRole.objects.count() == 3
    assert GeneralRole.objects.count() == 1


@pytest.mark.django_db(transaction=True)
def test_create_robot_test_data__lock_is_held_only_during_creation(settings: Settings) -> None:
    lock_held_during_creation: list[bool] = []

    def create_data() -> None:
        lock_held_during_creation.append(advisory_lock_is_held(settings.ROBOT_TEST_DATA_LOCK_ID))

    with patch("tilavarauspalvelu.tasks.create_robot_test_data", side_effect=create_data):
        create_robot_test_data_task.delay()

    assert lock_held_during_creation == [True]
    assert advisory_lock_is_held(settings.ROBOT_TEST_DATA_LOCK_ID) is False


@pytest.mark.django_db(transaction=True)
def test_create_robot_test_data__lock_is_released_when_creation_fails(settings: Settings) -> None:
    with (
        patch("tilavarauspalvelu.tasks.create_robot_test_data", side_effect=SoftTimeLimitExceeded()),
        pytest.raises(SoftTimeLimitExceeded, match=exact("SoftTimeLimitExceeded()")),
    ):
        create_robot_test_data_task()

    assert advisory_lock_is_held(settings.ROBOT_TEST_DATA_LOCK_ID) is False


@pytest.mark.django_db(transaction=True)
def test_create_robot_test_data__skipped_when_another_session_holds_the_lock(settings: Settings) -> None:
    other_connection = connections.create_connection(DEFAULT_DB_ALIAS)
    try:
        with other_connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_lock(%s)", [settings.ROBOT_TEST_DATA_LOCK_ID])

        with patch("tilavarauspalvelu.tasks.create_robot_test_data") as create_data:
            create_robot_test_data_task.delay()
    finally:
        with other_connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_unlock(%s)", [settings.ROBOT_TEST_DATA_LOCK_ID])

        other_connection.close()

    assert create_data.called is False
    assert advisory_lock_is_held(settings.ROBOT_TEST_DATA_LOCK_ID) is False


@pytest.mark.slow
@pytest.mark.django_db
@freeze_time(local_datetime(2030, 1, 1, 12))
def test_create_robot_test_data__application_round_is_open() -> None:
    create_robot_test_data_task.delay()

    application_round = ApplicationRound.objects.get(name="Kausivaraus (AUTOMAATIO TESTI ÄLÄ POISTA)")

    # Application round is open for two years from the moment the data is created.
    assert application_round.status == ApplicationRoundStatusChoice.OPEN
    assert application_round.application_period_begins_at == local_datetime(2029, 12, 31, 12)
    assert application_round.application_period_ends_at == local_datetime(2032, 1, 1, 12)

    # Reservation period begins after the application period has ended.
    assert application_round.reservation_period_begin_date == local_date(2032, 1, 2)
    assert application_round.reservation_period_end_date == local_date(2035, 1, 1)

    assert application_round.public_display_begins_at == local_datetime(2029, 12, 31, 12)
    assert application_round.public_display_ends_at == local_datetime(2035, 1, 2, 12)


@pytest.mark.slow
@pytest.mark.django_db
@freeze_time(local_datetime(2030, 1, 1, 12))
def test_create_robot_test_data__paid_application_rounds_are_in_allocation() -> None:
    create_robot_test_data_task.delay()

    application_rounds = list(
        ApplicationRound.objects.filter(name__startswith="Maksullinen kausivaraus käsittelyyn").order_by("name")
    )
    begin_times = [datetime.time(10), datetime.time(12)]
    assert len(application_rounds) == len(begin_times)

    for application_round, begin_time in zip(application_rounds, begin_times, strict=True):
        assert application_round.status == ApplicationRoundStatusChoice.IN_ALLOCATION

        # Ten Tuesdays
        assert application_round.reservation_period_begin_date == local_date(2030, 2, 5)
        assert application_round.reservation_period_end_date == local_date(2030, 4, 15)

        application = application_round.applications.get()
        assert application.status == ApplicationStatusChoice.IN_ALLOCATION

        option = ReservationUnitOption.objects.get(application_section__application=application)
        time_range = SuitableTimeRange.objects.get(application_section__application=application)
        assert time_range.day_of_the_week == Weekday.TUESDAY
        assert time_range.begin_time == begin_time

        # An allocation at the wished time passes the price check of ending the handling,
        # and each of its reservations costs 40 euros.
        AllocatedTimeSlot.objects.create(
            reservation_unit_option=option,
            day_of_the_week=time_range.day_of_the_week,
            begin_time=time_range.begin_time,
            end_time=time_range.end_time,
        )
        assert check_application_round_prices(application_round) == []

        application_round.handled_at = local_datetime()
        application_round.save(update_fields=["handled_at"])
        application_round.actions.generate_reservations_from_allocations()

        reservations = list(
            Reservation.objects.filter(reservation_series__allocated_time_slot__reservation_unit_option=option)
        )
        assert len(reservations) == 10
        assert [reservation.total_price for reservation in reservations] == [Decimal("40.00")] * 10


@pytest.mark.slow
@pytest.mark.django_db
def test_create_robot_test_data__remove_existing_data_between_runs() -> None:
    # Unit is recreated
    harakka = UnitFactory.create(name="Harakka, piilokoju", tprek_id="71677")

    # Reservation units are recreated
    mankeli = ReservationUnitFactory.create(name="Maksuton Mankeli (AUTOMAATIOTESTI ÄLÄ POISTA)", unit=harakka)

    # Application round is recreated
    kausi = ApplicationRoundFactory.create(name="Kausivaraus (AUTOMAATIO TESTI ÄLÄ POISTA)")

    # Additional user for existing entities
    user = UserFactory.create()

    # Reservations in given reservation unit are removed, but not in others
    ReservationFactory.create(reservation_unit=mankeli, user=user)
    other_reservation = ReservationFactory.create(user=user)

    # Applications in given application round are removed, but not in others
    ApplicationFactory.create(application_round=kausi, user=user)
    other_application = ApplicationFactory.create(user=user)

    create_robot_test_data_task.delay()

    assert Unit.objects.count() == 2 + 1  # +1 unit for 'other_reservation'
    assert ReservationUnit.objects.count() == 30 + 1  # +1 reservation unit for 'other_reservation'
    assert Space.objects.count() == 31
    assert ReservationUnitPricingGroup.objects.count() == 30
    assert PricingGroup.objects.count() == 30
    assert PriceComponent.objects.count() == 30
    assert ReservationUnitAccessType.objects.count() == 30
    assert User.objects.count() == 45 + 1  # +1 user for other entities
    assert ApplicationRound.objects.count() == 6 + 1  # +1 application round for 'other_application'
    assert Reservation.objects.count() == 38 + 1  # +1 reservation for 'other_reservation'

    # Reservations in other units are not deleted
    assert Reservation.objects.filter(pk=other_reservation.pk).exists()

    # Reservations in other application rounds are not deleted
    assert Application.objects.filter(pk=other_application.pk).exists()


@pytest.mark.slow
@pytest.mark.django_db
def test_create_robot_test_data__remove_handled_paid_application_round_between_runs() -> None:
    round_name = "Maksullinen kausivaraus käsittelyyn 1 (AUTOMAATIOTESTI ÄLÄ POISTA)"

    create_robot_test_data_task.delay()

    application_round = ApplicationRound.objects.get(name=round_name)
    option = ReservationUnitOption.objects.get(application_section__application__application_round=application_round)
    time_range = SuitableTimeRange.objects.get(application_section__application__application_round=application_round)
    allocation = AllocatedTimeSlot.objects.create(
        reservation_unit_option=option,
        day_of_the_week=time_range.day_of_the_week,
        begin_time=time_range.begin_time,
        end_time=time_range.end_time,
    )
    application_round.handled_at = local_datetime()
    application_round.save(update_fields=["handled_at"])
    application_round.actions.generate_reservations_from_allocations()
    application_round.sent_at = local_datetime()
    application_round.save(update_fields=["sent_at"])

    handled_reservations = Reservation.objects.filter(
        reservation_series__allocated_time_slot__reservation_unit_option=option,
    )
    handled_reservation_pks = list(handled_reservations.values_list("pk", flat=True))
    handled_series = ReservationSeries.objects.filter(allocated_time_slot=allocation)
    handled_series_pks = list(handled_series.values_list("pk", flat=True))
    assert len(handled_reservation_pks) == 10

    create_robot_test_data_task.delay()

    application_round = ApplicationRound.objects.get(name=round_name)
    assert application_round.status == ApplicationRoundStatusChoice.IN_ALLOCATION
    assert application_round.applications.get().status == ApplicationStatusChoice.IN_ALLOCATION
    assert Reservation.objects.filter(pk__in=handled_reservation_pks).exists() is False
    assert ReservationSeries.objects.filter(pk__in=handled_series_pks).exists() is False
    assert AllocatedTimeSlot.objects.filter(pk=allocation.pk).exists() is False


@pytest.mark.slow
@pytest.mark.django_db
def test_create_robot_test_data__application_rounds_for_staff_tests_are_in_allocation() -> None:
    create_robot_test_data_task.delay()

    filter_round = ApplicationRound.objects.get(
        name="Kausivaraus käsittelyyn, suodattimet (AUTOMAATIOTESTI ÄLÄ POISTA)"
    )
    change_round = ApplicationRound.objects.get(name="Kausivaraus käsittelyyn, muutokset (AUTOMAATIOTESTI ÄLÄ POISTA)")
    assert filter_round.status == ApplicationRoundStatusChoice.IN_ALLOCATION
    assert change_round.status == ApplicationRoundStatusChoice.IN_ALLOCATION

    sections = {
        section.name: section
        for section in ApplicationSection.objects.filter(application__application_round=filter_round)
    }
    assert {name: section.status for name, section in sections.items()} == {
        "Junioreiden harjoitukset": ApplicationSectionStatusChoice.IN_ALLOCATION,
        "Henkilöstön virkistysvuoro": ApplicationSectionStatusChoice.HANDLED,
        "Bändiharjoitukset": ApplicationSectionStatusChoice.HANDLED,
        "Soittotunnit": ApplicationSectionStatusChoice.IN_ALLOCATION,
        "Kuoroharjoitukset": ApplicationSectionStatusChoice.REJECTED,
        "Tanssiharjoitukset": ApplicationSectionStatusChoice.HANDLED,
        "Salibandyvuoro": ApplicationSectionStatusChoice.IN_ALLOCATION,
        "Koripallovuoro": ApplicationSectionStatusChoice.IN_ALLOCATION,
        "Linturetket": ApplicationSectionStatusChoice.IN_ALLOCATION,
    }
    # An application is handled once none of its sections is in allocation.
    assert {name: section.application.status for name, section in sections.items()} == {
        "Junioreiden harjoitukset": ApplicationStatusChoice.IN_ALLOCATION,
        "Henkilöstön virkistysvuoro": ApplicationStatusChoice.HANDLED,
        "Bändiharjoitukset": ApplicationStatusChoice.IN_ALLOCATION,
        "Soittotunnit": ApplicationStatusChoice.IN_ALLOCATION,
        "Kuoroharjoitukset": ApplicationStatusChoice.HANDLED,
        "Tanssiharjoitukset": ApplicationStatusChoice.HANDLED,
        "Salibandyvuoro": ApplicationStatusChoice.IN_ALLOCATION,
        "Koripallovuoro": ApplicationStatusChoice.IN_ALLOCATION,
        "Linturetket": ApplicationStatusChoice.IN_ALLOCATION,
    }

    # Kalevi's allocation blocks the wish in Kalevi and the wish in Kalevin osa, whose space is a part of Kalevi's.
    for name in ["Salibandyvuoro", "Koripallovuoro"]:
        section = sections[name]
        time_range = section.suitable_time_ranges.get()
        assert AllocatedTimeSlot.objects.has_overlapping_allocations(
            reservation_unit_option=section.reservation_unit_options.get(),
            begin_date=section.reservations_begin_date,
            end_date=section.reservations_end_date,
            day_of_the_week=time_range.day_of_the_week,
            begin_time=time_range.begin_time,
            end_time=time_range.end_time,
        )

    change_round_section_statuses = {
        section.name: section.status
        for section in ApplicationSection.objects.filter(application__application_round=change_round)
    }
    assert change_round_section_statuses == {
        "Maanantain vuoro 1": ApplicationSectionStatusChoice.IN_ALLOCATION,
        "Keskiviikon vuoro 1": ApplicationSectionStatusChoice.IN_ALLOCATION,
        "Perjantain vuoro 1": ApplicationSectionStatusChoice.HANDLED,
        "Maanantain vuoro 2": ApplicationSectionStatusChoice.IN_ALLOCATION,
        "Keskiviikon vuoro 2": ApplicationSectionStatusChoice.IN_ALLOCATION,
        "Perjantain vuoro 2": ApplicationSectionStatusChoice.HANDLED,
    }


@pytest.mark.slow
@pytest.mark.django_db
def test_create_robot_test_data__handled_application_round_has_sent_results() -> None:
    create_robot_test_data_task.delay()

    application_round = ApplicationRound.objects.get(name="Käsitelty kausivaraus (AUTOMAATIOTESTI ÄLÄ POISTA)")
    assert application_round.status == ApplicationRoundStatusChoice.RESULTS_SENT

    applications = list(application_round.applications.all())
    assert len(applications) == 9
    for application in applications:
        assert application.status == ApplicationStatusChoice.RESULTS_SENT
        assert application.results_ready_notification_sent_at is not None

    # Each series has four dates. A blocked reservation is on the second date of the first series.
    sections = {
        section.name: section
        for section in ApplicationSection.objects.filter(application__application_round=application_round)
    }
    reservation_counts = {
        name: Reservation.objects.for_application_section(section).count() for name, section in sections.items()
    }
    assert reservation_counts == {
        "Maanantain vuoro 1": 3,
        "Maanantain vuoro 2": 4,
        "Tiistain vuoro 3": 4,
        "Tiistain vuoro 4": 4,
        "Keskiviikon vuoro 5": 4,
        "Keskiviikon vuoro 6": 4,
        "Torstain vuoro 7": 4,
        "Torstain vuoro 8": 4,
        "Perjantain vuoro 9": 4,
    }
    rejected_occurrence = RejectedOccurrence.objects.get(
        reservation_series__allocated_time_slot__reservation_unit_option__application_section__in=sections.values(),
    )
    assert rejected_occurrence.reservation_series.name == "Maanantain vuoro 1"
    assert rejected_occurrence.rejection_reason == RejectionReadinessChoice.OVERLAPPING_RESERVATIONS

    # The customer can cancel each reservation.
    for section in sections.values():
        reservation_pks = set(Reservation.objects.for_application_section(section).values_list("pk", flat=True))
        cancellable = Reservation.objects.cancellable_reservations_in_section(section)
        assert set(cancellable.values_list("pk", flat=True)) == reservation_pks


@pytest.mark.slow
@pytest.mark.django_db
def test_create_robot_test_data__remove_only_applications_that_chose_e2e_reservation_units() -> None:
    harakka = UnitFactory.create(name="Harakka, piilokoju", tprek_id="71677")
    e2e_reservation_unit = ReservationUnitFactory.create(
        name="Maksuton Mankeli (AUTOMAATIOTESTI ÄLÄ POISTA)",
        unit=harakka,
    )
    other_reservation_unit = ReservationUnitFactory.create()
    application_round = ApplicationRoundFactory.create(
        reservation_units=[e2e_reservation_unit, other_reservation_unit],
    )

    e2e_application = ApplicationFactory.create(application_round=application_round)
    e2e_section = ApplicationSectionFactory.create(application=e2e_application)
    ReservationUnitOptionFactory.create(application_section=e2e_section, reservation_unit=e2e_reservation_unit)

    other_application = ApplicationFactory.create(application_round=application_round)
    other_section = ApplicationSectionFactory.create(application=other_application)
    ReservationUnitOptionFactory.create(application_section=other_section, reservation_unit=other_reservation_unit)

    create_robot_test_data_task.delay()

    assert Application.objects.filter(pk=e2e_application.pk).exists() is False
    assert Application.objects.filter(pk=other_application.pk).exists() is True


@pytest.mark.slow
@pytest.mark.django_db
def test_create_robot_test_data__users_can_exist_before_run() -> None:
    UserFactory.create(username="u-5ubvcxgrxzdf5nj7y4sbjnvyeq")

    create_robot_test_data_task.delay()

    assert User.objects.count() == 45


@pytest.mark.slow
@pytest.mark.django_db
def test_create_robot_test_data__users_have_the_robot_password(settings: Settings) -> None:
    create_robot_test_data_task.delay()

    users = list(User.objects.all())
    users_without_robot_password = [
        user.username for user in users if not user.check_password(settings.ROBOT_TEST_DATA_USER_PASSWORD)
    ]

    assert len(users) == 45
    assert users_without_robot_password == []


@pytest.mark.slow
@pytest.mark.django_db
def test_create_robot_test_data__part_space_is_inside_the_whole_space() -> None:
    create_robot_test_data_task.delay()

    whole_space_reservation_unit = ReservationUnit.objects.get(
        name_fi="Hierarkia, koko tila (AUTOMAATIOTESTI ÄLÄ POISTA)",
    )
    whole_space = whole_space_reservation_unit.spaces.get()
    part_space = Space.objects.get(name_fi="Hierarkiatilan osa (AUTOMAATIOTESTI ÄLÄ POISTA)")
    descendants = list(whole_space.get_descendants())

    assert part_space.parent == whole_space
    assert descendants == [part_space]


@pytest.mark.slow
@pytest.mark.django_db
def test_create_robot_test_data__barn_and_its_loft_affect_each_others_reservations() -> None:
    create_robot_test_data_task.delay()

    barn = ReservationUnit.objects.get(name_fi="Linkitetty lato (AUTOMAATIOTESTI ÄLÄ POISTA)")
    loft = ReservationUnit.objects.get(name_fi="Linkitetyn ladon parvi (AUTOMAATIOTESTI ÄLÄ POISTA)")
    barn_space = barn.spaces.get()
    loft_space = loft.spaces.get()
    linked_pks = sorted([barn.pk, loft.pk])
    related_reservation_unit_ids = {
        hierarchy.reservation_unit_id: sorted(hierarchy.related_reservation_unit_ids)
        for hierarchy in ReservationUnitHierarchy.objects.filter(reservation_unit__in=linked_pks)
    }

    assert loft_space.parent == barn_space
    assert related_reservation_unit_ids == {barn.pk: linked_pks, loft.pk: linked_pks}


@pytest.mark.slow
@pytest.mark.django_db
def test_create_robot_test_data__each_space_outside_the_hierarchies_is_its_own_tree() -> None:
    create_robot_test_data_task.delay()

    hierarchy_space_names = [
        "Hierarkiatila (AUTOMAATIOTESTI ÄLÄ POISTA)",
        "Hierarkiatilan osa (AUTOMAATIOTESTI ÄLÄ POISTA)",
        "Linkitetty lato (AUTOMAATIOTESTI ÄLÄ POISTA)",
        "Linkitetyn ladon parvi (AUTOMAATIOTESTI ÄLÄ POISTA)",
        "KAUSIVARAUS yksikkö Kalevi (AUTOMAATIOTESTI ÄLÄ POISTA)",
        "KAUSIVARAUS yksikkö Kalevin osa (AUTOMAATIOTESTI ÄLÄ POISTA)",
    ]
    other_spaces = Space.objects.exclude(name_fi__in=hierarchy_space_names)

    tree_fields = list(other_spaces.values_list("parent", "lft", "rght", "level"))
    tree_ids = set(other_spaces.values_list("tree_id", flat=True))

    assert tree_fields == [(None, 1, 2, 0)] * 25
    assert len(tree_ids) == 25


@pytest.mark.slow
@pytest.mark.django_db
def test_create_robot_test_data__reservation_units_have_search_vectors() -> None:
    create_robot_test_data_task.delay()

    reservation_units = list(ReservationUnit.objects.all())
    reservation_units_without_search_vectors = [
        reservation_unit.name
        for reservation_unit in reservation_units
        if not (
            reservation_unit.search_vector_fi
            and reservation_unit.search_vector_en
            and reservation_unit.search_vector_sv
        )
    ]

    assert len(reservation_units) == 30
    assert reservation_units_without_search_vectors == []


@pytest.mark.slow
@pytest.mark.django_db
def test_remove_existing_data() -> None:
    create_robot_test_data_task.delay()
    remove_existing_data()

    assert Unit.objects.count() == 0
    assert ReservationUnit.objects.count() == 0
    assert PaymentProduct.objects.count() == 0
    assert Space.objects.count() == 0
    assert ReservationUnitPricingGroup.objects.count() == 0
    assert PricingGroup.objects.count() == 0
    assert PriceComponent.objects.count() == 0
    assert ReservationUnitAccessType.objects.count() == 0
    assert ApplicationRound.objects.count() == 0
    assert Reservation.objects.count() == 0
    assert ReservationSeries.objects.count() == 0
    assert GeneralRole.objects.count() == 0
    assert UnitRole.objects.count() == 0

    # Not everything is removed
    assert ReservationUnitCancellationRule.objects.count() == 2
    assert TermsOfUse.objects.count() == 14
    assert IntendedUse.objects.count() == 8
    assert EquipmentCategory.objects.count() == 6
    assert Equipment.objects.count() == 29
    assert TaxLevel.objects.count() == 3
    assert TaxLevelRate.objects.count() == 6
    assert OriginHaukiResource.objects.count() == 14
    assert PaymentAccounting.objects.count() == 1
    assert User.objects.count() == 45  # Users are not removed


# Helpers


@contextmanager
def mock_data_generation() -> Generator[NonCallableMock]:
    path = "tilavarauspalvelu.api.rest.views.create_robot_test_data_task.delay"
    with patch(path) as mock:
        yield mock
