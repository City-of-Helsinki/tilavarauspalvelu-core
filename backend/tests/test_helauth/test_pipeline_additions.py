import datetime
from typing import TYPE_CHECKING

import pytest
from auditlog.models import LogEntry
from auditlog.registry import auditlog
from django.db import DataError

from tilavarauspalvelu.enums import MunicipalityChoice, ReservationNotification
from tilavarauspalvelu.integrations.helauth.pipeline import (
    migrate_from_tunnistamo_to_keycloak,
    update_user_from_profile,
)
from tilavarauspalvelu.integrations.helsinki_profile.clients import HelsinkiProfileClient
from tilavarauspalvelu.integrations.helsinki_profile.parsers import ssn_to_date
from tilavarauspalvelu.integrations.sentry import SentryLogger
from tilavarauspalvelu.models import Application, GeneralRole, Reservation, ReservationSeries, UnitRole
from utils.date_utils import local_datetime
from utils.external_service.errors import ExternalServiceError

from tests.factories import (
    ApplicationFactory,
    GeneralRoleFactory,
    ReservationFactory,
    ReservationSeriesFactory,
    UnitRoleFactory,
    UserFactory,
)
from tests.factories.helsinki_profile import MyProfileDataFactory
from tests.helpers import ResponseMock, anonymous_user, as_mock, exact, patch_method

from .helpers import mock_request

if TYPE_CHECKING:
    from collections.abc import Generator

    from pytest_django import Settings

pytestmark = [
    pytest.mark.django_db(),
]


@pytest.fixture
def user_audit_logging(settings: Settings) -> Generator[None]:
    """Register the models that a user owns for audit logging, and unregister them after the test."""
    settings.AUDIT_LOGGING_ENABLED = True
    models = [GeneralRole, UnitRole, Application, Reservation, ReservationSeries]
    for model in models:
        auditlog.register(model, include_fields=["user"])

    try:
        yield
    finally:
        for model in models:
            auditlog.unregister(model)


# ── Update user from profile ──


@patch_method(HelsinkiProfileClient.get_token, return_value="foo")
@patch_method(
    HelsinkiProfileClient.request,
    return_value=ResponseMock(
        json_data={
            "data": {
                "myProfile": {
                    "id": "foo",
                    "verifiedPersonalInformation": {
                        "nationalIdentificationNumber": "010101A1234",
                    },
                },
            },
        }
    ),
)
def test_update_user_from_profile__prefill_info_not_available_in_response() -> None:
    # given:
    # - There is a user without profile info
    user = UserFactory.create(profile_id="", date_of_birth=None)

    # when:
    # - This user's info is updated from profile
    request = mock_request(user)
    update_user_from_profile(request)

    # then:
    # - The user's profile id and date of birth are updated
    user.refresh_from_db()
    assert user.profile_id == "foo"
    assert user.date_of_birth == datetime.date(2001, 1, 1)

    # Session is mocked, so we need to check the set status from the mock call and its arguments
    session_call = as_mock(request.session).mock_calls[0].args
    assert session_call[0] == "reservation_prefill_info"
    assert session_call[1] == {
        "municipality": None,
        "reservee_address_zip": None,
        "reservee_email": None,
        "reservee_first_name": None,
        "reservee_last_name": None,
        "reservee_phone": None,
    }


@patch_method(HelsinkiProfileClient.get_token, return_value="foo")
@patch_method(HelsinkiProfileClient.request)
def test_update_user_from_profile__store_prefill_info_in_session_storage() -> None:
    # given:
    # - There is a user without profile info
    user = UserFactory.create(profile_id="", date_of_birth=None)

    # when:
    # - This user's info is updated from profile
    profile_data = MyProfileDataFactory.create_basic(
        id="foo",
        verifiedPersonalInformation__nationalIdentificationNumber="010101A1234",
    )
    as_mock(HelsinkiProfileClient.request).return_value = ResponseMock(json_data={"data": {"myProfile": profile_data}})

    request = mock_request(user)
    update_user_from_profile(request)

    # then:
    # - The user's profile id and date of birth are updated
    user.refresh_from_db()
    assert user.profile_id == "foo"
    assert user.date_of_birth == datetime.date(2001, 1, 1)

    # Session is mocked, so we need to check the set status from the mock call and its arguments
    session_call = as_mock(request.session).mock_calls[0].args
    assert session_call[0] == "reservation_prefill_info"
    assert session_call[1] == {
        "municipality": MunicipalityChoice.HELSINKI.value,
        "reservee_address_zip": "00100",
        "reservee_email": "user@example.com",
        "reservee_first_name": "Example",
        "reservee_last_name": "User",
        "reservee_phone": "0123456789",
    }


@patch_method(HelsinkiProfileClient.get_token, return_value="foo")
@patch_method(HelsinkiProfileClient.request)
def test_update_user_from_profile__has_profile_id__missing_date_of_birth() -> None:
    user = UserFactory.create(profile_id="foo", date_of_birth=None)

    profile_data = MyProfileDataFactory.create_basic(
        id="foo",
        verifiedPersonalInformation__nationalIdentificationNumber="010101A1234",
    )
    as_mock(HelsinkiProfileClient.request).return_value = ResponseMock(json_data={"data": {"myProfile": profile_data}})

    request = mock_request(user)
    update_user_from_profile(request)

    user.refresh_from_db()
    assert user.date_of_birth == datetime.date(2001, 1, 1)


