import datetime

import pytest
from django.db import connection
from freezegun import freeze_time

from utils.date_utils import local_datetime, utc_datetime

from tests.helpers import exact

# ── Helpers ──


class FreezeTimeTestError(Exception):
    pass


def get_database_time() -> datetime.datetime:
    with connection.cursor() as cursor:
        cursor.execute("SELECT NOW_TT()")
        return cursor.fetchone()[0]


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
