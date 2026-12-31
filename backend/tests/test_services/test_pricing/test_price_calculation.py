import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
from whenever import Instant

from tilavarauspalvelu.enums import PaymentType, PriceComponentKind, PriceUnit
from tilavarauspalvelu.exceptions import PriceCalculationError
from tilavarauspalvelu.services.pricing.price_calculation import calculate_price_with_data, load_pricing_data
from utils.date_utils import local_datetime

from tests.factories import (
    PriceComponentFactory,
    PriceOptionFactory,
    PricingGroupFactory,
    ReservationUnitFactory,
    ReservationUnitPricingGroupFactory,
    UnitGroupFactory,
)
from tests.helpers import exact

if TYPE_CHECKING:
    from pytest_django import DjangoAssertNumQueries

    from tilavarauspalvelu.models import PriceOption, ReservationUnit, ReservationUnitPricingGroup, UnitGroup
    from tilavarauspalvelu.services.pricing.price_calculation import PriceCalculation

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


JAN_1 = datetime.date(2026, 1, 1)
MAR_1 = datetime.date(2026, 3, 1)
MAR_2 = datetime.date(2026, 3, 2)


# ── Helpers ──


def create_pricing_group_row(
    *,
    unit_group: UnitGroup | None = None,
    payment_type: PaymentType | None = PaymentType.ONLINE,
) -> ReservationUnitPricingGroup:
    """A reservation unit that uses a new pricing group from January 1st onward."""
    reservation_unit = ReservationUnitFactory.create(payment_type=payment_type)
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    return ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=pricing_group,
        begins=JAN_1,
    )


def calculate_price_for_one_unit(
    *,
    reservation_unit: ReservationUnit,
    price_option: PriceOption | None,
    begin: datetime.datetime,
    end: datetime.datetime,
) -> PriceCalculation:
    pricing_data = load_pricing_data(reservation_unit_pks=[reservation_unit.pk])
    return calculate_price_with_data(
        pricing_data=pricing_data,
        reservation_unit=reservation_unit,
        price_option=price_option,
        begin=Instant(begin),
        end=Instant(end),
    )


# ── One price ──


def test_calculate_price_with_data__hourly_price() -> None:
    row = create_pricing_group_row(payment_type=PaymentType.ON_SITE)
    reservation_unit = row.reservation_unit
    pricing_group = row.pricing_group
    component = PriceComponentFactory.create(
        pricing_group=pricing_group,
        valid_from=JAN_1,
        amount=Decimal(10),
        price_unit=PriceUnit.PER_HOUR,
    )

    result = calculate_price_for_one_unit(
        reservation_unit=reservation_unit,
        price_option=None,
        begin=local_datetime(2026, 2, 1, 10),
        end=local_datetime(2026, 2, 1, 12),
    )

    assert len(result.lines) == 1
    assert result.lines[0].component == component
    assert result.lines[0].quantity == Decimal(2)
    assert result.lines[0].unit_amount == Decimal(10)
    assert result.lines[0].amount == Decimal("20.00")
    assert result.total == Decimal("20.00")
    assert result.payment_type == PaymentType.ON_SITE
    assert result.can_apply_for_discount is False


def test_calculate_price_with_data__duration_is_rounded_up_to_15_minutes() -> None:
    row = create_pricing_group_row()
    reservation_unit = row.reservation_unit
    pricing_group = row.pricing_group
    PriceComponentFactory.create(
        pricing_group=pricing_group,
        valid_from=JAN_1,
        amount=Decimal(10),
        price_unit=PriceUnit.PER_HOUR,
    )

    result = calculate_price_for_one_unit(
        reservation_unit=reservation_unit,
        price_option=None,
        begin=local_datetime(2026, 2, 1, 10),
        end=local_datetime(2026, 2, 1, 11, 10),
    )

    assert result.lines[0].quantity == Decimal("1.25")
    assert result.total == Decimal("12.50")


@pytest.mark.parametrize(
    ("date", "expected_hours"),
    [
        (datetime.date(2026, 3, 29), Decimal(5)),
        (datetime.date(2026, 10, 25), Decimal(7)),
    ],
)
def test_calculate_price_with_data__daylight_saving_change_counts_real_hours(
    date: datetime.date, expected_hours: Decimal
) -> None:
    row = create_pricing_group_row()
    reservation_unit = row.reservation_unit
    pricing_group = row.pricing_group
    PriceComponentFactory.create(
        pricing_group=pricing_group,
        valid_from=JAN_1,
        amount=Decimal(10),
        price_unit=PriceUnit.PER_HOUR,
    )

    result = calculate_price_for_one_unit(
        reservation_unit=reservation_unit,
        price_option=None,
        begin=local_datetime(date.year, date.month, date.day, 0),
        end=local_datetime(date.year, date.month, date.day, 6),
    )

    assert result.lines[0].quantity == expected_hours
    assert result.total == expected_hours * 10


