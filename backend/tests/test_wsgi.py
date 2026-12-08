from __future__ import annotations

import logging
from typing import TYPE_CHECKING

import pytest
from django.db import connections

from config.wsgi import warm_up_application

if TYPE_CHECKING:
    from pytest_django import Settings


def test_warm_up_application__does_not_use_the_database(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.WARNING):
        warm_up_application()

    assert caplog.records == []
    assert all(connection.connection is None for connection in connections.all())


@pytest.mark.parametrize("allowed_hosts", [["*"], [".example.com"], ["api.example.com", "*"]])
def test_warm_up_application__uses_an_allowed_host(
    settings: Settings,
    caplog: pytest.LogCaptureFixture,
    allowed_hosts: list[str],
) -> None:
    settings.ALLOWED_HOSTS = allowed_hosts

    with caplog.at_level(logging.WARNING):
        warm_up_application()

    assert caplog.records == []
