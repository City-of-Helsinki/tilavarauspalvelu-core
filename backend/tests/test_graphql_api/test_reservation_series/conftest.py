from typing import TYPE_CHECKING

import pytest
from auditlog.registry import auditlog

from tilavarauspalvelu.models import Reservation

if TYPE_CHECKING:
    from collections.abc import Generator

    from pytest_django import Settings


@pytest.fixture
def reservation_audit_logging(settings: Settings) -> Generator[None]:
    """Register reservations for audit logging, and unregister them after the test."""
    settings.AUDIT_LOGGING_ENABLED = True
    auditlog.register(Reservation, include_fields=["state", "name", "age_group"])
    try:
        yield
    finally:
        auditlog.unregister(Reservation)