def test_calculate_price_with_data__fixed_price() -> None:
    row = create_pricing_group_row()
    reservation_unit = row.reservation_unit
    pricing_group = row.pricing_group
    PriceComponentFactory.create(
        pricing_group=pricing_group,
        valid_from=JAN_1,
        amount=Decimal(50),
        price_unit=PriceUnit.FIXED,
    )

    result = calculate_price_for_one_unit(
        reservation_unit=reservation_unit,
        price_option=None,
        begin=local_datetime(2026, 2, 1, 10),
        end=local_datetime(2026, 2, 1, 15),
    )

    assert result.lines[0].quantity == Decimal(1)
    assert result.total == Decimal("50.00")


def test_calculate_price_with_data__free() -> None:
    row = create_pricing_group_row()
    reservation_unit = row.reservation_unit
    pricing_group = row.pricing_group
    PriceComponentFactory.create_free(pricing_group=pricing_group, valid_from=JAN_1, can_apply_for_discount=False)

    result = calculate_price_for_one_unit(
        reservation_unit=reservation_unit,
        price_option=None,
        begin=local_datetime(2026, 2, 1, 10),
        end=local_datetime(2026, 2, 1, 12),
    )

    assert result.total == Decimal("0.00")
    assert result.payment_type is None


def test_calculate_price_with_data__can_apply_for_discount() -> None:
    row = create_pricing_group_row()
    reservation_unit = row.reservation_unit
    pricing_group = row.pricing_group
    PriceComponentFactory.create(pricing_group=pricing_group, valid_from=JAN_1, can_apply_for_discount=True)

    result = calculate_price_for_one_unit(
        reservation_unit=reservation_unit,
        price_option=None,
        begin=local_datetime(2026, 2, 1, 10),
        end=local_datetime(2026, 2, 1, 12),
    )

    assert result.can_apply_for_discount is True


# ── Price units ──


def test_calculate_price_with_data__per_15_minutes() -> None:
    row = create_pricing_group_row()
    PriceComponentFactory.create(
        pricing_group=row.pricing_group,
        valid_from=JAN_1,
        amount=Decimal(5),
        price_unit=PriceUnit.PER_15_MINS,
    )

    result = calculate_price_for_one_unit(
        reservation_unit=row.reservation_unit,
        price_option=None,
        begin=local_datetime(2026, 2, 1, 10),
        end=local_datetime(2026, 2, 1, 11),
    )

    assert result.lines[0].quantity == Decimal(4)
    assert result.total == Decimal("20.00")


@pytest.mark.parametrize(
    ("end_hour", "expected_quantity"),
    [
        (20, Decimal(1)),
        (21, Decimal(2)),
    ],
)
def test_calculate_price_with_data__per_half_day_counts_started_12_hour_units(
    end_hour: int, expected_quantity: Decimal
) -> None:
    row = create_pricing_group_row()
    PriceComponentFactory.create(
        pricing_group=row.pricing_group,
        valid_from=JAN_1,
        amount=Decimal(50),
        price_unit=PriceUnit.PER_HALF_DAY,
    )

    result = calculate_price_for_one_unit(
        reservation_unit=row.reservation_unit,
        price_option=None,
        begin=local_datetime(2026, 2, 1, 8),
        end=local_datetime(2026, 2, 1, end_hour),
    )

    assert result.lines[0].quantity == expected_quantity
    assert result.total == Decimal(50) * expected_quantity


def test_calculate_price_with_data__per_week() -> None:
    row = create_pricing_group_row()
    PriceComponentFactory.create(
        pricing_group=row.pricing_group,
        valid_from=JAN_1,
        amount=Decimal(300),
        price_unit=PriceUnit.PER_WEEK,
    )

    result = calculate_price_for_one_unit(
        reservation_unit=row.reservation_unit,
        price_option=None,
        begin=local_datetime(2026, 2, 1, 10),
        end=local_datetime(2026, 2, 3, 10),
    )

    assert result.lines[0].quantity == Decimal(1)
    assert result.total == Decimal("300.00")


