import datetime
import time

import pytest
from django.db import IntegrityError, connection, transaction

from utils.date_utils import DEFAULT_TIMEZONE, local_datetime, utc_datetime

from tests.helpers import exact, freeze_time

# ── Helpers ──


class FreezeTimeTestError(Exception):
    pass


def get_database_time() -> datetime.datetime:
    with connection.cursor() as cursor:
        cursor.execute("SELECT NOW_TT()")
        return cursor.fetchone()[0]


DATABASE_ERROR = (
    'duplicate key value violates unique constraint "testing_configurations_pkey"\n'
    "DETAIL:  Key (id)=(1) already exists.\n"
)


def create_database_error() -> None:
    with connection.cursor() as cursor:
        cursor.execute("INSERT INTO testing_configurations (id, global_time_offset_seconds) VALUES (1, 0)")


def assert_database_time_is_close_to(expected: datetime.datetime) -> None:
    # The database clock runs also when time is frozen, and the offset is in whole seconds.
    database_time = get_database_time()
    difference = abs(database_time - expected)
    assert difference < datetime.timedelta(seconds=30)


# ── Database time ──


@pytest.mark.django_db
@freeze_time("2024-01-01T12:00:00Z")
def test_freeze_time__database_time__decorator() -> None:
    assert_database_time_is_close_to(datetime.datetime(2024, 1, 1, 12, tzinfo=datetime.UTC))


@pytest.mark.django_db
def test_freeze_time__database_time__reset_after_freeze() -> None:
    with freeze_time("2024-01-01T12:00:00Z"):
        assert_database_time_is_close_to(datetime.datetime(2024, 1, 1, 12, tzinfo=datetime.UTC))

    real_time = utc_datetime()
    assert_database_time_is_close_to(real_time)


@pytest.mark.django_db
def test_freeze_time__database_time__future() -> None:
    with freeze_time(local_datetime(2100, 1, 1, 12)):
        assert_database_time_is_close_to(datetime.datetime(2100, 1, 1, 10, tzinfo=datetime.UTC))

    real_time = utc_datetime()
    assert_database_time_is_close_to(real_time)


@pytest.mark.django_db
def test_freeze_time__database_time__nested_freeze() -> None:
    with freeze_time("2024-01-01T12:00:00Z"):
        with freeze_time("2030-06-01T12:00:00Z"):
            assert_database_time_is_close_to(datetime.datetime(2030, 6, 1, 12, tzinfo=datetime.UTC))

        assert_database_time_is_close_to(datetime.datetime(2024, 1, 1, 12, tzinfo=datetime.UTC))

    real_time = utc_datetime()
    assert_database_time_is_close_to(real_time)


@pytest.mark.django_db
def test_freeze_time__database_time__reset_after_exception() -> None:
    with pytest.raises(FreezeTimeTestError, match=exact("")), freeze_time("2024-01-01T12:00:00Z"):
        raise FreezeTimeTestError

    real_time = utc_datetime()
    assert_database_time_is_close_to(real_time)


@pytest.mark.django_db
def test_freeze_time__database_time__reset_after_exception_in_nested_freeze() -> None:
    with freeze_time("2024-01-01T12:00:00Z"):
        with pytest.raises(FreezeTimeTestError, match=exact("")), freeze_time("2030-06-01T12:00:00Z"):
            raise FreezeTimeTestError

        assert_database_time_is_close_to(datetime.datetime(2024, 1, 1, 12, tzinfo=datetime.UTC))

    real_time = utc_datetime()
    assert_database_time_is_close_to(real_time)


@pytest.mark.django_db
def test_freeze_time__database_time__database_error_is_not_hidden() -> None:
    with pytest.raises(IntegrityError, match=exact(DATABASE_ERROR)), freeze_time("2024-01-01T12:00:00Z"):
        create_database_error()


@pytest.mark.django_db
def test_freeze_time__database_time__reset_after_rollback_of_database_error() -> None:
    with (
        pytest.raises(IntegrityError, match=exact(DATABASE_ERROR)),
        transaction.atomic(),
        freeze_time("2024-01-01T12:00:00Z"),
    ):
        create_database_error()

    real_time = utc_datetime()
    assert_database_time_is_close_to(real_time)


# ── Python time ──


def test_freeze_time__without_database_access() -> None:
    with freeze_time("2024-01-01T12:00:00Z"):
        outer_time = utc_datetime()
        assert outer_time == datetime.datetime(2024, 1, 1, 12, tzinfo=datetime.UTC)

        with freeze_time("2030-06-01T12:00:00Z"):
            inner_time = utc_datetime()
            assert inner_time == datetime.datetime(2030, 6, 1, 12, tzinfo=datetime.UTC)

        restored_time = utc_datetime()
        assert restored_time == datetime.datetime(2024, 1, 1, 12, tzinfo=datetime.UTC)


@pytest.mark.parametrize(
    ("destination", "expected"),
    [
        ("2024-01-01", "2024-01-01T00:00:00+02:00"),
        ("2024-06-01T12:00:00", "2024-06-01T12:00:00+03:00"),
    ],
)
def test_freeze_time__string_without_offset_is_local_time(destination: str, expected: str) -> None:
    with freeze_time(destination):
        local_now = local_datetime()
        assert local_now.isoformat() == expected


# The clocks move from 04:00 back to 03:00 at 01:00 UTC on 2026-10-25, so the hour from 03:00 to 04:00 occurs twice.
@pytest.mark.parametrize(
    ("destination", "expected"),
    [
        (datetime.datetime(2026, 10, 25, 0, 30, tzinfo=datetime.UTC), "2026-10-25T03:30:00+03:00"),
        (datetime.datetime(2026, 10, 25, 1, 30, tzinfo=datetime.UTC), "2026-10-25T03:30:00+02:00"),
        (datetime.datetime(2026, 10, 25, 3, 30, tzinfo=DEFAULT_TIMEZONE, fold=0), "2026-10-25T03:30:00+03:00"),
        (datetime.datetime(2026, 10, 25, 3, 30, tzinfo=DEFAULT_TIMEZONE, fold=1), "2026-10-25T03:30:00+02:00"),
        ("2026-10-25T00:30:00Z", "2026-10-25T03:30:00+03:00"),
        ("2026-10-25T01:30:00Z", "2026-10-25T03:30:00+02:00"),
    ],
)
def test_freeze_time__repeated_autumn_hour(destination: datetime.datetime | str, expected: str) -> None:
    with freeze_time(destination):
        local_now = local_datetime()
        assert local_now.isoformat() == expected

        utc_now = utc_datetime()
        utc_now_in_local_zone = utc_now.astimezone(DEFAULT_TIMEZONE)
        assert utc_now_in_local_zone.isoformat() == expected


@pytest.mark.parametrize(
    "destination",
    [
        datetime.datetime(2024, 6, 1, 12, tzinfo=datetime.UTC),
        datetime.datetime(2024, 6, 1, 15, tzinfo=DEFAULT_TIMEZONE),
        "2024-06-01T12:00:00Z",
        "2024-06-01T15:00:00+03:00",
    ],
)
def test_freeze_time__system_time_zone_is_local(destination: datetime.datetime | str) -> None:
    with freeze_time(destination):
        assert time.tzname == ("EET", "EEST")
        assert time.strftime("%Y-%m-%d %H:%M %z") == "2024-06-01 15:00 +0300"

    assert time.tzname == ("EET", "EEST")
