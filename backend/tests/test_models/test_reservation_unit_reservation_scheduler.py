import datetime
from typing import TYPE_CHECKING

import pytest

from tilavarauspalvelu.enums import ReservationStartInterval, ReservationStateChoice
from utils.date_utils import local_datetime, utc_datetime

from tests.factories import (
    ApplicationRoundFactory,
    OriginHaukiResourceFactory,
    ReservableTimeSpanFactory,
    ReservationFactory,
    ReservationUnitFactory,
    SpaceFactory,
)
from tests.helpers import freeze_time

if TYPE_CHECKING:
    from tilavarauspalvelu.models import ReservationUnit


def _get_date(*, month: int = 1, day: int = 1) -> datetime.date:
    return datetime.date(2022, month, day)


def _get_dt(*, month: int = 1, day: int = 1, hour: int, minute: int = 0) -> datetime.datetime:
    return local_datetime(2022, month, day, hour, minute, 0)


@pytest.fixture
def reservation_unit() -> ReservationUnit:
    origin_hauki_resource = OriginHaukiResourceFactory.create(id=999)
    reservation_unit = ReservationUnitFactory.create(
        origin_hauki_resource=origin_hauki_resource,
        spaces=[SpaceFactory.create()],
    )

    ApplicationRoundFactory.create(
        reservation_units=[reservation_unit],
        reservation_period_begin_date=_get_date(month=8, day=1),
        reservation_period_end_date=_get_date(month=12, day=31),
        application_period_begins_at=_get_dt(month=4, day=1, hour=9),
        application_period_ends_at=_get_dt(month=4, day=30, hour=16),
    )
    ReservationFactory.create(
        begins_at=_get_dt(month=4, day=15, hour=12),
        ends_at=_get_dt(month=4, day=15, hour=14),
        reservation_unit=reservation_unit,
        state=ReservationStateChoice.CREATED.value,
    )

    return reservation_unit


@pytest.mark.django_db
@freeze_time("2022-01-01T00:00:00Z")
def test__reservation_unit_reservation_scheduler__get_reservation_unit_possible_start_times(
    reservation_unit: ReservationUnit,
) -> None:
    ReservableTimeSpanFactory.create(
        resource=reservation_unit.origin_hauki_resource,
        start_datetime=_get_dt(month=1, day=1, hour=10),
        end_datetime=_get_dt(month=1, day=1, hour=22),
    )
    ReservableTimeSpanFactory.create(
        resource=reservation_unit.origin_hauki_resource,
        start_datetime=_get_dt(month=1, day=2, hour=10),
        end_datetime=_get_dt(month=1, day=2, hour=22),
    )
    ReservableTimeSpanFactory.create(
        resource=reservation_unit.origin_hauki_resource,
        start_datetime=_get_dt(month=7, day=1, hour=10),
        end_datetime=_get_dt(month=7, day=1, hour=22),
    )

    reservation_unit.reservation_start_interval = ReservationStartInterval.INTERVAL_90_MINUTES
    reservation_unit.save()

    possible_start_times = reservation_unit.actions.get_possible_start_times(on_date=_get_date(month=1, day=1))

    expected = {
        _get_dt(month=1, day=1, hour=10, minute=0).time(),
        _get_dt(month=1, day=1, hour=11, minute=30).time(),
        _get_dt(month=1, day=1, hour=13, minute=0).time(),
        _get_dt(month=1, day=1, hour=14, minute=30).time(),
        _get_dt(month=1, day=1, hour=16, minute=0).time(),
        _get_dt(month=1, day=1, hour=17, minute=30).time(),
        _get_dt(month=1, day=1, hour=19, minute=0).time(),
        _get_dt(month=1, day=1, hour=20, minute=30).time(),
    }

    assert possible_start_times == expected