@pytest.mark.parametrize(
    ("price_unit", "begin_date", "end_date"),
    [
        (PriceUnit.PER_DAY, datetime.date(2026, 3, 29), datetime.date(2026, 3, 30)),
        (PriceUnit.PER_DAY, datetime.date(2026, 10, 25), datetime.date(2026, 10, 26)),
        (PriceUnit.PER_WEEK, datetime.date(2026, 3, 23), datetime.date(2026, 3, 30)),
        (PriceUnit.PER_WEEK, datetime.date(2026, 10, 19), datetime.date(2026, 10, 26)),
    ],
)
def test_calculate_price_with_data__day_and_week_units_follow_the_local_calendar_over_daylight_saving_change(
    price_unit: PriceUnit, begin_date: datetime.date, end_date: datetime.date
) -> None:
    row = create_pricing_group_row()
    PriceComponentFactory.create(
        pricing_group=row.pricing_group,
        valid_from=JAN_1,
        amount=Decimal(100),
        price_unit=price_unit,
    )

    result = calculate_price_for_one_unit(
        reservation_unit=row.reservation_unit,
        price_option=None,
        begin=local_datetime(begin_date.year, begin_date.month, begin_date.day, 0),
        end=local_datetime(end_date.year, end_date.month, end_date.day, 0),
    )

    assert result.lines[0].quantity == Decimal(1)
    assert result.total == Decimal("100.00")


# The clocks move from 03:00 to 04:00 on 2026-03-29, so a day unit that starts at 03:30 the day before ends at 04:30.
@pytest.mark.parametrize(
    ("end_minute", "expected_quantity"),
    [
        (30, Decimal(1)),
        (45, Decimal(2)),
    ],
)
def test_calculate_price_with_data__day_unit_ends_in_the_spring_gap(
    end_minute: int, expected_quantity: Decimal
) -> None:
    row = create_pricing_group_row()
    PriceComponentFactory.create(
        pricing_group=row.pricing_group,
        valid_from=JAN_1,
        amount=Decimal(100),
        price_unit=PriceUnit.PER_DAY,
    )

    result = calculate_price_for_one_unit(
        reservation_unit=row.reservation_unit,
        price_option=None,
        begin=local_datetime(2026, 3, 28, 3, 30),
        end=local_datetime(2026, 3, 29, 4, end_minute),
    )

    assert result.lines[0].quantity == expected_quantity
    assert result.total == Decimal(100) * expected_quantity


# Only the unit boundary on 2026-03-29 moves to 04:30. The later units start at 03:30 again.
@pytest.mark.parametrize(
    ("price_unit", "begin", "end", "expected_quantity"),
    [
        (PriceUnit.PER_DAY, local_datetime(2026, 3, 28, 3, 30), local_datetime(2026, 3, 31, 3, 30), Decimal(3)),
        (PriceUnit.PER_DAY, local_datetime(2026, 3, 28, 3, 30), local_datetime(2026, 3, 31, 4, 0), Decimal(4)),
        (PriceUnit.PER_WEEK, local_datetime(2026, 3, 22, 3, 30), local_datetime(2026, 4, 5, 3, 30), Decimal(2)),
        (PriceUnit.PER_WEEK, local_datetime(2026, 3, 22, 3, 30), local_datetime(2026, 4, 5, 4, 0), Decimal(3)),
    ],
)
def test_calculate_price_with_data__units_after_the_spring_gap_keep_the_wall_clock_time(
    price_unit: PriceUnit, begin: datetime.datetime, end: datetime.datetime, expected_quantity: Decimal
) -> None:
    row = create_pricing_group_row()
    PriceComponentFactory.create(
        pricing_group=row.pricing_group,
        valid_from=JAN_1,
        amount=Decimal(100),
        price_unit=price_unit,
    )

    result = calculate_price_for_one_unit(
        reservation_unit=row.reservation_unit,
        price_option=None,
        begin=begin,
        end=end,
    )

    assert result.lines[0].quantity == expected_quantity
    assert result.total == Decimal(100) * expected_quantity


# The clocks move from 04:00 back to 03:00 on 2026-10-25, so 12 real hours from midnight end at 11:00.
@pytest.mark.parametrize(
    ("end_minute", "expected_quantity"),
    [
        (0, Decimal(1)),
        (15, Decimal(2)),
    ],
)
def test_calculate_price_with_data__half_day_unit_is_12_real_hours_over_daylight_saving_change(
    end_minute: int, expected_quantity: Decimal
) -> None:
    row = create_pricing_group_row()
    PriceComponentFactory.create(
        pricing_group=row.pricing_group,
        valid_from=JAN_1,
        amount=Decimal(50),
        price_unit=PriceUnit.PER_HALF_DAY,
    )

    result = calculate_price_for_one_unit(
        reservation_unit=row.reservation_unit,
        price_option=None,
        begin=local_datetime(2026, 10, 25, 0),
        end=local_datetime(2026, 10, 25, 11, end_minute),
    )

    assert result.lines[0].quantity == expected_quantity
    assert result.total == Decimal(50) * expected_quantity


