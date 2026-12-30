import datetime
from typing import TYPE_CHECKING, Any

import pytest

from tilavarauspalvelu.integrations.helauth.clients import KeyCloakClient
from tilavarauspalvelu.integrations.sentry import SentryLogger
from utils.date_utils import local_datetime, utc_datetime

from tests.factories import UserFactory
from tests.helpers import anonymous_user, as_mock, freeze_time, patch_method

from .helpers import ErrorResponse, TokenRequest

if TYPE_CHECKING:
    from tests.test_helauth.helpers import FakeKeycloak

pytestmark = [
    pytest.mark.django_db,
]


# ── Get token ──


def test_keycloak_client__get_token__anonymous_user(keycloak: FakeKeycloak) -> None:
    session: dict[str, Any] = {}

    token = KeyCloakClient.get_token(user=anonymous_user(), session=session)

    assert token is None
    assert session == {}
    assert keycloak.token_requests == []


def test_keycloak_client__get_token__valid_token_in_session(keycloak: FakeKeycloak) -> None:
    user = UserFactory.create_profile_user()
    session = {
        "keycloak_access_token": "session-access-token",
        "keycloak_access_token_expires_at": local_datetime() + datetime.timedelta(minutes=5),
    }

    token = KeyCloakClient.get_token(user=user, session=session)

    assert token == "session-access-token"
    assert keycloak.token_requests == []


# The clocks move from 04:00 back to 03:00 local time at 01:00 UTC on this night.
@freeze_time("2026-10-25T01:10:00Z")
def test_keycloak_client__get_token__expired_token_is_refreshed__over_daylight_saving_time_change(
    keycloak: FakeKeycloak,
) -> None:
    user = UserFactory.create_profile_user()
    # The local time is 03:30, which is later on the clock than the current local time 03:10.
    session = {
        "keycloak_access_token": "session-access-token",
        "keycloak_access_token_expires_at": utc_datetime(2026, 10, 25, 0, 30),
    }

    token = KeyCloakClient.get_token(user=user, session=session)

    assert token == "refreshed-access-token"
    assert session == {
        "keycloak_access_token": "refreshed-access-token",
        "keycloak_access_token_expires_at": utc_datetime(2026, 10, 25, 1, 15),
    }


@freeze_time("2024-01-01T12:00:00+02:00")
def test_keycloak_client__get_token__expired_token_is_refreshed(keycloak: FakeKeycloak) -> None:
    user = UserFactory.create_profile_user()
    assert user.current_social_auth is not None
    refresh_token = user.current_social_auth.extra_data["refresh_token"]
    session = {
        "keycloak_access_token": "session-access-token",
        "keycloak_access_token_expires_at": local_datetime() - datetime.timedelta(minutes=5),
    }

    token = KeyCloakClient.get_token(user=user, session=session)

    assert token == "refreshed-access-token"
    assert keycloak.token_requests == [TokenRequest(grant_type="refresh_token", token=refresh_token)]
    assert session == {
        "keycloak_access_token": "refreshed-access-token",
        "keycloak_access_token_expires_at": local_datetime(2024, 1, 1, 12, 5),
    }

    social_auth = user.social_auth.get()
    assert social_auth.extra_data["id_token"] == keycloak.issued_id_tokens[-1]
    assert social_auth.extra_data["auth_time"] == int(local_datetime().timestamp())
    assert social_auth.extra_data["token_type"] == "Bearer"
    assert social_auth.extra_data["refresh_token"] == "refreshed-refresh-token"
    assert social_auth.extra_data["access_token"] == "refreshed-access-token"


# ── Refresh token ──


def test_keycloak_client__refresh_token__anonymous_user(keycloak: FakeKeycloak) -> None:
    session: dict[str, Any] = {}

    token = KeyCloakClient.refresh_token(user=anonymous_user(), session=session)

    assert token is None
    assert session == {}
    assert keycloak.token_requests == []


