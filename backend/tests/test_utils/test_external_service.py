from __future__ import annotations

from unittest import mock

import pytest

from tilavarauspalvelu.integrations.opening_hours.hauki_api_client import HaukiAPIClient
from utils.external_service.errors import ExternalServiceError

from tests.helpers import exact

# ── External service request errors ──


@mock.patch("utils.external_service.base_external_service_client.request", side_effect=TimeoutError)
def test_base_external_service_client__request_error_includes_service_name(request: mock.MagicMock) -> None:
    msg = "Request to HAUKI failed"

    with pytest.raises(ExternalServiceError, match=exact(msg)):
        HaukiAPIClient.request(method="get", url="https://hauki.test/resource/")

    request.assert_called_once_with("get", "https://hauki.test/resource/", timeout=30)