# ── Price change ──


def test_calculate_price_with_data__reservation_over_the_date_of_a_price_change() -> None:
    row = create_pricing_group_row()
    reservation_unit = row.reservation_unit
    pricing_group = row.pricing_group
    old = PriceComponentFactory.create(
        pricing_group=pricing_group,
        valid_from=JAN_1,
        valid_until=MAR_2,
        amount=Decimal(10),
        price_unit=PriceUnit.PER_HOUR,
    )
    new = PriceComponentFactory.create(
        pricing_group=pricing_group,
        valid_from=MAR_2,
        amount=Decimal(20),
        price_unit=PriceUnit.PER_HOUR,
        can_apply_for_discount=True,
    )

    result = calculate_price_for_one_unit(
        reservation_unit=reservation_unit,
        price_option=None,
        begin=local_datetime(2026, 3, 1, 22),
        end=local_datetime(2026, 3, 2, 1),
    )

    assert [line.component for line in result.lines] == [old, new]
    assert [line.quantity for line in result.lines] == [Decimal(2), Decimal(1)]
    assert [line.amount for line in result.lines] == [Decimal("20.00"), Decimal("20.00")]
    assert result.total == Decimal("40.00")
    assert result.can_apply_for_discount is True


def test_calculate_price_with_data__payment_type_of_reservation_unit_when_a_part_is_paid() -> None:
    row = create_pricing_group_row()
    reservation_unit = row.reservation_unit
    pricing_group = row.pricing_group
    PriceComponentFactory.create_free(
        pricing_group=pricing_group,
        valid_from=JAN_1,
        valid_until=MAR_2,
        price_unit=PriceUnit.PER_HOUR,
    )
    PriceComponentFactory.create(
        pricing_group=pricing_group,
        valid_from=MAR_2,
        amount=Decimal(20),
        price_unit=PriceUnit.PER_HOUR,
    )

    result = calculate_price_for_one_unit(
        reservation_unit=reservation_unit,
        price_option=None,
        begin=local_datetime(2026, 3, 1, 22),
        end=local_datetime(2026, 3, 2, 1),
    )

    assert result.total == Decimal("20.00")
    assert result.payment_type == PaymentType.ONLINE


def test_calculate_price_with_data__day_unit_is_charged_at_the_price_of_its_start() -> None:
    row = create_pricing_group_row()
    reservation_unit = row.reservation_unit
    pricing_group = row.pricing_group
    old = PriceComponentFactory.create(
        pricing_group=pricing_group,
        valid_from=JAN_1,
        valid_until=MAR_2,
        amount=Decimal(100),
        price_unit=PriceUnit.PER_DAY,
    )
    new = PriceComponentFactory.create(
        pricing_group=pricing_group,
        valid_from=MAR_2,
        amount=Decimal(200),
        price_unit=PriceUnit.PER_DAY,
    )

    one_day = calculate_price_for_one_unit(
        reservation_unit=reservation_unit,
        price_option=None,
        begin=local_datetime(2026, 3, 1, 12),
        end=local_datetime(2026, 3, 2, 12),
    )
    two_days = calculate_price_for_one_unit(
        reservation_unit=reservation_unit,
        price_option=None,
        begin=local_datetime(2026, 3, 1, 12),
        end=local_datetime(2026, 3, 2, 13),
    )

    assert [line.component for line in one_day.lines] == [old]
    assert one_day.total == Decimal("100.00")
    assert [line.component for line in two_days.lines] == [old, new]
    assert two_days.total == Decimal("300.00")


# ── Surcharges ──