@patch_method(HelsinkiProfileClient.get_token, return_value="foo")
@patch_method(HelsinkiProfileClient.request)
def test_update_user_from_profile__has_profile_id_and_date_of_birth__not_overwritten() -> None:
    user = UserFactory.create(profile_id="foo", date_of_birth=datetime.date(1990, 2, 3))

    profile_data = MyProfileDataFactory.create_basic(
        id="bar",
        verifiedPersonalInformation__nationalIdentificationNumber="010101A1234",
    )
    as_mock(HelsinkiProfileClient.request).return_value = ResponseMock(json_data={"data": {"myProfile": profile_data}})

    request = mock_request(user)
    update_user_from_profile(request)

    user.refresh_from_db()
    assert user.profile_id == "foo"
    assert user.date_of_birth == datetime.date(1990, 2, 3)

    session_call = as_mock(request.session).mock_calls[0].args
    assert session_call[0] == "reservation_prefill_info"


@patch_method(HelsinkiProfileClient.get_token, return_value="foo")
@patch_method(HelsinkiProfileClient.request)
def test_update_user_from_profile__profile_missing_id_and_birthday() -> None:
    user = UserFactory.create(profile_id="", date_of_birth=None)

    profile_data = MyProfileDataFactory.create_basic(
        id=None,
        verifiedPersonalInformation=None,
    )
    as_mock(HelsinkiProfileClient.request).return_value = ResponseMock(json_data={"data": {"myProfile": profile_data}})

    update_user_from_profile(mock_request(user))

    user.refresh_from_db()
    assert user.profile_id == ""
    assert user.date_of_birth is None


@patch_method(HelsinkiProfileClient.request)
def test_update_user_from_profile__anonymous_user() -> None:
    request = mock_request(anonymous_user())

    update_user_from_profile(request)

    assert as_mock(HelsinkiProfileClient.request).call_count == 0
    assert as_mock(request.session).mock_calls == []


@patch_method(HelsinkiProfileClient.get_token, return_value=None)
@patch_method(HelsinkiProfileClient.request, return_value=ResponseMock(json_data={}))
@patch_method(SentryLogger.log_message)
def test_update_user_from_profile_logs_to_sentry_if_unsuccessful() -> None:
    # given:
    # - There is a user without profile info
    user = UserFactory.create(profile_id="", date_of_birth=None)

    # when:
    # - This user's info is updated from profile
    update_user_from_profile(request=mock_request(user))

    assert as_mock(SentryLogger.log_message).call_count == 1
    log_message = as_mock(SentryLogger.log_message).mock_calls[0][1][0]
    assert log_message == "Helsinki profile: Could not fetch JWT from Tunnistamo."


@patch_method(HelsinkiProfileClient.get_token, return_value="token")
@patch_method(HelsinkiProfileClient.request, return_value=ResponseMock(json_data={"errors": [{"message": "foo"}]}))
@patch_method(SentryLogger.log_exception)
@patch_method(SentryLogger.log_message)
def test_update_user_from_profile_logs_to_sentry_if_raises() -> None:
    user = UserFactory.create(profile_id="", date_of_birth=None)

    msg = 'Helsinki profile: Response contains errors. [{"message": "foo"}]'
    with pytest.raises(ExternalServiceError, match=exact(msg)):
        update_user_from_profile(request=mock_request(user))

    assert as_mock(SentryLogger.log_message).call_count == 1
    assert as_mock(SentryLogger.log_exception).call_count == 1


# ── SSN to date ──


@pytest.mark.parametrize(
    ("id_number", "expected"),
    [
        ("010101+1234", datetime.date(1801, 1, 1)),
        ("020201-1234", datetime.date(1901, 2, 2)),
        ("030301A1234", datetime.date(2001, 3, 3)),
        ("040401B1234", datetime.date(2001, 4, 4)),
        ("050501C1234", datetime.date(2001, 5, 5)),
        ("060601D1234", datetime.date(2001, 6, 6)),
        ("070701E1234", datetime.date(2001, 7, 7)),
        ("080801F1234", datetime.date(2001, 8, 8)),
        ("090901U1234", datetime.date(1901, 9, 9)),
        ("101001V1234", datetime.date(1901, 10, 10)),
        ("111101W1234", datetime.date(1901, 11, 11)),
        ("121201X1234", datetime.date(1901, 12, 12)),
        ("130101Y1234", datetime.date(1901, 1, 13)),
        ("010101H1234", None),
        ("010101-123", None),
        ("01010-12345", None),
        ("010101-", None),
    ],
)
def test_ssn_to_date(id_number: str, expected: datetime.date | None) -> None:
    assert ssn_to_date(id_number) == expected


# ── Migrate from Tunnistamo to Keycloak ──


