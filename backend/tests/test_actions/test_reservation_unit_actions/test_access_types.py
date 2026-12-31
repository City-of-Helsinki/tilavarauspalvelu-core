import datetime

import pytest
from lookup_property import L
from whenever import Instant

from tilavarauspalvelu.enums import AccessType
from utils.date_utils import local_datetime

from tests.factories import ReservationUnitAccessTypeFactory, ReservationUnitFactory
from tests.helpers import freeze_time

pytestmark = [
    pytest.mark.django_db,
]


@freeze_time("2025-01-01T00:00:00Z")
def test_reservation_unit__access_types__end_date() -> None:
    now = local_datetime()

    reservation_unit = ReservationUnitFactory.create()
    ReservationUnitAccessTypeFactory.create(
        reservation_unit=reservation_unit,
        access_type=AccessType.UNRESTRICTED,
        begin_date=now.date(),
    )
    ReservationUnitAccessTypeFactory.create(
        reservation_unit=reservation_unit,
        access_type=AccessType.ACCESS_CODE,
        begin_date=now.date() + datetime.timedelta(days=7),
    )

    qs = reservation_unit.access_types.order_by("begin_date").values(end_date=L("end_date"))
    assert list(qs) == [
        {"end_date": datetime.date(2025, 1, 8)},
        {"end_date": datetime.date.max},
    ]


@freeze_time("2025-01-01T00:00:00Z")
def test_reservation_unit__access_types__end_date__not_annotated__other_reservation_units_ignored() -> None:
    now = local_datetime()

    reservation_unit = ReservationUnitFactory.create()
    first_access_type = ReservationUnitAccessTypeFactory.create(
        reservation_unit=reservation_unit,
        access_type=AccessType.UNRESTRICTED,
        begin_date=now.date(),
    )
    last_access_type = ReservationUnitAccessTypeFactory.create(
        reservation_unit=reservation_unit,
        access_type=AccessType.ACCESS_CODE,
        begin_date=now.date() + datetime.timedelta(days=7),
    )

    other_reservation_unit = ReservationUnitFactory.create()
    ReservationUnitAccessTypeFactory.create(
        reservation_unit=other_reservation_unit,
        access_type=AccessType.UNRESTRICTED,
        begin_date=now.date() + datetime.timedelta(days=2),
    )
    ReservationUnitAccessTypeFactory.create(
        reservation_unit=other_reservation_unit,
        access_type=AccessType.ACCESS_CODE,
        begin_date=now.date() + datetime.timedelta(days=14),
    )

    assert first_access_type.end_date == datetime.date(2025, 1, 8)
    assert last_access_type.end_date == datetime.date.max


@freeze_time("2025-01-01T00:00:00Z")
def test_reservation_unit__access_types__active() -> None:
    now = local_datetime()

    reservation_unit = ReservationUnitFactory.create()
    ReservationUnitAccessTypeFactory.create(
        reservation_unit=reservation_unit,
        access_type=AccessType.UNRESTRICTED,
        begin_date=now.date(),
    )
    ReservationUnitAccessTypeFactory.create(
        reservation_unit=reservation_unit,
        access_type=AccessType.ACCESS_CODE,
        begin_date=now.date() + datetime.timedelta(days=7),
    )

    qs = (
        reservation_unit.access_types
        .active()
        .order_by("begin_date")
        .values("access_type", "begin_date", end_date=L("end_date"))
    )
    assert list(qs) == [
        {
            "access_type": AccessType.UNRESTRICTED,
            "begin_date": datetime.date(2025, 1, 1),
            "end_date": datetime.date(2025, 1, 8),
        },
    ]


@freeze_time("2025-01-01T00:00:00Z")
@pytest.mark.parametrize(
    "access_type",
    [
        AccessType.UNRESTRICTED,
        AccessType.ACCESS_CODE,
        AccessType.PHYSICAL_KEY,
    ],
)
def test_reservation_unit__access_type_at(access_type: AccessType) -> None:
    now = local_datetime()
    past = now - datetime.timedelta(days=1)
    future = now + datetime.timedelta(days=1)

    reservation_unit = ReservationUnitFactory.create(
        access_types__access_type=access_type,
        access_types__begin_date=now.date(),
    )

    assert reservation_unit.actions.get_access_type_at(Instant(past)) is None
    assert reservation_unit.actions.get_access_type_at(Instant(now)) == access_type
    assert reservation_unit.actions.get_access_type_at(Instant(future)) == access_type

    assert reservation_unit.current_access_type == access_type


@freeze_time("2025-01-01T00:00:00Z")
@pytest.mark.parametrize(
    "access_type",
    [
        AccessType.UNRESTRICTED,
        AccessType.ACCESS_CODE,
        AccessType.PHYSICAL_KEY,
    ],
)
def test_reservation_unit__access_type_at__null(access_type: AccessType) -> None:
    now = local_datetime()
    past = now - datetime.timedelta(days=1)
    future = now + datetime.timedelta(days=1)

    reservation_unit = ReservationUnitFactory.create(
        access_types__access_type=access_type,
        access_types__begin_date=future.date(),
    )

    assert reservation_unit.actions.get_access_type_at(Instant(past)) is None
    assert reservation_unit.actions.get_access_type_at(Instant(now)) is None
    assert reservation_unit.actions.get_access_type_at(Instant(future)) == access_type

    assert reservation_unit.current_access_type is None