def test_calculate_price_with_data__surcharge_is_added_to_the_base_price() -> None:
    row = create_pricing_group_row()
    reservation_unit = row.reservation_unit
    pricing_group = row.pricing_group
    base = PriceComponentFactory.create(
        pricing_group=pricing_group,
        valid_from=JAN_1,
        amount=Decimal(10),
        price_unit=PriceUnit.PER_HOUR,
    )
    surcharge = PriceComponentFactory.create(
        pricing_group=pricing_group,
        kind=PriceComponentKind.SURCHARGE,
        valid_from=JAN_1,
        amount=Decimal(5),
        price_unit=PriceUnit.PER_HOUR,
    )

    result = calculate_price_for_one_unit(
        reservation_unit=reservation_unit,
        price_option=None,
        begin=local_datetime(2026, 2, 1, 10),
        end=local_datetime(2026, 2, 1, 12),
    )

    assert [line.component for line in result.lines] == [base, surcharge]
    assert [line.quantity for line in result.lines] == [Decimal(2), Decimal(2)]
    assert [line.amount for line in result.lines] == [Decimal("20.00"), Decimal("10.00")]
    assert result.total == Decimal("30.00")


def test_calculate_price_with_data__every_matching_surcharge_is_added() -> None:
    row = create_pricing_group_row()
    reservation_unit = row.reservation_unit
    pricing_group = row.pricing_group
    base = PriceComponentFactory.create(pricing_group=pricing_group, valid_from=JAN_1, amount=Decimal(10))
    first_surcharge = PriceComponentFactory.create(
        pricing_group=pricing_group,
        kind=PriceComponentKind.SURCHARGE,
        valid_from=JAN_1,
        amount=Decimal(5),
        price_unit=PriceUnit.PER_HOUR,
    )
    second_surcharge = PriceComponentFactory.create(
        pricing_group=pricing_group,
        kind=PriceComponentKind.SURCHARGE,
        valid_from=JAN_1,
        amount=Decimal(25),
        price_unit=PriceUnit.FIXED,
    )

    result = calculate_price_for_one_unit(
        reservation_unit=reservation_unit,
        price_option=None,
        begin=local_datetime(2026, 2, 1, 10),
        end=local_datetime(2026, 2, 1, 12),
    )

    assert [line.component for line in result.lines] == [base, first_surcharge, second_surcharge]
    assert [line.amount for line in result.lines] == [Decimal("20.00"), Decimal("10.00"), Decimal("25.00")]
    assert result.total == Decimal("55.00")


def test_calculate_price_with_data__surcharge_counts_only_on_the_dates_when_it_is_valid() -> None:
    row = create_pricing_group_row()
    reservation_unit = row.reservation_unit
    pricing_group = row.pricing_group
    base = PriceComponentFactory.create(
        pricing_group=pricing_group,
        valid_from=JAN_1,
        amount=Decimal(10),
        price_unit=PriceUnit.PER_HOUR,
    )
    surcharge = PriceComponentFactory.create(
        pricing_group=pricing_group,
        kind=PriceComponentKind.SURCHARGE,
        valid_from=MAR_2,
        amount=Decimal(5),
        price_unit=PriceUnit.PER_HOUR,
    )

    result = calculate_price_for_one_unit(
        reservation_unit=reservation_unit,
        price_option=None,
        begin=local_datetime(2026, 3, 1, 22),
        end=local_datetime(2026, 3, 2, 1),
    )

    assert [line.component for line in result.lines] == [base, surcharge]
    assert [line.quantity for line in result.lines] == [Decimal(3), Decimal(1)]
    assert [line.amount for line in result.lines] == [Decimal("30.00"), Decimal("5.00")]
    assert result.total == Decimal("35.00")


def test_calculate_price_with_data__surcharge_of_another_option_is_not_added() -> None:
    unit_group = UnitGroupFactory.create()
    row = create_pricing_group_row(unit_group=unit_group)
    reservation_unit = row.reservation_unit
    pricing_group = row.pricing_group
    adults = PriceOptionFactory.create(unit_group=unit_group)
    juniors = PriceOptionFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=pricing_group, price_option=None, amount=Decimal(10))
    PriceComponentFactory.create(
        pricing_group=pricing_group,
        kind=PriceComponentKind.SURCHARGE,
        price_option=adults,
        amount=Decimal(5),
    )

    result = calculate_price_for_one_unit(
        reservation_unit=reservation_unit,
        price_option=juniors,
        begin=local_datetime(2026, 2, 1, 10),
        end=local_datetime(2026, 2, 1, 11),
    )

    assert result.total == Decimal("10.00")


def test_calculate_price_with_data__surcharge_is_not_a_base_price() -> None:
    row = create_pricing_group_row()
    reservation_unit = row.reservation_unit
    pricing_group = row.pricing_group
    PriceComponentFactory.create(pricing_group=pricing_group, kind=PriceComponentKind.SURCHARGE, valid_from=JAN_1)

    with pytest.raises(PriceCalculationError, match=exact("Reservation unit has no price on 2026-02-01.")):
        calculate_price_for_one_unit(
            reservation_unit=reservation_unit,
            price_option=None,
            begin=local_datetime(2026, 2, 1, 10),
            end=local_datetime(2026, 2, 1, 11),
        )


