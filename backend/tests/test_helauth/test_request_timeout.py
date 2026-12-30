import pytest
from django.conf import settings
from requests import Timeout
from requests.sessions import Session
from social_core.exceptions import AuthProviderError

from tilavarauspalvelu.integrations.helauth.clients import KeyCloakClient

from tests.helpers import as_mock, patch_method

# ── social-core request timeout ──


@patch_method(Session.request, side_effect=Timeout())
def test_social_auth_request__uses_configured_timeout() -> None:
    assert settings.SOCIAL_AUTH_REQUESTS_TIMEOUT == 5

    with pytest.raises(AuthProviderError):
        KeyCloakClient.oidc_backend.request("https://fake.test/token")

    assert as_mock(Session.request).call_args.kwargs["timeout"] == settings.SOCIAL_AUTH_REQUESTS_TIMEOUT