def test_reservation_unit__get_access_types_on_period() -> None:
    reservation_unit = ReservationUnitFactory.create()

    ReservationUnitAccessTypeFactory.create(
        reservation_unit=reservation_unit,
        access_type=AccessType.UNRESTRICTED,
        begin_date=datetime.date(2025, 1, 1),
    )
    ReservationUnitAccessTypeFactory.create(
        reservation_unit=reservation_unit,
        access_type=AccessType.ACCESS_CODE,
        begin_date=datetime.date(2025, 1, 3),
    )
    ReservationUnitAccessTypeFactory.create(
        reservation_unit=reservation_unit,
        access_type=AccessType.OPENED_BY_STAFF,
        begin_date=datetime.date(2025, 1, 6),
    )

    begin_date = datetime.date(2025, 1, 1)
    end_date = datetime.date(2025, 1, 7)

    mapping = reservation_unit.actions.get_access_types_on_period(begin_date=begin_date, end_date=end_date)

    assert mapping == {
        datetime.date(2025, 1, 1): AccessType.UNRESTRICTED,
        datetime.date(2025, 1, 2): AccessType.UNRESTRICTED,
        datetime.date(2025, 1, 3): AccessType.ACCESS_CODE,
        datetime.date(2025, 1, 4): AccessType.ACCESS_CODE,
        datetime.date(2025, 1, 5): AccessType.ACCESS_CODE,
        datetime.date(2025, 1, 6): AccessType.OPENED_BY_STAFF,
        datetime.date(2025, 1, 7): AccessType.OPENED_BY_STAFF,
    }


def test_reservation_unit__get_access_types_on_period__starts_before_period() -> None:
    reservation_unit = ReservationUnitFactory.create()

    ReservationUnitAccessTypeFactory.create(
        reservation_unit=reservation_unit,
        access_type=AccessType.UNRESTRICTED,
        begin_date=datetime.date(2025, 1, 1),
    )
    ReservationUnitAccessTypeFactory.create(
        reservation_unit=reservation_unit,
        access_type=AccessType.ACCESS_CODE,
        begin_date=datetime.date(2025, 1, 5),
    )

    begin_date = datetime.date(2025, 1, 3)
    end_date = datetime.date(2025, 1, 7)

    mapping = reservation_unit.actions.get_access_types_on_period(begin_date=begin_date, end_date=end_date)

    assert mapping == {
        datetime.date(2025, 1, 3): AccessType.UNRESTRICTED,
        datetime.date(2025, 1, 4): AccessType.UNRESTRICTED,
        datetime.date(2025, 1, 5): AccessType.ACCESS_CODE,
        datetime.date(2025, 1, 6): AccessType.ACCESS_CODE,
        datetime.date(2025, 1, 7): AccessType.ACCESS_CODE,
    }


def test_reservation_unit__get_access_types_on_period__no_active_access_type_in_the_beginning() -> None:
    reservation_unit = ReservationUnitFactory.create()

    ReservationUnitAccessTypeFactory.create(
        reservation_unit=reservation_unit,
        access_type=AccessType.UNRESTRICTED,
        begin_date=datetime.date(2025, 1, 2),
    )
    ReservationUnitAccessTypeFactory.create(
        reservation_unit=reservation_unit,
        access_type=AccessType.ACCESS_CODE,
        begin_date=datetime.date(2025, 1, 5),
    )

    begin_date = datetime.date(2025, 1, 1)
    end_date = datetime.date(2025, 1, 7)

    mapping = reservation_unit.actions.get_access_types_on_period(begin_date=begin_date, end_date=end_date)

    assert mapping == {
        # Value for 'datetime.date(2025, 1, 1)' missing since there is no access type active on that date
        datetime.date(2025, 1, 2): AccessType.UNRESTRICTED,
        datetime.date(2025, 1, 3): AccessType.UNRESTRICTED,
        datetime.date(2025, 1, 4): AccessType.UNRESTRICTED,
        datetime.date(2025, 1, 5): AccessType.ACCESS_CODE,
        datetime.date(2025, 1, 6): AccessType.ACCESS_CODE,
        datetime.date(2025, 1, 7): AccessType.ACCESS_CODE,
    }


def test_reservation_unit__get_access_types_on_period__single() -> None:
    reservation_unit = ReservationUnitFactory.create()

    ReservationUnitAccessTypeFactory.create(
        reservation_unit=reservation_unit,
        access_type=AccessType.UNRESTRICTED,
        begin_date=datetime.date(2025, 1, 1),
    )

    begin_date = datetime.date(2025, 1, 1)
    end_date = datetime.date(2025, 1, 7)

    mapping = reservation_unit.actions.get_access_types_on_period(begin_date=begin_date, end_date=end_date)

    assert mapping == {
        datetime.date(2025, 1, 1): AccessType.UNRESTRICTED,
        datetime.date(2025, 1, 2): AccessType.UNRESTRICTED,
        datetime.date(2025, 1, 3): AccessType.UNRESTRICTED,
        datetime.date(2025, 1, 4): AccessType.UNRESTRICTED,
        datetime.date(2025, 1, 5): AccessType.UNRESTRICTED,
        datetime.date(2025, 1, 6): AccessType.UNRESTRICTED,
        datetime.date(2025, 1, 7): AccessType.UNRESTRICTED,
    }


def test_reservation_unit__get_access_types_on_period__no_access_types() -> None:
    reservation_unit = ReservationUnitFactory.create()

    begin_date = datetime.date(2025, 1, 1)
    end_date = datetime.date(2025, 1, 7)

    mapping = reservation_unit.actions.get_access_types_on_period(begin_date=begin_date, end_date=end_date)

    assert mapping == {}