def test_calculate_price_with_data__discount_only_on_the_surcharge() -> None:
    row = create_pricing_group_row()
    reservation_unit = row.reservation_unit
    pricing_group = row.pricing_group
    PriceComponentFactory.create(pricing_group=pricing_group, valid_from=JAN_1, can_apply_for_discount=False)
    PriceComponentFactory.create(
        pricing_group=pricing_group,
        kind=PriceComponentKind.SURCHARGE,
        valid_from=JAN_1,
        can_apply_for_discount=True,
    )

    result = calculate_price_for_one_unit(
        reservation_unit=reservation_unit,
        price_option=None,
        begin=local_datetime(2026, 2, 1, 10),
        end=local_datetime(2026, 2, 1, 11),
    )

    assert result.can_apply_for_discount is True


# ── Total duration condition ──


@pytest.mark.parametrize(
    ("end", "expected_kinds", "expected_total"),
    [
        (local_datetime(2026, 2, 1, 17), [PriceComponentKind.BASE, PriceComponentKind.SURCHARGE], Decimal("150.00")),
        (local_datetime(2026, 2, 1, 16), [PriceComponentKind.BASE, PriceComponentKind.SURCHARGE], Decimal("150.00")),
        (
            local_datetime(2026, 2, 1, 15, 50),
            [PriceComponentKind.BASE, PriceComponentKind.SURCHARGE],
            Decimal("150.00"),
        ),
        (local_datetime(2026, 2, 1, 15), [PriceComponentKind.BASE], Decimal("100.00")),
    ],
)
def test_calculate_price_with_data__surcharge_is_added_from_min_total_duration(
    end: datetime.datetime,
    expected_kinds: list[PriceComponentKind],
    expected_total: Decimal,
) -> None:
    row = create_pricing_group_row()
    reservation_unit = row.reservation_unit
    pricing_group = row.pricing_group
    PriceComponentFactory.create(
        pricing_group=pricing_group,
        valid_from=JAN_1,
        amount=Decimal(100),
        price_unit=PriceUnit.FIXED,
    )
    PriceComponentFactory.create(
        pricing_group=pricing_group,
        kind=PriceComponentKind.SURCHARGE,
        valid_from=JAN_1,
        amount=Decimal(50),
        price_unit=PriceUnit.FIXED,
        min_total_duration=datetime.timedelta(hours=6),
    )

    result = calculate_price_for_one_unit(
        reservation_unit=reservation_unit,
        price_option=None,
        begin=local_datetime(2026, 2, 1, 10),
        end=end,
    )

    assert [line.component.kind for line in result.lines] == expected_kinds
    assert result.total == expected_total


@pytest.mark.parametrize(
    ("end", "expected_kinds", "expected_total"),
    [
        (local_datetime(2026, 2, 1, 16), [PriceComponentKind.BASE], Decimal("100.00")),
        (
            local_datetime(2026, 2, 1, 15, 45),
            [PriceComponentKind.BASE, PriceComponentKind.SURCHARGE],
            Decimal("150.00"),
        ),
        (local_datetime(2026, 2, 1, 15), [PriceComponentKind.BASE, PriceComponentKind.SURCHARGE], Decimal("150.00")),
    ],
)
def test_calculate_price_with_data__surcharge_is_added_below_max_total_duration(
    end: datetime.datetime,
    expected_kinds: list[PriceComponentKind],
    expected_total: Decimal,
) -> None:
    row = create_pricing_group_row()
    reservation_unit = row.reservation_unit
    pricing_group = row.pricing_group
    PriceComponentFactory.create(
        pricing_group=pricing_group,
        valid_from=JAN_1,
        amount=Decimal(100),
        price_unit=PriceUnit.FIXED,
    )
    PriceComponentFactory.create(
        pricing_group=pricing_group,
        kind=PriceComponentKind.SURCHARGE,
        valid_from=JAN_1,
        amount=Decimal(50),
        price_unit=PriceUnit.FIXED,
        max_total_duration=datetime.timedelta(hours=6),
    )

    result = calculate_price_for_one_unit(
        reservation_unit=reservation_unit,
        price_option=None,
        begin=local_datetime(2026, 2, 1, 10),
        end=end,
    )

    assert [line.component.kind for line in result.lines] == expected_kinds
    assert result.total == expected_total