@pytest.mark.django_db
def test__reservation_unit_reservation_scheduler__possible_start_times__span_ends_at_midnight() -> None:
    reservation_unit = ReservationUnitFactory.create(
        origin_hauki_resource=OriginHaukiResourceFactory.create(),
        reservation_start_interval=ReservationStartInterval.INTERVAL_60_MINUTES,
        min_reservation_duration=datetime.timedelta(hours=1),
    )
    ReservableTimeSpanFactory.create(
        resource=reservation_unit.origin_hauki_resource,
        start_datetime=_get_dt(month=1, day=1, hour=20),
        end_datetime=_get_dt(month=1, day=2, hour=0),
    )

    possible_start_times = reservation_unit.actions.get_possible_start_times(on_date=_get_date(month=1, day=1))

    assert possible_start_times == {
        datetime.time(20, 0),
        datetime.time(21, 0),
        datetime.time(22, 0),
        datetime.time(23, 0),
    }


@pytest.mark.django_db
def test__reservation_unit_reservation_scheduler__get_reservation_unit_possible_start_times__whole_day() -> None:
    reservation_unit = ReservationUnitFactory.create(
        origin_hauki_resource=OriginHaukiResourceFactory.create(),
        reservation_start_interval=ReservationStartInterval.INTERVAL_60_MINUTES,
        min_reservation_duration=datetime.timedelta(hours=24),
        reservation_block_whole_day=True,
    )
    ReservableTimeSpanFactory.create(
        resource=reservation_unit.origin_hauki_resource,
        start_datetime=_get_dt(month=1, day=1, hour=0),
        end_datetime=_get_dt(month=1, day=2, hour=0),
    )

    possible_start_times = reservation_unit.actions.get_possible_start_times(on_date=_get_date(month=1, day=1))

    assert possible_start_times == {datetime.time(0, 0)}


@pytest.mark.django_db
def test__reservation_unit_reservation_scheduler__get_reservation_unit_possible_start_times__over_dst_change() -> None:
    reservation_unit = ReservationUnitFactory.create(
        origin_hauki_resource=OriginHaukiResourceFactory.create(),
        reservation_start_interval=ReservationStartInterval.INTERVAL_60_MINUTES,
        min_reservation_duration=datetime.timedelta(hours=3),
    )
    # The clocks move from 03:00 to 04:00 on this night, so the span is 4 real hours long.
    ReservableTimeSpanFactory.create(
        resource=reservation_unit.origin_hauki_resource,
        start_datetime=local_datetime(2026, 3, 29, 1),
        end_datetime=local_datetime(2026, 3, 29, 6),
    )

    possible_start_times = reservation_unit.actions.get_possible_start_times(on_date=datetime.date(2026, 3, 29))

    assert possible_start_times == {datetime.time(1, 0), datetime.time(2, 0)}


@pytest.mark.django_db
def test__reservation_unit_reservation_scheduler__get_reservation_unit_possible_start_times__skipped_hour() -> None:
    reservation_unit = ReservationUnitFactory.create(
        origin_hauki_resource=OriginHaukiResourceFactory.create(),
        reservation_start_interval=ReservationStartInterval.INTERVAL_60_MINUTES,
        min_reservation_duration=datetime.timedelta(hours=1),
    )
    # The clocks move from 03:00 to 04:00 on this night, so 03:00 does not exist.
    ReservableTimeSpanFactory.create(
        resource=reservation_unit.origin_hauki_resource,
        start_datetime=local_datetime(2026, 3, 29, 1),
        end_datetime=local_datetime(2026, 3, 29, 6),
    )

    possible_start_times = reservation_unit.actions.get_possible_start_times(on_date=datetime.date(2026, 3, 29))

    assert possible_start_times == {
        datetime.time(1, 0),
        datetime.time(2, 0),
        datetime.time(4, 0),
        datetime.time(5, 0),
    }


