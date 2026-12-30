import datetime
from typing import TYPE_CHECKING

import pytest
from whenever import Instant

from tilavarauspalvelu.enums import ReservationStateChoice
from tilavarauspalvelu.models import ReservationUnitHierarchy
from utils.date_utils import local_datetime

from tests.factories import ReservationFactory, ReservationUnitFactory, SpaceFactory

if TYPE_CHECKING:
    from tilavarauspalvelu.models import ReservationUnit

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


@pytest.fixture
def res_unit_parent() -> ReservationUnit:
    space_parent = SpaceFactory.create()
    return ReservationUnitFactory.create(spaces=[space_parent])


@pytest.fixture
def res_unit_child_1(res_unit_parent: ReservationUnit) -> ReservationUnit:
    space_child_1 = SpaceFactory.create(parent=res_unit_parent.spaces.get())
    return ReservationUnitFactory.create(spaces=[space_child_1])


@pytest.fixture
def res_unit_child_2(res_unit_parent: ReservationUnit) -> ReservationUnit:
    space_child_2 = SpaceFactory.create(parent=res_unit_parent.spaces.get())
    return ReservationUnitFactory.create(spaces=[space_child_2])


@pytest.fixture
def res_unit_child_2_child(res_unit_child_2: ReservationUnit) -> ReservationUnit:
    space_child_2_child = SpaceFactory.create(parent=res_unit_child_2.spaces.get())
    return ReservationUnitFactory.create(spaces=[space_child_2_child])


def test_reservation_unit__check_reservation_overlap__no_reservations_no_overlaps(
    res_unit_parent: ReservationUnit,
) -> None:
    begin = local_datetime()
    end = begin + datetime.timedelta(minutes=120)

    assert not res_unit_parent.actions.has_overlapping_reservations(
        start_datetime=Instant(begin), end_datetime=Instant(end)
    )


def test_reservation_unit__check_reservation_overlap__same_space__same_time__overlaps(
    res_unit_parent: ReservationUnit,
) -> None:
    begin = local_datetime()
    end = begin + datetime.timedelta(minutes=120)

    ReservationFactory.create(
        reservation_unit=res_unit_parent,
        begins_at=begin,
        ends_at=end,
        state=ReservationStateChoice.CREATED,
    )

    ReservationUnitHierarchy.refresh()

    assert res_unit_parent.actions.has_overlapping_reservations(
        start_datetime=Instant(begin), end_datetime=Instant(end)
    )


def test_reservation_unit__check_reservation_overlap__child__same_time__overlaps(
    res_unit_parent: ReservationUnit,
    res_unit_child_1: ReservationUnit,
) -> None:
    begin = local_datetime()
    end = begin + datetime.timedelta(minutes=120)

    ReservationFactory.create(
        reservation_unit=res_unit_child_1,
        begins_at=begin,
        ends_at=end,
        state=ReservationStateChoice.CREATED,
    )

    ReservationUnitHierarchy.refresh()

    assert res_unit_parent.actions.has_overlapping_reservations(
        start_datetime=Instant(begin), end_datetime=Instant(end)
    )


def test_reservation_unit__check_reservation_overlap__sibling__same_time__does_not_overlap(
    res_unit_child_1: ReservationUnit,
    res_unit_child_2: ReservationUnit,
) -> None:
    begin = local_datetime()
    end = begin + datetime.timedelta(minutes=120)

    ReservationFactory.create(
        reservation_unit=res_unit_child_1,
        begins_at=begin,
        ends_at=end,
        state=ReservationStateChoice.CREATED,
    )

    ReservationUnitHierarchy.refresh()

    assert not res_unit_child_2.actions.has_overlapping_reservations(
        start_datetime=Instant(begin), end_datetime=Instant(end)
    )


def test_reservation_unit__check_reservation_overlap__same_space__partly_same_time__overlaps(
    res_unit_parent: ReservationUnit,
) -> None:
    begin = local_datetime()
    end = begin + datetime.timedelta(minutes=120)

    ReservationFactory.create(
        reservation_unit=res_unit_parent,
        begins_at=begin + datetime.timedelta(minutes=30),
        ends_at=end,
        state=ReservationStateChoice.CREATED,
    )

    ReservationUnitHierarchy.refresh()

    assert res_unit_parent.actions.has_overlapping_reservations(
        start_datetime=Instant(begin), end_datetime=Instant(end)
    )


def test_reservation_unit__check_reservation_overlap__child__partly_same_time__overlaps(
    res_unit_parent: ReservationUnit,
    res_unit_child_1: ReservationUnit,
) -> None:
    begin = local_datetime()
    end = begin + datetime.timedelta(minutes=120)

    ReservationFactory.create(
        reservation_unit=res_unit_child_1,
        begins_at=begin + datetime.timedelta(minutes=30),
        ends_at=end,
        state=ReservationStateChoice.CREATED,
    )

    ReservationUnitHierarchy.refresh()

    assert res_unit_parent.actions.has_overlapping_reservations(
        start_datetime=Instant(begin), end_datetime=Instant(end)
    )


def test_reservation_unit__check_reservation_overlap__child_of_child__same_time__overlaps(
    res_unit_parent: ReservationUnit,
    res_unit_child_2_child: ReservationUnit,
) -> None:
    begin = local_datetime()
    end = begin + datetime.timedelta(minutes=120)

    ReservationFactory.create(
        reservation_unit=res_unit_child_2_child,
        begins_at=begin,
        ends_at=end,
        state=ReservationStateChoice.CREATED,
    )

    ReservationUnitHierarchy.refresh()

    assert res_unit_parent.actions.has_overlapping_reservations(
        start_datetime=Instant(begin), end_datetime=Instant(end)
    )


def test_reservation_unit__check_reservation_overlap__child_of_sibling__same_time__does_not_overlap(
    res_unit_child_1: ReservationUnit,
    res_unit_child_2_child: ReservationUnit,
) -> None:
    begin = local_datetime()
    end = begin + datetime.timedelta(minutes=120)

    ReservationFactory.create(
        reservation_unit=res_unit_child_2_child,
        begins_at=begin,
        ends_at=end,
        state=ReservationStateChoice.CREATED,
    )

    ReservationUnitHierarchy.refresh()

    assert not res_unit_child_1.actions.has_overlapping_reservations(
        start_datetime=Instant(begin), end_datetime=Instant(end)
    )


def test_reservation_unit__check_reservation_overlap__child_parent__same_time__overlaps(
    res_unit_child_2: ReservationUnit,
    res_unit_child_2_child: ReservationUnit,
) -> None:
    begin = local_datetime()
    end = begin + datetime.timedelta(minutes=120)

    ReservationFactory.create(
        reservation_unit=res_unit_child_2,
        begins_at=begin,
        ends_at=end,
        state=ReservationStateChoice.CREATED,
    )

    ReservationUnitHierarchy.refresh()

    assert res_unit_child_2_child.actions.has_overlapping_reservations(
        start_datetime=Instant(begin), end_datetime=Instant(end)
    )