def test_migrate_from_tunnistamo_to_keycloak() -> None:
    # Oldest user is ignored.
    oldest_user = UserFactory.create(
        last_name="Oldest",
        email="foo@example.com",
        profile_id="",
        is_active=True,
        reservation_notification=ReservationNotification.NONE,
        date_joined=local_datetime(2020, 1, 1),
    )
    old_user = UserFactory.create(
        last_name="Old",
        email="foo@example.com",
        profile_id="",
        is_staff=True,
        is_superuser=True,
        is_active=True,
        reservation_notification=ReservationNotification.ONLY_HANDLING_REQUIRED,
        date_joined=local_datetime(2021, 1, 1),
    )

    application = ApplicationFactory.create(user=old_user)
    reservation = ReservationFactory.create(user=old_user)
    reservation_series = ReservationSeriesFactory.create(user=old_user)
    general_role = GeneralRoleFactory.create(user=old_user)
    unit_role = UnitRoleFactory.create(user=old_user)

    new_user = UserFactory.create(
        last_name="New",
        email="foo@example.com",
        profile_id="",
        is_staff=False,
        is_superuser=False,
        is_active=True,
        reservation_notification=ReservationNotification.ALL,
        date_joined=local_datetime(2022, 1, 1),
    )

    migrate_from_tunnistamo_to_keycloak(user=new_user, email=new_user.email)

    application.refresh_from_db()
    reservation.refresh_from_db()
    reservation_series.refresh_from_db()
    general_role.refresh_from_db()
    unit_role.refresh_from_db()

    new_user.refresh_from_db()
    old_user.refresh_from_db()
    oldest_user.refresh_from_db()

    assert application.user == new_user
    assert reservation.user == new_user
    assert reservation_series.user == new_user
    assert general_role.user == new_user
    assert unit_role.user == new_user

    assert new_user.is_active is True
    assert new_user.is_staff is True
    assert new_user.is_superuser is True
    assert new_user.reservation_notification == ReservationNotification.ONLY_HANDLING_REQUIRED

    assert old_user.is_active is False
    assert old_user.last_name == "Old EXPIRED"

    assert oldest_user.is_active is False
    assert oldest_user.last_name == "Oldest EXPIRED"


@pytest.mark.usefixtures("user_audit_logging")
def test_migrate_from_tunnistamo_to_keycloak__writes_audit_log() -> None:
    old_user = UserFactory.create(email="foo@example.com", profile_id="", date_joined=local_datetime(2021, 1, 1))
    owned = [
        GeneralRoleFactory.create(user=old_user),
        UnitRoleFactory.create(user=old_user),
        ApplicationFactory.create(user=old_user),
        ReservationFactory.create(user=old_user),
        ReservationSeriesFactory.create(user=old_user),
    ]
    new_user = UserFactory.create(email="foo@example.com", profile_id="", date_joined=local_datetime(2022, 1, 1))

    migrate_from_tunnistamo_to_keycloak(user=new_user, email=new_user.email)

    for instance in owned:
        entry = LogEntry.objects.get_for_object(instance).get(action=LogEntry.Action.UPDATE)
        assert set(entry.changes_dict) == {"user"}


def test_migrate_from_tunnistamo_to_keycloak__error_changes_nothing() -> None:
    old_user = UserFactory.create(
        email="foo@example.com",
        profile_id="",
        is_superuser=True,
        username="old",
        last_name="x" * 150,  # The maximum length, so the " EXPIRED" suffix does not fit.
        date_joined=local_datetime(2021, 1, 1),
    )
    reservation = ReservationFactory.create(user=old_user)
    new_user = UserFactory.create(email="foo@example.com", profile_id="", date_joined=local_datetime(2022, 1, 1))

    msg = "value too long for type character varying(150)"
    with pytest.raises(DataError, match=exact(msg)):
        migrate_from_tunnistamo_to_keycloak(user=new_user, email=new_user.email)

    reservation.refresh_from_db()
    assert reservation.user == old_user

    old_user.refresh_from_db()
    assert old_user.is_active is True

    new_user.refresh_from_db()
    assert new_user.is_superuser is False


def test_migrate_from_tunnistamo_to_keycloak__newer_account_is_not_the_logged_in_user() -> None:
    ad_user = UserFactory.create(
        last_name="AD",
        email="foo@example.com",
        profile_id="",
        is_staff=True,
        is_superuser=True,
        is_active=True,
        date_joined=local_datetime(2022, 1, 1),
    )
    unit_role = UnitRoleFactory.create(user=ad_user)

    newer_user = UserFactory.create(
        last_name="Newer",
        email="foo@example.com",
        profile_id="",
        is_staff=False,
        is_superuser=False,
        is_active=True,
        date_joined=local_datetime(2023, 1, 1),
    )

    migrate_from_tunnistamo_to_keycloak(user=ad_user, email=ad_user.email)

    unit_role.refresh_from_db()
    ad_user.refresh_from_db()
    newer_user.refresh_from_db()

    assert unit_role.user == ad_user

    assert ad_user.is_active is True
    assert ad_user.is_superuser is True

    assert newer_user.is_active is True
    assert newer_user.is_superuser is False
