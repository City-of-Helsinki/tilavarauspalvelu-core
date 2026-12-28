import datetime

import pytest
from freezegun import freeze_time

from tilavarauspalvelu.enums import AccessType, ReservationStateChoice, ReservationTypeChoice
from tilavarauspalvelu.integrations.email.main import EmailService
from tilavarauspalvelu.integrations.keyless_entry import PindoraClient
from tilavarauspalvelu.integrations.keyless_entry.exceptions import PindoraAPIError, PindoraNotFoundError
from tilavarauspalvelu.tasks import update_pindora_access_code_is_active_task
from utils.date_utils import local_datetime

from tests.factories import ReservationFactory, ReservationSeriesFactory
from tests.helpers import as_mock, patch_method


@pytest.mark.django_db
@freeze_time("2023-01-01T00:00:00Z")
@patch_method(PindoraClient.activate_reservation_access_code)
@patch_method(PindoraClient.deactivate_reservation_access_code)
@patch_method(EmailService.send_reservation_access_type_changed_email)
def test_update_pindora_access_code_is_active__activate() -> None:
    now = local_datetime()

    reservation = ReservationFactory.create(
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.NORMAL,
        access_type=AccessType.ACCESS_CODE,
        access_code_generated_at=local_datetime(),
        access_code_is_active=False,
        begins_at=now + datetime.timedelta(days=1),
        ends_at=now + datetime.timedelta(days=1, hours=1),
    )

    update_pindora_access_code_is_active_task()

    assert as_mock(PindoraClient.activate_reservation_access_code).call_count == 1
    assert as_mock(PindoraClient.deactivate_reservation_access_code).call_count == 0
    assert as_mock(EmailService.send_reservation_access_type_changed_email).call_count == 1

    reservation.refresh_from_db()
    assert reservation.access_code_is_active is True


@pytest.mark.django_db
@freeze_time("2023-01-01T00:00:00Z")
@patch_method(PindoraClient.activate_reservation_access_code)
@patch_method(PindoraClient.deactivate_reservation_access_code)
def test_update_pindora_access_code_is_active__deactivate() -> None:
    now = local_datetime()

    reservation = ReservationFactory.create(
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.BLOCKED,
        access_type=AccessType.ACCESS_CODE,
        access_code_generated_at=local_datetime(),
        access_code_is_active=True,
        begins_at=now + datetime.timedelta(days=1),
        ends_at=now + datetime.timedelta(days=1, hours=1),
    )

    update_pindora_access_code_is_active_task()

    assert as_mock(PindoraClient.activate_reservation_access_code).call_count == 0
    assert as_mock(PindoraClient.deactivate_reservation_access_code).call_count == 1

    reservation.refresh_from_db()
    assert reservation.access_code_is_active is False


@pytest.mark.django_db
@freeze_time("2023-01-01T00:00:00Z")
@patch_method(PindoraClient.activate_reservation_access_code)
@patch_method(PindoraClient.deactivate_reservation_access_code)
def test_update_pindora_access_code_is_active__already_active() -> None:
    now = local_datetime()

    reservation = ReservationFactory.create(
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.NORMAL,
        access_type=AccessType.ACCESS_CODE,
        access_code_generated_at=local_datetime(),
        access_code_is_active=True,
        begins_at=now + datetime.timedelta(days=1),
        ends_at=now + datetime.timedelta(days=1, hours=1),
    )

    update_pindora_access_code_is_active_task()

    assert as_mock(PindoraClient.activate_reservation_access_code).call_count == 0
    assert as_mock(PindoraClient.deactivate_reservation_access_code).call_count == 0

    reservation.refresh_from_db()
    assert reservation.access_code_is_active is True


@pytest.mark.django_db
@freeze_time("2023-01-01T00:00:00Z")
@patch_method(PindoraClient.activate_reservation_access_code)
@patch_method(PindoraClient.deactivate_reservation_access_code)
def test_update_pindora_access_code_is_active__already_not_active() -> None:
    now = local_datetime()

    reservation = ReservationFactory.create(
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.BLOCKED,
        access_type=AccessType.ACCESS_CODE,
        access_code_generated_at=local_datetime(),
        access_code_is_active=False,
        begins_at=now + datetime.timedelta(days=1),
        ends_at=now + datetime.timedelta(days=1, hours=1),
    )

    update_pindora_access_code_is_active_task()

    assert as_mock(PindoraClient.activate_reservation_access_code).call_count == 0
    assert as_mock(PindoraClient.deactivate_reservation_access_code).call_count == 0

    reservation.refresh_from_db()
    assert reservation.access_code_is_active is False