# The clocks move from 03:00 to 04:00 on this night, and these spans end less than an hour after the change.
@pytest.mark.parametrize(
    ("end_time", "expected_after_gap"),
    [
        (datetime.time(4, 0), set()),
        (datetime.time(4, 15), {datetime.time(4, 0)}),
        (datetime.time(4, 45), {datetime.time(4, 0), datetime.time(4, 15), datetime.time(4, 30)}),
    ],
)
@pytest.mark.django_db
def test__reservation_unit_reservation_scheduler__get_reservation_unit_possible_start_times__ends_after_skipped_hour(
    end_time: datetime.time, expected_after_gap: set[datetime.time]
) -> None:
    reservation_unit = ReservationUnitFactory.create(
        origin_hauki_resource=OriginHaukiResourceFactory.create(),
        reservation_start_interval=ReservationStartInterval.INTERVAL_15_MINUTES,
        min_reservation_duration=datetime.timedelta(minutes=15),
    )
    ReservableTimeSpanFactory.create(
        resource=reservation_unit.origin_hauki_resource,
        start_datetime=local_datetime(2026, 3, 29, 2),
        end_datetime=local_datetime(2026, 3, 29, end_time.hour, end_time.minute),
    )

    possible_start_times = reservation_unit.actions.get_possible_start_times(on_date=datetime.date(2026, 3, 29))

    expected_before_gap = {
        datetime.time(2, 0),
        datetime.time(2, 15),
        datetime.time(2, 30),
        datetime.time(2, 45),
    }
    assert possible_start_times == expected_before_gap | expected_after_gap


@pytest.mark.django_db
def test__reservation_unit_reservation_scheduler__get_reservation_unit_possible_start_times__repeated_hour() -> None:
    reservation_unit = ReservationUnitFactory.create(
        origin_hauki_resource=OriginHaukiResourceFactory.create(),
        reservation_start_interval=ReservationStartInterval.INTERVAL_60_MINUTES,
        min_reservation_duration=datetime.timedelta(hours=3),
    )
    # The clocks move from 04:00 back to 03:00 on this night, so the span is 6 real hours long.
    ReservableTimeSpanFactory.create(
        resource=reservation_unit.origin_hauki_resource,
        start_datetime=local_datetime(2026, 10, 25, 1),
        end_datetime=local_datetime(2026, 10, 25, 6),
    )

    possible_start_times = reservation_unit.actions.get_possible_start_times(on_date=datetime.date(2026, 10, 25))

    assert possible_start_times == {datetime.time(1, 0), datetime.time(2, 0), datetime.time(3, 0)}


@pytest.mark.django_db
def test__reservation_unit_reservation_scheduler__get_reservation_unit_possible_start_times__second_hour() -> None:
    reservation_unit = ReservationUnitFactory.create(
        origin_hauki_resource=OriginHaukiResourceFactory.create(),
        reservation_start_interval=ReservationStartInterval.INTERVAL_15_MINUTES,
        min_reservation_duration=datetime.timedelta(minutes=75),
    )
    # The clocks move from 04:00 back to 03:00 on this night. The span starts at the second 03:15,
    # so it is 90 minutes long, and 03:45 is too late for the minimum duration.
    ReservableTimeSpanFactory.create(
        resource=reservation_unit.origin_hauki_resource,
        start_datetime=utc_datetime(2026, 10, 25, 1, 15),
        end_datetime=local_datetime(2026, 10, 25, 4, 45),
    )

    possible_start_times = reservation_unit.actions.get_possible_start_times(on_date=datetime.date(2026, 10, 25))

    assert possible_start_times == {datetime.time(3, 15), datetime.time(3, 30)}


@pytest.mark.django_db
def test__reservation_unit_reservation_scheduler__get_reservation_unit_possible_start_times__over_midnight() -> None:
    reservation_unit = ReservationUnitFactory.create(
        origin_hauki_resource=OriginHaukiResourceFactory.create(),
        reservation_start_interval=ReservationStartInterval.INTERVAL_60_MINUTES,
        min_reservation_duration=datetime.timedelta(hours=1),
    )
    ReservableTimeSpanFactory.create(
        resource=reservation_unit.origin_hauki_resource,
        start_datetime=local_datetime(2026, 1, 1, 22),
        end_datetime=local_datetime(2026, 1, 2, 2),
    )

    first_day = reservation_unit.actions.get_possible_start_times(on_date=datetime.date(2026, 1, 1))
    second_day = reservation_unit.actions.get_possible_start_times(on_date=datetime.date(2026, 1, 2))

    assert first_day == {datetime.time(22, 0), datetime.time(23, 0)}
    assert second_day == {datetime.time(0, 0), datetime.time(1, 0)}
