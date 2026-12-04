from __future__ import annotations

import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

import pytest

from tilavarauspalvelu.services.pricing.application_round_payments import find_paid_reservation_unit_pks

from tests.factories import (
    PriceComponentFactory,
    PriceOptionFactory,
    PricingGroupFactory,
    ReservationUnitFactory,
    ReservationUnitPricingGroupFactory,
    UnitGroupFactory,
)

if TYPE_CHECKING:
    from tilavarauspalvelu.models import PricingGroup, ReservationUnit

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


PERIOD_BEGIN = datetime.date(2027, 5, 1)
PERIOD_END = datetime.date(2027, 8, 31)
JAN_1 = datetime.date(2027, 1, 1)


# ── Helpers ──


def create_unit_using(pricing_group: PricingGroup, begins: datetime.date = JAN_1) -> ReservationUnit:
    reservation_unit = ReservationUnitFactory.create()
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=pricing_group,
        begins=begins,
    )
    return reservation_unit


def find_paid(*reservation_units: ReservationUnit) -> set[int]:
    return find_paid_reservation_unit_pks(
        reservation_unit_pks=[reservation_unit.pk for reservation_unit in reservation_units],
        period_begin=PERIOD_BEGIN,
        period_end=PERIOD_END,
    )


# ── Paid reservation units ──


def test_find_paid_reservation_unit_pks__paid_and_free_units() -> None:
    paid_group = PricingGroupFactory.create()
    PriceComponentFactory.create(pricing_group=paid_group, valid_from=JAN_1, amount=Decimal(10))
    free_group = PricingGroupFactory.create()
    PriceComponentFactory.create(pricing_group=free_group, valid_from=JAN_1, amount=Decimal(0))
    paid_unit = create_unit_using(paid_group)
    free_unit = create_unit_using(free_group)
    unit_without_pricing = ReservationUnitFactory.create()

    assert find_paid(paid_unit, free_unit, unit_without_pricing) == {paid_unit.pk}


def test_find_paid_reservation_unit_pks__paid_option_and_free_option_is_paid() -> None:
    unit_group = UnitGroupFactory.create()
    adults = PriceOptionFactory.create(unit_group=unit_group)
    juniors = PriceOptionFactory.create(unit_group=unit_group)
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=pricing_group, price_option=adults, valid_from=JAN_1, amount=10)
    PriceComponentFactory.create(pricing_group=pricing_group, price_option=juniors, valid_from=JAN_1, amount=0)
    reservation_unit = create_unit_using(pricing_group)

    assert find_paid(reservation_unit) == {reservation_unit.pk}


def test_find_paid_reservation_unit_pks__price_of_deactivated_option_is_not_paid() -> None:
    unit_group = UnitGroupFactory.create()
    adults = PriceOptionFactory.create(unit_group=unit_group, is_active=False)
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=pricing_group, price_option=adults, valid_from=JAN_1, amount=10)
    reservation_unit = create_unit_using(pricing_group)

    assert find_paid(reservation_unit) == set()


# ── Reservation period ──


@pytest.mark.parametrize(
    ("valid_from", "valid_until", "is_paid"),
    [
        pytest.param(JAN_1, PERIOD_BEGIN, False, id="ends on the first day"),
        pytest.param(JAN_1, datetime.date(2027, 5, 2), True, id="ends on the second day"),
        pytest.param(PERIOD_END, None, True, id="begins on the last day"),
        pytest.param(datetime.date(2027, 9, 1), None, False, id="begins after the last day"),
    ],
)
def test_find_paid_reservation_unit_pks__price_must_be_valid_in_the_period(
    valid_from: datetime.date,
    valid_until: datetime.date | None,
    is_paid: bool,
) -> None:
    pricing_group = PricingGroupFactory.create()
    PriceComponentFactory.create(
        pricing_group=pricing_group,
        valid_from=valid_from,
        valid_until=valid_until,
        amount=10,
    )
    reservation_unit = create_unit_using(pricing_group)

    expected = {reservation_unit.pk} if is_paid else set()
    assert find_paid(reservation_unit) == expected


def test_find_paid_reservation_unit_pks__paid_group_from_the_middle_of_the_period() -> None:
    free_group = PricingGroupFactory.create()
    PriceComponentFactory.create(pricing_group=free_group, valid_from=JAN_1, amount=0)
    paid_group = PricingGroupFactory.create()
    PriceComponentFactory.create(pricing_group=paid_group, valid_from=JAN_1, amount=10)
    reservation_unit = create_unit_using(free_group)
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=paid_group,
        begins=datetime.date(2027, 6, 1),
    )

    assert find_paid(reservation_unit) == {reservation_unit.pk}


def test_find_paid_reservation_unit_pks__paid_group_before_and_after_the_period() -> None:
    free_group = PricingGroupFactory.create()
    PriceComponentFactory.create(pricing_group=free_group, valid_from=JAN_1, amount=0)
    paid_group = PricingGroupFactory.create()
    PriceComponentFactory.create(pricing_group=paid_group, valid_from=JAN_1, amount=10)
    reservation_unit = create_unit_using(paid_group)
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=free_group,
        begins=PERIOD_BEGIN,
    )
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=paid_group,
        begins=datetime.date(2027, 9, 1),
    )

    assert find_paid(reservation_unit) == set()
