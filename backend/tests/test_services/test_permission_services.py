import datetime
from typing import TYPE_CHECKING

import pytest
from auditlog.models import LogEntry
from auditlog.registry import auditlog

from tilavarauspalvelu.enums import UserRoleChoice
from tilavarauspalvelu.models import GeneralRole, UnitRole
from tilavarauspalvelu.services.permission_service import deactivate_old_permissions
from utils.date_utils import local_start_of_day

from tests.factories import GeneralRoleFactory, UnitRoleFactory, UserFactory
from tests.helpers import freeze_time

if TYPE_CHECKING:
    from collections.abc import Generator

    from pytest_django import Settings

pytestmark = [
    pytest.mark.django_db,
]


@pytest.fixture
def role_audit_logging(settings: Settings) -> Generator[None]:
    """Register roles for audit logging, and unregister them after the test."""
    settings.AUDIT_LOGGING_ENABLED = True
    auditlog.register(GeneralRole, include_fields=["is_role_active"])
    auditlog.register(UnitRole, include_fields=["is_role_active"])
    try:
        yield
    finally:
        auditlog.unregister(GeneralRole)
        auditlog.unregister(UnitRole)


@freeze_time("2024-01-01T00:00:00Z")
def test_deactivate_old_permissions__last_login_older_than_limit__deactivates_roles_and_staff_flags(
    settings: Settings,
) -> None:
    delta = 1
    settings.PERMISSIONS_VALID_FROM_LAST_LOGIN_DAYS = delta
    last_login = local_start_of_day() - datetime.timedelta(days=delta, seconds=1)

    user = UserFactory.create(is_superuser=True, is_staff=True, last_login=last_login)

    general_role_1 = GeneralRoleFactory.create(user=user, role=UserRoleChoice.ADMIN)
    general_role_2 = GeneralRoleFactory.create(user=user, role=UserRoleChoice.HANDLER)

    unit_role_1 = UnitRoleFactory.create(user=user, role=UserRoleChoice.ADMIN)
    unit_role_2 = UnitRoleFactory.create(user=user, role=UserRoleChoice.HANDLER)

    assert general_role_1.is_role_active is True
    assert general_role_2.is_role_active is True
    assert unit_role_1.is_role_active is True
    assert unit_role_2.is_role_active is True
    assert user.is_staff is True
    assert user.is_superuser is True

    deactivate_old_permissions()

    general_role_1.refresh_from_db()
    general_role_2.refresh_from_db()
    unit_role_1.refresh_from_db()
    unit_role_2.refresh_from_db()
    user.refresh_from_db()

    assert general_role_1.is_role_active is False
    assert general_role_2.is_role_active is False
    assert unit_role_1.is_role_active is False
    assert unit_role_2.is_role_active is False
    assert user.is_staff is False
    assert user.is_superuser is False


@pytest.mark.usefixtures("role_audit_logging")
def test_deactivate_old_permissions__writes_audit_log(settings: Settings) -> None:
    settings.PERMISSIONS_VALID_FROM_LAST_LOGIN_DAYS = 1
    user = UserFactory.create(last_login=local_start_of_day() - datetime.timedelta(days=2))
    general_role = GeneralRoleFactory.create(user=user)
    unit_role = UnitRoleFactory.create(user=user)

    deactivate_old_permissions()

    general_role_entry = LogEntry.objects.get_for_object(general_role).get(action=LogEntry.Action.UPDATE)
    assert general_role_entry.changes_dict == {"is_role_active": ["True", "False"]}
    unit_role_entry = LogEntry.objects.get_for_object(unit_role).get(action=LogEntry.Action.UPDATE)
    assert unit_role_entry.changes_dict == {"is_role_active": ["True", "False"]}


@freeze_time("2024-01-01T00:00:00Z")
def test_deactivate_old_permissions__last_login_at_limit__keeps_roles_and_staff_flags(settings: Settings) -> None:
    delta = 1
    settings.PERMISSIONS_VALID_FROM_LAST_LOGIN_DAYS = delta
    last_login = local_start_of_day() - datetime.timedelta(days=delta)

    user = UserFactory.create(is_superuser=True, is_staff=True, last_login=last_login)

    general_role_1 = GeneralRoleFactory.create(user=user, role=UserRoleChoice.ADMIN)
    general_role_2 = GeneralRoleFactory.create(user=user, role=UserRoleChoice.HANDLER)

    unit_role_1 = UnitRoleFactory.create(user=user, role=UserRoleChoice.ADMIN)
    unit_role_2 = UnitRoleFactory.create(user=user, role=UserRoleChoice.HANDLER)

    assert general_role_1.is_role_active is True
    assert general_role_2.is_role_active is True
    assert unit_role_1.is_role_active is True
    assert unit_role_2.is_role_active is True
    assert user.is_staff is True
    assert user.is_superuser is True

    deactivate_old_permissions()

    general_role_1.refresh_from_db()
    general_role_2.refresh_from_db()
    unit_role_1.refresh_from_db()
    unit_role_2.refresh_from_db()
    user.refresh_from_db()

    assert general_role_1.is_role_active is True
    assert general_role_2.is_role_active is True
    assert unit_role_1.is_role_active is True
    assert unit_role_2.is_role_active is True
    assert user.is_staff is True
    assert user.is_superuser is True