@pytest.mark.django_db
@freeze_time("2023-01-01T00:00:00Z")
@patch_method(PindoraClient.activate_reservation_access_code, side_effect=PindoraAPIError())
@patch_method(PindoraClient.deactivate_reservation_access_code, side_effect=PindoraAPIError())
def test_update_pindora_access_code_is_active__activate__pindora_error() -> None:
    now = local_datetime()

    reservation = ReservationFactory.create(
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.NORMAL,
        access_type=AccessType.ACCESS_CODE,
        access_code_generated_at=local_datetime(),
        access_code_is_active=False,
        begins_at=now + datetime.timedelta(days=1),
        ends_at=now + datetime.timedelta(days=1, hours=1),
    )

    update_pindora_access_code_is_active_task()

    assert as_mock(PindoraClient.activate_reservation_access_code).call_count == 1
    assert as_mock(PindoraClient.deactivate_reservation_access_code).call_count == 0

    reservation.refresh_from_db()
    assert reservation.access_code_is_active is False


@pytest.mark.django_db
@freeze_time("2023-01-01T00:00:00Z")
@patch_method(PindoraClient.activate_reservation_access_code, side_effect=PindoraNotFoundError("error"))
@patch_method(PindoraClient.deactivate_reservation_access_code, side_effect=PindoraNotFoundError("error"))
def test_update_pindora_access_code_is_active__activate__pindora_error__404() -> None:
    now = local_datetime()

    reservation = ReservationFactory.create(
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.NORMAL,
        access_type=AccessType.ACCESS_CODE,
        access_code_generated_at=local_datetime(),
        access_code_is_active=False,
        begins_at=now + datetime.timedelta(days=1),
        ends_at=now + datetime.timedelta(days=1, hours=1),
    )

    update_pindora_access_code_is_active_task()

    assert as_mock(PindoraClient.activate_reservation_access_code).call_count == 1
    assert as_mock(PindoraClient.deactivate_reservation_access_code).call_count == 0

    reservation.refresh_from_db()
    assert reservation.access_code_is_active is False


@pytest.mark.django_db
@freeze_time("2023-01-01T00:00:00Z")
@patch_method(PindoraClient.activate_reservation_access_code, side_effect=PindoraAPIError())
@patch_method(PindoraClient.deactivate_reservation_access_code, side_effect=PindoraAPIError())
def test_update_pindora_access_code_is_active__deactivate__pindora_error() -> None:
    now = local_datetime()

    reservation = ReservationFactory.create(
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.BLOCKED,
        access_type=AccessType.ACCESS_CODE,
        access_code_generated_at=local_datetime(),
        access_code_is_active=True,
        begins_at=now + datetime.timedelta(days=1),
        ends_at=now + datetime.timedelta(days=1, hours=1),
    )

    update_pindora_access_code_is_active_task()

    assert as_mock(PindoraClient.activate_reservation_access_code).call_count == 0
    assert as_mock(PindoraClient.deactivate_reservation_access_code).call_count == 1

    reservation.refresh_from_db()
    assert reservation.access_code_is_active is True


@pytest.mark.django_db
@freeze_time("2023-01-01T00:00:00Z")
@patch_method(PindoraClient.activate_reservation_access_code, side_effect=PindoraNotFoundError("error"))
@patch_method(PindoraClient.deactivate_reservation_access_code, side_effect=PindoraNotFoundError("error"))
def test_update_pindora_access_code_is_active__deactivate__pindora_error__404() -> None:
    now = local_datetime()

    reservation = ReservationFactory.create(
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.BLOCKED,
        access_type=AccessType.ACCESS_CODE,
        access_code_generated_at=local_datetime(),
        access_code_is_active=True,
        begins_at=now + datetime.timedelta(days=1),
        ends_at=now + datetime.timedelta(days=1, hours=1),
    )

    update_pindora_access_code_is_active_task()

    assert as_mock(PindoraClient.activate_reservation_access_code).call_count == 0
    assert as_mock(PindoraClient.deactivate_reservation_access_code).call_count == 1

    reservation.refresh_from_db()
    assert reservation.access_code_is_active is False


@pytest.mark.django_db
@freeze_time("2023-01-01T00:00:00Z")
@patch_method(PindoraClient.activate_reservation_access_code)
@patch_method(PindoraClient.deactivate_reservation_access_code)
def test_update_pindora_access_code_is_active__reservation_series_is_ignored() -> None:
    now = local_datetime()

    reservation = ReservationFactory.create(
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.NORMAL,
        access_type=AccessType.ACCESS_CODE,
        access_code_generated_at=local_datetime(),
        access_code_is_active=False,
        begins_at=now + datetime.timedelta(days=1),
        ends_at=now + datetime.timedelta(days=1, hours=1),
        reservation_series=ReservationSeriesFactory.create(),
    )

    update_pindora_access_code_is_active_task()

    assert as_mock(PindoraClient.activate_reservation_access_code).call_count == 0
    assert as_mock(PindoraClient.deactivate_reservation_access_code).call_count == 0

    reservation.refresh_from_db()
    assert reservation.access_code_is_active is False