@patch_method(SentryLogger.log_message)
def test_keycloak_client__refresh_token__user_without_social_auth(keycloak: FakeKeycloak) -> None:
    user = UserFactory.create()
    session: dict[str, Any] = {}

    token = KeyCloakClient.refresh_token(user=user, session=session)

    assert token is None
    assert session == {}
    assert keycloak.token_requests == []

    as_mock(SentryLogger.log_message).assert_called_once_with(
        "Unable to get `social_auth` for user.",
        details={"user": user.pk},
        level="error",
    )


@patch_method(SentryLogger.log_message)
def test_keycloak_client__refresh_token__invalid_grant_with_unknown_description(keycloak: FakeKeycloak) -> None:
    user = UserFactory.create_profile_user()
    assert user.current_social_auth is not None
    refresh_token = user.current_social_auth.extra_data["refresh_token"]
    keycloak.refresh_error_responses[refresh_token] = ErrorResponse(
        status_code=400,
        error="invalid_grant",
        error_description="Unexpected refresh token error",
    )
    session: dict[str, Any] = {}

    token = KeyCloakClient.refresh_token(user=user, session=session)

    assert token is None
    assert session == {"keycloak_refresh_token_expired": True}
    as_mock(SentryLogger.log_message).assert_called_once_with(
        "Keycloak token refresh failed",
        details={
            "user": user.pk,
            "keycloak_refresh_error": {
                "code": "reauthentication_required",
                "provider_code": "invalid_grant",
                "status_code": 400,
                "detail": "Unexpected refresh token error",
            },
        },
        level="error",
    )

    social_auth = user.social_auth.get()
    assert social_auth.extra_data["refresh_token"] == refresh_token


@pytest.mark.parametrize("error_description", ["Token is not active", "Session not active"])
@patch_method(SentryLogger.log_message)
def test_keycloak_client__refresh_token__expected_expired_token_or_ended_session(
    keycloak: FakeKeycloak,
    error_description: str,
) -> None:
    user = UserFactory.create_profile_user()
    assert user.current_social_auth is not None
    refresh_token = user.current_social_auth.extra_data["refresh_token"]
    keycloak.refresh_error_responses[refresh_token] = ErrorResponse(
        status_code=400,
        error="invalid_grant",
        error_description=error_description,
    )
    session: dict[str, Any] = {}

    token = KeyCloakClient.refresh_token(user=user, session=session)

    assert token is None
    assert session == {"keycloak_refresh_token_expired": True}
    as_mock(SentryLogger.log_message).assert_not_called()


@patch_method(SentryLogger.log_message)
def test_keycloak_client__refresh_token__other_error(keycloak: FakeKeycloak) -> None:
    user = UserFactory.create_profile_user()
    assert user.current_social_auth is not None
    refresh_token = user.current_social_auth.extra_data["refresh_token"]
    keycloak.refresh_error_responses[refresh_token] = ErrorResponse(status_code=401, error="invalid_client")
    session: dict[str, Any] = {}

    token = KeyCloakClient.refresh_token(user=user, session=session)

    assert token is None
    assert session == {}

    as_mock(SentryLogger.log_message).assert_called_once_with(
        "Keycloak token refresh failed",
        details={
            "user": user.pk,
            "keycloak_refresh_error": {
                "code": "invalid_setting",
                "provider_code": "invalid_client",
                "status_code": 401,
                "detail": "",
            },
        },
        level="error",
    )


@patch_method(SentryLogger.log_message)
def test_keycloak_client__refresh_token__error_response_is_not_json(keycloak: FakeKeycloak) -> None:
    user = UserFactory.create_profile_user()
    assert user.current_social_auth is not None
    refresh_token = user.current_social_auth.extra_data["refresh_token"]
    keycloak.refresh_error_responses[refresh_token] = ErrorResponse(status_code=502, text="Bad Gateway")

    session: dict[str, Any] = {}

    token = KeyCloakClient.refresh_token(user=user, session=session)

    assert token is None
    assert session == {}

    as_mock(SentryLogger.log_message).assert_called_once_with(
        "Keycloak token refresh failed",
        details={
            "user": user.pk,
            "keycloak_refresh_error": {
                "code": "unavailable",
                "provider_code": None,
                "status_code": 502,
                "detail": "",
            },
        },
        level="error",
    )
