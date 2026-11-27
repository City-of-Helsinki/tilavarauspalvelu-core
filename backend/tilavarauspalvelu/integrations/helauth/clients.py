from __future__ import annotations

import datetime
import time
from contextlib import suppress
from typing import TYPE_CHECKING, Any

from requests import HTTPError
from social_django.models import DjangoStorage
from social_django.strategy import DjangoStrategy

from config.auth import ProxyTunnistamoOIDCAuthBackend
from tilavarauspalvelu.exceptions import MissingValueError
from tilavarauspalvelu.integrations.sentry import SentryLogger
from utils.date_utils import DEFAULT_TIMEZONE, utc_datetime
from utils.external_service.base_external_service_client import BaseExternalServiceClient

if TYPE_CHECKING:
    from tilavarauspalvelu.integrations.helauth.typing import RefreshResponse
    from tilavarauspalvelu.typing import AnyUser, ExtraData, SessionMapping

__all__ = [
    "KeyCloakClient",
]


class KeyCloakClient(BaseExternalServiceClient):
    SERVICE_NAME = "KeyCloak"
    REQUEST_TIMEOUT_SECONDS = 5

    # The strategy/storage doesn't matter here.
    oidc_backend = ProxyTunnistamoOIDCAuthBackend(strategy=DjangoStrategy(storage=DjangoStorage()))

    @classmethod
    def get_token(cls, *, user: AnyUser, session: SessionMapping) -> str | None:
        """
        Get KeyCloak access token from the user session. Refresh if necessary.

        :return: The access token if one is valid or could be refreshed, None otherwise.
        """
        if user.is_anonymous:
            return None

        leeway = 60
        cutoff = utc_datetime() - datetime.timedelta(seconds=leeway)
        keycloak_access_token: str | None = session.get("keycloak_access_token")
        keycloak_access_token_expires_at: datetime.datetime | None = session.get("keycloak_access_token_expires_at")

        if (
            keycloak_access_token is not None
            and keycloak_access_token_expires_at is not None
            and keycloak_access_token_expires_at.astimezone(DEFAULT_TIMEZONE) >= cutoff
        ):
            return keycloak_access_token

        return cls.refresh_token(user=user, session=session)

    @classmethod
    def refresh_token(
        cls,
        *,
        user: AnyUser,
        session: SessionMapping,
        extra_sentry_details: dict[str, Any] | None = None,
    ) -> str | None:
        """
        Refresh KeyCloak access and refresh tokens.

        :return: The new access token if refresh was successful, None otherwise.
        """
        if user.is_anonymous:
            return None

        social_auth = user.current_social_auth
        if social_auth is None:
            msg = "Unable to get `social_auth` for user."
            SentryLogger.log_message(msg, details={"user": user.pk}, level="error")
            return None

        extra_data: ExtraData = social_auth.extra_data
        keycloak_refresh_token = extra_data["refresh_token"]

        try:
            # Delegate refresh to OAuth backend.
            # The OAuth backend types the response as a plain dict.
            response: RefreshResponse = cls.oidc_backend.refresh_token(token=keycloak_refresh_token)  # type: ignore[assignment]
        except HTTPError as error:
            if error.response is None:
                msg = "An HTTP error from 'raise_for_status' always has a response."
                raise MissingValueError(msg) from error
            error_response = error.response
            error_data = None
            with suppress(ValueError):
                error_data = error_response.json()

            if isinstance(error_data, dict) and error_data.get("error") == "invalid_grant":
                # Catch the known invalid_grant error and set a flag in the session.
                # `KeycloakRefreshTokenExpiredMiddleware` uses the flag to add a response
                # header when the token is rejected.
                session["keycloak_refresh_token_expired"] = True

            details: dict[str, Any] = {
                "user": user.pk,
                "keycloak_refresh_error": {
                    "status_code": error_response.status_code,
                    "body": error_response.text,
                },
            }
            if extra_sentry_details is not None:
                details.update(extra_sentry_details)

            SentryLogger.log_message("Keycloak token refresh failed", details=details, level="error")
            return None

        now = utc_datetime()
        session["keycloak_access_token"] = response["access_token"]
        session["keycloak_access_token_expires_at"] = now + datetime.timedelta(seconds=response["expires_in"])

        extra_data["id_token"] = response["id_token"]
        extra_data["auth_time"] = int(time.time())
        extra_data["token_type"] = response["token_type"]
        extra_data["refresh_token"] = response["refresh_token"]
        extra_data["access_token"] = response["access_token"]
        social_auth.save(update_fields=["extra_data"])

        return response["access_token"]
