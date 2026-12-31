from typing import TYPE_CHECKING
from unittest import mock

import pytest

from tilavarauspalvelu.integrations import image_cache
from tilavarauspalvelu.integrations.sentry import SentryLogger

from tests.helpers import as_mock, exact, patch_method

if TYPE_CHECKING:
    from pytest_django import Settings


@mock.patch("tilavarauspalvelu.integrations.image_cache.request")
def test_image_cache_purge__no_action_if_disabled(mock_request: mock.MagicMock) -> None:
    image_cache.purge("foo/bar.jpg")
    assert mock_request.called is False


def test_image_cache_purge__error_if_cache_root_url_missing(settings: Settings) -> None:
    settings.IMAGE_CACHE_ENABLED = True
    settings.IMAGE_CACHE_VARNISH_HOST = ""
    msg = "IMAGE_CACHE_VARNISH_HOST setting is not configured"
    with pytest.raises(image_cache.ImageCacheConfigurationError, match=exact(msg)):
        image_cache.purge("foo/bar.jpg")


def test_image_cache_purge__error_if_cache_purge_key_missing(settings: Settings) -> None:  # NOSONAR python:S4144
    settings.IMAGE_CACHE_ENABLED = True
    settings.IMAGE_CACHE_PURGE_KEY = ""
    msg = "IMAGE_CACHE_PURGE_KEY setting is not configured"
    with pytest.raises(image_cache.ImageCacheConfigurationError, match=exact(msg)):
        image_cache.purge("foo/bar.jpg")


@patch_method(SentryLogger.log_message)
@mock.patch("tilavarauspalvelu.integrations.image_cache.request")
def test_image_cache_purge__makes_correct_request(request: mock.MagicMock, settings: Settings) -> None:
    settings.IMAGE_CACHE_ENABLED = True
    request.return_value = mock.MagicMock(status_code=200)
    image_cache.purge("foo/bar.jpg")
    request.assert_called_with(
        "PURGE",
        "https://fake.test.url/foo/bar.jpg",
        headers={"X-VC-Purge-Key": "test-purge-key", "Host": "test.tilavaraus.url"},
        timeout=60,
    )
    assert as_mock(SentryLogger.log_message).called is False


@patch_method(SentryLogger.log_message)
@mock.patch("tilavarauspalvelu.integrations.image_cache.request")
def test_image_cache_purge__logs_failed_requests(request: mock.MagicMock, settings: Settings) -> None:
    settings.IMAGE_CACHE_ENABLED = True
    request.return_value = mock.MagicMock(status_code=400)

    image_cache.purge("foo/bar.jpg")
    assert as_mock(SentryLogger.log_message).call_count == 1