@pytest.mark.parametrize(
    ("end", "expected_kinds", "expected_total"),
    [
        (local_datetime(2026, 3, 29, 6), [PriceComponentKind.BASE], Decimal("100.00")),
        (local_datetime(2026, 3, 29, 7), [PriceComponentKind.BASE, PriceComponentKind.SURCHARGE], Decimal("150.00")),
        (local_datetime(2026, 10, 25, 5), [PriceComponentKind.BASE, PriceComponentKind.SURCHARGE], Decimal("150.00")),
    ],
)
def test_calculate_price_with_data__total_duration_over_daylight_saving_change_is_real_time(
    end: datetime.datetime,
    expected_kinds: list[PriceComponentKind],
    expected_total: Decimal,
) -> None:
    row = create_pricing_group_row()
    reservation_unit = row.reservation_unit
    pricing_group = row.pricing_group
    PriceComponentFactory.create(
        pricing_group=pricing_group,
        valid_from=JAN_1,
        amount=Decimal(100),
        price_unit=PriceUnit.FIXED,
    )
    PriceComponentFactory.create(
        pricing_group=pricing_group,
        kind=PriceComponentKind.SURCHARGE,
        valid_from=JAN_1,
        amount=Decimal(50),
        price_unit=PriceUnit.FIXED,
        min_total_duration=datetime.timedelta(hours=6),
    )

    result = calculate_price_for_one_unit(
        reservation_unit=reservation_unit,
        price_option=None,
        begin=local_datetime(end.year, end.month, end.day, 0),
        end=end,
    )

    assert [line.component.kind for line in result.lines] == expected_kinds
    assert result.total == expected_total


def test_calculate_price_with_data__per_hour_surcharge_with_min_total_duration_counts_every_hour() -> None:
    row = create_pricing_group_row()
    reservation_unit = row.reservation_unit
    pricing_group = row.pricing_group
    PriceComponentFactory.create(
        pricing_group=pricing_group,
        valid_from=JAN_1,
        amount=Decimal(100),
        price_unit=PriceUnit.FIXED,
    )
    PriceComponentFactory.create(
        pricing_group=pricing_group,
        kind=PriceComponentKind.SURCHARGE,
        valid_from=JAN_1,
        amount=Decimal(5),
        price_unit=PriceUnit.PER_HOUR,
        min_total_duration=datetime.timedelta(hours=6),
    )

    result = calculate_price_for_one_unit(
        reservation_unit=reservation_unit,
        price_option=None,
        begin=local_datetime(2026, 2, 1, 10),
        end=local_datetime(2026, 2, 1, 17),
    )

    assert [line.component.kind for line in result.lines] == [PriceComponentKind.BASE, PriceComponentKind.SURCHARGE]
    assert [line.quantity for line in result.lines] == [Decimal(1), Decimal(7)]
    assert result.total == Decimal("135.00")


# ── Loaded pricing data ──


def test_calculate_price_with_data__pricing_group_changes_inside_the_loaded_period(
    django_assert_num_queries: DjangoAssertNumQueries,
) -> None:
    row = create_pricing_group_row()
    reservation_unit = row.reservation_unit
    PriceComponentFactory.create(pricing_group=row.pricing_group, valid_from=JAN_1, amount=Decimal(10))

    second_group = PricingGroupFactory.create()
    PriceComponentFactory.create(pricing_group=second_group, valid_from=MAR_1, amount=Decimal(30))
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=second_group,
        begins=MAR_1,
    )

    pricing_data = load_pricing_data(reservation_unit_pks=[reservation_unit.pk])

    with django_assert_num_queries(0):
        before = calculate_price_with_data(
            pricing_data=pricing_data,
            reservation_unit=reservation_unit,
            price_option=None,
            begin=Instant(local_datetime(2026, 2, 28, 10)),
            end=Instant(local_datetime(2026, 2, 28, 11)),
        )
        after = calculate_price_with_data(
            pricing_data=pricing_data,
            reservation_unit=reservation_unit,
            price_option=None,
            begin=Instant(local_datetime(2026, 3, 1, 10)),
            end=Instant(local_datetime(2026, 3, 1, 11)),
        )

    assert before.total == Decimal("10.00")
    assert after.total == Decimal("30.00")


