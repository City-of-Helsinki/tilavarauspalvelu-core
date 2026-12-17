import datetime
from typing import TYPE_CHECKING

import pytest
from freezegun import freeze_time

from utils.date_utils import DEFAULT_TIMEZONE

from tests.factories import UnitFactory, UnitGroupFactory, UserFactory

if TYPE_CHECKING:
    from collections.abc import Callable

    from tilavarauspalvelu.models import User

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


def test_user__str__last_login_displays_if_has_logged() -> None:
    user = UserFactory.create(
        username="test",
        first_name="First",
        last_name="Last",
        email="test@localhost",
        last_login=datetime.datetime(2023, 5, 16, 15, 0, tzinfo=DEFAULT_TIMEZONE),
    )

    assert str(user) == "Last First (test@localhost) - 16.05.2023 15:00"


def test_user__str__last_login_does_not_display_if_has_not_logged() -> None:
    user = UserFactory.create(
        username="test",
        first_name="First",
        last_name="Last",
        email="test@localhost",
        last_login=None,
    )

    assert str(user) == "Last First (test@localhost)"


def test_user__general_user__has_any_role() -> None:
    user = UserFactory.create()
    assert user.permissions.has_any_role() is False


def test_user__superuser__has_any_role() -> None:
    user = UserFactory.create_superuser()
    assert user.permissions.has_any_role() is True


def test_user__general_admin__has_any_role() -> None:
    user = UserFactory.create_with_general_role()
    assert user.permissions.has_any_role() is True


def test_user__unit_admin__has_any_role() -> None:
    unit = UnitFactory.create()
    user = UserFactory.create_with_unit_role(units=[unit])
    assert user.permissions.has_any_role() is True


def test_user__unit_group_admin__has_any_role() -> None:
    unit_group = UnitGroupFactory.create()
    user = UserFactory.create_with_unit_role(unit_groups=[unit_group])
    assert user.permissions.has_any_role() is True


# ── Session expiry ──────────────────────────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("now", "expected"),
    [
        pytest.param(
            "2026-01-10T12:00:00+02:00",
            datetime.datetime(2026, 1, 11, 5, 0, tzinfo=DEFAULT_TIMEZONE),
            id="day",
        ),
        pytest.param(
            "2026-01-10T04:30:00+02:00",
            datetime.datetime(2026, 1, 10, 5, 0, tzinfo=DEFAULT_TIMEZONE),
            id="before expiry time",
        ),
        pytest.param(
            "2026-01-10T05:00:00+02:00",
            datetime.datetime(2026, 1, 11, 5, 0, tzinfo=DEFAULT_TIMEZONE),
            id="at expiry time",
        ),
        pytest.param(
            "2026-01-10T00:30:00+02:00",
            datetime.datetime(2026, 1, 10, 5, 0, tzinfo=DEFAULT_TIMEZONE),
            id="after midnight",
        ),
        pytest.param(
            "2026-03-28T12:00:00+02:00",
            datetime.datetime(2026, 3, 29, 5, 0, tzinfo=DEFAULT_TIMEZONE),
            id="spring change",
        ),
        pytest.param(
            "2026-10-24T12:00:00+03:00",
            datetime.datetime(2026, 10, 25, 5, 0, tzinfo=DEFAULT_TIMEZONE),
            id="autumn change",
        ),
    ],
)
def test_user__session_expiry__staff_expires_at_next_expiry_time(now: str, expected: datetime.datetime) -> None:
    user = UserFactory.create_with_general_role()

    with freeze_time(now):
        session_expiry = user.actions.get_session_expiry()

    assert session_expiry.astimezone(datetime.UTC) == expected.astimezone(datetime.UTC)


@pytest.mark.parametrize(
    ("now", "expected"),
    [
        pytest.param(
            "2026-01-10T12:00:00+02:00",
            datetime.datetime(2026, 1, 24, 5, 0, tzinfo=DEFAULT_TIMEZONE),
            id="day",
        ),
        pytest.param(
            "2026-01-10T04:30:00+02:00",
            datetime.datetime(2026, 1, 23, 5, 0, tzinfo=DEFAULT_TIMEZONE),
            id="before expiry time",
        ),
        pytest.param(
            "2026-01-10T05:00:00+02:00",
            datetime.datetime(2026, 1, 24, 5, 0, tzinfo=DEFAULT_TIMEZONE),
            id="at expiry time",
        ),
        pytest.param(
            "2026-01-10T00:30:00+02:00",
            datetime.datetime(2026, 1, 23, 5, 0, tzinfo=DEFAULT_TIMEZONE),
            id="after midnight",
        ),
        pytest.param(
            "2026-03-20T04:30:00+02:00",
            datetime.datetime(2026, 4, 3, 5, 0, tzinfo=DEFAULT_TIMEZONE),
            id="spring change",
        ),
        pytest.param(
            "2026-10-20T05:30:00+03:00",
            datetime.datetime(2026, 11, 2, 5, 0, tzinfo=DEFAULT_TIMEZONE),
            id="autumn change",
        ),
    ],
)
def test_user__session_expiry__customer_expires_at_last_expiry_time_before_cookie_age(
    now: str,
    expected: datetime.datetime,
) -> None:
    user = UserFactory.create()

    with freeze_time(now):
        session_expiry = user.actions.get_session_expiry()

    assert session_expiry.astimezone(datetime.UTC) == expected.astimezone(datetime.UTC)


@pytest.mark.parametrize(
    "create_user",
    [
        pytest.param(UserFactory.create_superuser, id="superuser"),
        pytest.param(lambda: UserFactory.create_with_unit_role(units=[UnitFactory.create()]), id="unit role"),
        pytest.param(
            lambda: UserFactory.create_with_unit_role(unit_groups=[UnitGroupFactory.create()]),
            id="unit group role",
        ),
    ],
)
def test_user__session_expiry__every_role_counts_as_staff(create_user: Callable[[], User]) -> None:
    user = create_user()

    with freeze_time("2026-01-10T12:00:00+02:00"):
        session_expiry = user.actions.get_session_expiry()

    expected = datetime.datetime(2026, 1, 11, 5, 0, tzinfo=DEFAULT_TIMEZONE)
    assert session_expiry.astimezone(datetime.UTC) == expected.astimezone(datetime.UTC)


def test_user__session_expiry__is_staff_without_role_counts_as_customer() -> None:
    user = UserFactory.create(is_staff=True)

    with freeze_time("2026-01-10T12:00:00+02:00"):
        session_expiry = user.actions.get_session_expiry()

    expected = datetime.datetime(2026, 1, 24, 5, 0, tzinfo=DEFAULT_TIMEZONE)
    assert session_expiry.astimezone(datetime.UTC) == expected.astimezone(datetime.UTC)
