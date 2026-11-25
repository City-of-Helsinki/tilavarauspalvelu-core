from contextlib import contextmanager
from http import HTTPStatus
from typing import TYPE_CHECKING
from unittest.mock import patch

import pytest
from celery.exceptions import SoftTimeLimitExceeded
from django.core.cache import cache
from django.db import DEFAULT_DB_ALIAS, connections
from django.urls import reverse
from freezegun import freeze_time

from tilavarauspalvelu.enums import ApplicationRoundStatusChoice
from tilavarauspalvelu.management.commands.data_creation.create_robot_test_data import remove_existing_data
from tilavarauspalvelu.models import (
    Application,
    ApplicationRound,
    Equipment,
    EquipmentCategory,
    GeneralRole,
    IntendedUse,
    OriginHaukiResource,
    PaymentAccounting,
    PaymentProduct,
    PriceComponent,
    PricingGroup,
    Reservation,
    ReservationSeries,
    ReservationUnit,
    ReservationUnitAccessType,
    ReservationUnitCancellationRule,
    ReservationUnitHierarchy,
    ReservationUnitPricingGroup,
    Space,
    TaxLevel,
    TaxLevelRate,
    TermsOfUse,
    Unit,
    UnitGroup,
    UnitRole,
    User,
)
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

    assert Unit.objects.count() == 1
    assert UnitGroup.objects.count() == 1
    assert ReservationUnit.objects.count() == 26
    assert Space.objects.count() == 27
    assert ReservationUnitPricingGroup.objects.count() == 26
    assert PricingGroup.objects.count() == 26
    assert PriceComponent.objects.count() == 26
    assert PaymentProduct.objects.count() == 11
    assert ReservationUnitAccessType.objects.count() == 26
    assert User.objects.count() == 42
    assert ApplicationRound.objects.count() == 1
    assert Reservation.objects.count() == 2
    assert UnitRole.objects.count() == 2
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
        pytest.raises(SoftTimeLimitExceeded),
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

    assert Unit.objects.count() == 1 + 1  # +1 unit for 'other_reservation'
    assert ReservationUnit.objects.count() == 26 + 1  # +1 reservation unit for 'other_reservation'
    assert Space.objects.count() == 27
    assert ReservationUnitPricingGroup.objects.count() == 26
    assert PricingGroup.objects.count() == 26
    assert PriceComponent.objects.count() == 26
    assert ReservationUnitAccessType.objects.count() == 26
    assert User.objects.count() == 42 + 1  # +1 user for other entities
    assert ApplicationRound.objects.count() == 1 + 1  # +1 application round for 'other_application'
    assert Reservation.objects.count() == 2 + 1  # +1 reservation for 'other_reservation'

    # Reservations in other units are not deleted
    assert Reservation.objects.filter(pk=other_reservation.pk).exists()

    # Reservations in other application rounds are not deleted
    assert Application.objects.filter(pk=other_application.pk).exists()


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

    assert User.objects.count() == 42


@pytest.mark.slow
@pytest.mark.django_db
def test_create_robot_test_data__users_have_the_robot_password(settings: Settings) -> None:
    create_robot_test_data_task.delay()

    users = list(User.objects.all())
    users_without_robot_password = [
        user.username for user in users if not user.check_password(settings.ROBOT_TEST_DATA_USER_PASSWORD)
    ]

    assert len(users) == 42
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
    ]
    other_spaces = Space.objects.exclude(name_fi__in=hierarchy_space_names)

    tree_fields = list(other_spaces.values_list("parent", "lft", "rght", "level"))
    tree_ids = set(other_spaces.values_list("tree_id", flat=True))

    assert tree_fields == [(None, 1, 2, 0)] * 23
    assert len(tree_ids) == 23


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

    assert len(reservation_units) == 26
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
    assert User.objects.count() == 42  # Users are not removed


# Helpers


@contextmanager
def mock_data_generation() -> Generator[NonCallableMock]:
    path = "tilavarauspalvelu.api.rest.views.create_robot_test_data_task.delay"
    with patch(path) as mock:
        yield mock