def test_calculate_price_with_data__reservation_unit_not_in_the_loaded_data() -> None:
    row = create_pricing_group_row()
    PriceComponentFactory.create(pricing_group=row.pricing_group, valid_from=JAN_1)
    other_unit = ReservationUnitFactory.create()

    pricing_data = load_pricing_data(reservation_unit_pks=[row.reservation_unit.pk])

    with pytest.raises(PriceCalculationError, match=exact("Reservation unit has no pricing group on 2026-03-01.")):
        calculate_price_with_data(
            pricing_data=pricing_data,
            reservation_unit=other_unit,
            price_option=None,
            begin=Instant(local_datetime(2026, 3, 1, 10)),
            end=Instant(local_datetime(2026, 3, 1, 11)),
        )


@pytest.mark.parametrize("number_of_units", [1, 5])
def test_load_pricing_data__query_count_does_not_grow_with_reservation_units(
    number_of_units: int,
    django_assert_num_queries: DjangoAssertNumQueries,
) -> None:
    reservation_unit_pks: list[int] = []
    for _ in range(number_of_units):
        row = create_pricing_group_row()
        PriceComponentFactory.create(pricing_group=row.pricing_group, valid_from=JAN_1)
        reservation_unit_pks.append(row.reservation_unit.pk)

    with django_assert_num_queries(3):
        pricing_data = load_pricing_data(reservation_unit_pks=reservation_unit_pks)

    assert set(pricing_data.pricing_group_rows) == set(reservation_unit_pks)


# ── Price options ──


def test_calculate_price_with_data__selected_option() -> None:
    unit_group = UnitGroupFactory.create()
    row = create_pricing_group_row(unit_group=unit_group)
    reservation_unit = row.reservation_unit
    pricing_group = row.pricing_group
    adults = PriceOptionFactory.create(unit_group=unit_group)
    juniors = PriceOptionFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=pricing_group, price_option=adults, amount=Decimal(20))
    PriceComponentFactory.create(pricing_group=pricing_group, price_option=juniors, amount=Decimal(10))

    result = calculate_price_for_one_unit(
        reservation_unit=reservation_unit,
        price_option=juniors,
        begin=local_datetime(2026, 2, 1, 10),
        end=local_datetime(2026, 2, 1, 11),
    )

    assert result.total == Decimal("10.00")


def test_calculate_price_with_data__option_is_required_when_the_group_has_options() -> None:
    unit_group = UnitGroupFactory.create()
    row = create_pricing_group_row(unit_group=unit_group)
    reservation_unit = row.reservation_unit
    pricing_group = row.pricing_group
    adults = PriceOptionFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=pricing_group, price_option=adults, valid_from=JAN_1)

    with pytest.raises(PriceCalculationError, match=exact("Reservation unit has no price on 2026-02-01.")):
        calculate_price_for_one_unit(
            reservation_unit=reservation_unit,
            price_option=None,
            begin=local_datetime(2026, 2, 1, 10),
            end=local_datetime(2026, 2, 1, 11),
        )


@pytest.mark.parametrize("group_has_unit_group", [True, False])
def test_calculate_price_with_data__option_of_another_unit_group(group_has_unit_group: bool) -> None:
    unit_group = UnitGroupFactory.create() if group_has_unit_group else None
    row = create_pricing_group_row(unit_group=unit_group)
    reservation_unit = row.reservation_unit
    pricing_group = row.pricing_group
    PriceComponentFactory.create(pricing_group=pricing_group, valid_from=JAN_1)
    other_option = PriceOptionFactory.create()

    msg = "Price option does not belong to the unit group of the pricing group."
    with pytest.raises(PriceCalculationError, match=exact(msg)):
        calculate_price_for_one_unit(
            reservation_unit=reservation_unit,
            price_option=other_option,
            begin=local_datetime(2026, 2, 1, 10),
            end=local_datetime(2026, 2, 1, 11),
        )


# ── Errors ──


def test_calculate_price_with_data__no_pricing_group() -> None:
    reservation_unit = ReservationUnitFactory.create()

    with pytest.raises(PriceCalculationError, match=exact("Reservation unit has no pricing group on 2026-02-01.")):
        calculate_price_for_one_unit(
            reservation_unit=reservation_unit,
            price_option=None,
            begin=local_datetime(2026, 2, 1, 10),
            end=local_datetime(2026, 2, 1, 11),
        )


def test_calculate_price_with_data__end_before_begin() -> None:
    reservation_unit = create_pricing_group_row().reservation_unit

    with pytest.raises(PriceCalculationError, match=exact("Reservation must end after it begins.")):
        calculate_price_for_one_unit(
            reservation_unit=reservation_unit,
            price_option=None,
            begin=local_datetime(2026, 2, 1, 11),
            end=local_datetime(2026, 2, 1, 10),
        )
