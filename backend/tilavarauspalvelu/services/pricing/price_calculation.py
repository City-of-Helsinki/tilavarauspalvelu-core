import dataclasses
import datetime
import math
from decimal import Decimal
from typing import TYPE_CHECKING

from tilavarauspalvelu.enums import PriceComponentKind, PriceUnit
from tilavarauspalvelu.exceptions import PriceCalculationError
from tilavarauspalvelu.models import PriceComponent, ReservationUnitPricingGroup, TaxLevelRate
from utils.date_utils import DEFAULT_TIMEZONE, local_date_of, local_start_of_day
from utils.decimal_utils import round_decimal

if TYPE_CHECKING:
    from collections.abc import Collection

    from tilavarauspalvelu.enums import PaymentType
    from tilavarauspalvelu.models import PriceOption, PricingGroup, ReservationUnit, TaxLevel

__all__ = [
    "PriceCalculation",
    "PriceCalculationLine",
    "PricingData",
    "TaxRates",
    "calculate_price_with_data",
    "calculate_pricing_group_price",
    "load_pricing_data",
    "load_tax_rates",
]


@dataclasses.dataclass(frozen=True, slots=True)
class PriceCalculationLine:
    component: PriceComponent
    quantity: Decimal
    unit_amount: Decimal
    amount: Decimal


@dataclasses.dataclass(frozen=True, slots=True)
class PriceCalculation:
    lines: list[PriceCalculationLine]
    total: Decimal
    payment_type: PaymentType | None
    can_apply_for_discount: bool


@dataclasses.dataclass(frozen=True, slots=True)
class TaxRates:
    """The rates of a set of tax levels, so that their tax percentages can be found without queries."""

    rates: dict[int, list[TaxLevelRate]]
    """The rates of each tax level, from the latest to the earliest."""

    def tax_percentage(self, *, tax_level: TaxLevel, on_date: datetime.date) -> Decimal:
        """
        Return the percentage of the rate of the tax level that is in effect on the given date.

        :raises PriceCalculationError: If the tax level has no rate on the date.
        """
        for rate in self.rates.get(tax_level.pk, []):
            if rate.begins <= on_date:
                return rate.percentage

        msg = f"Tax level '{tax_level}' has no rate on {on_date.isoformat()}."
        raise PriceCalculationError(msg)


@dataclasses.dataclass(frozen=True, slots=True)
class PricingData:
    """The pricing of a set of reservation units, so that their prices can be calculated without queries."""

    pricing_group_rows: dict[int, list[ReservationUnitPricingGroup]]
    """The pricing group rows of each reservation unit, from the latest to the earliest."""

    components: dict[int, list[PriceComponent]]
    """The price components of each pricing group, ordered by their start date and primary key."""

    tax_rates: TaxRates
    """The rates of the tax levels of the components."""

    def pricing_group_row(self, *, reservation_unit_pk: int, on_date: datetime.date) -> ReservationUnitPricingGroup:
        """
        Return the pricing group row that the reservation unit uses on the given date.

        :raises PriceCalculationError: If the reservation unit has no pricing group on the date.
        """
        for row in self.pricing_group_rows.get(reservation_unit_pk, []):
            if row.begins <= on_date:
                return row

        msg = f"Reservation unit has no pricing group on {on_date.isoformat()}."
        raise PriceCalculationError(msg)


def load_pricing_data(*, reservation_unit_pks: Collection[int]) -> PricingData:
    """Load the pricing of the given reservation units with a fixed number of queries."""
    rows = list(
        ReservationUnitPricingGroup.objects
        .filter(reservation_unit__in=reservation_unit_pks)
        .select_related("pricing_group")
        .order_by("-begins")
    )
    pricing_group_rows: dict[int, list[ReservationUnitPricingGroup]] = {}
    for row in rows:
        pricing_group_rows.setdefault(row.reservation_unit_id, []).append(row)

    pricing_group_pks = {row.pricing_group_id for row in rows}
    component_list = list(
        PriceComponent.objects
        .filter(pricing_group__in=pricing_group_pks)
        .select_related("tax_level", "sales_item")
        .order_by("valid_from", "pk")
    )
    components: dict[int, list[PriceComponent]] = {}
    for component in component_list:
        components.setdefault(component.pricing_group_id, []).append(component)

    tax_level_pks = {component.tax_level_id for component in component_list}
    tax_rates = load_tax_rates(tax_level_pks=tax_level_pks)

    return PricingData(pricing_group_rows=pricing_group_rows, components=components, tax_rates=tax_rates)


def load_tax_rates(*, tax_level_pks: Collection[int]) -> TaxRates:
    """Load the rates of the given tax levels, from the latest to the earliest, in one query."""
    rate_list = list(TaxLevelRate.objects.filter(tax_level__in=tax_level_pks).order_by("-begins"))
    rates: dict[int, list[TaxLevelRate]] = {}
    for rate in rate_list:
        rates.setdefault(rate.tax_level_id, []).append(rate)
    return TaxRates(rates=rates)


def calculate_price_with_data(
    *,
    pricing_data: PricingData,
    reservation_unit: ReservationUnit,
    price_option: PriceOption | None,
    begin: datetime.datetime,
    end: datetime.datetime,
) -> PriceCalculation:
    """
    Calculate the price of a reservation from the pricing group that the reservation unit uses on its start date.
    The pricing comes from `pricing_data`, so this makes no queries.
    See `calculate_pricing_group_price` for how the price is calculated.

    :raises PriceCalculationError: If the reservation ends before it begins, the reservation unit has no
                                   pricing group, the price option belongs to another unit group,
                                   or there is no price on a date.
    """
    _validate_reservation_ends_after_it_begins(begin=begin, end=end)

    begin_date = local_date_of(begin)
    reservation_unit_pricing_group = pricing_data.pricing_group_row(
        reservation_unit_pk=reservation_unit.pk,
        on_date=begin_date,
    )
    pricing_group = reservation_unit_pricing_group.pricing_group
    components = pricing_data.components.get(pricing_group.pk, [])

    return calculate_pricing_group_price(
        pricing_group=pricing_group,
        components=components,
        price_option=price_option,
        payment_type=reservation_unit.payment_type,
        begin=begin,
        end=end,
    )


def calculate_pricing_group_price(
    *,
    pricing_group: PricingGroup,
    components: list[PriceComponent],
    price_option: PriceOption | None,
    payment_type: PaymentType | None,
    begin: datetime.datetime,
    end: datetime.datetime,
) -> PriceCalculation:
    """
    Calculate the price of a reservation from the given components of a pricing group. This makes no queries.

    The reservation is walked through from its begin. Each step is priced by the base component that is active
    on the date of the step's start:
    - A minute-based unit counts the minutes until the next local midnight or the end of the reservation.
    - A unit of half a day or longer counts one started unit, even if the unit goes over a price change.
    - A fixed price counts once and covers the rest of the reservation.

    Every surcharge component is walked through in the same way, with its own price unit.
    It counts only on the dates on which it is active, and it gets its own line.
    A surcharge with a total duration condition is added only when the duration of the reservation is in its range.

    The duration of the reservation is rounded up to the next 15 minutes.
    The quantities and the total duration condition both use this rounded duration,
    so a reservation of 5 hours and 50 minutes matches a condition of at least 6 hours.
    Durations are real time, so a night with a daylight saving change is one hour shorter or longer.
    Day and week units follow the local calendar, so a day with a daylight saving change is one day.

    :param components: The components of the pricing group, ordered by their start date.
    :param payment_type: The payment type of the price, if the price is not free.
    :raises PriceCalculationError: If the reservation ends before it begins, the price option belongs to
                                   another unit group, or there is no price on a date.
    """
    _validate_reservation_ends_after_it_begins(begin=begin, end=end)

    # Python counts the difference of two datetimes with the same timezone in wall time, so count in UTC.
    begin = begin.astimezone(datetime.UTC)
    end = end.astimezone(datetime.UTC)

    if price_option is not None and price_option.unit_group_id != pricing_group.unit_group_id:
        msg = "Price option does not belong to the unit group of the pricing group."
        raise PriceCalculationError(msg)

    price_option_pk = price_option.pk if price_option is not None else None
    components = [
        component
        for component in components
        if component.price_option_id is None or component.price_option_id == price_option_pk
    ]

    duration_minutes = math.ceil((end - begin).total_seconds() / 60 / 15) * 15
    end = begin + datetime.timedelta(minutes=duration_minutes)

    base_components = [component for component in components if component.kind == PriceComponentKind.BASE]
    base_quantities = _count_quantities(components=base_components, begin=begin, end=end)
    if base_quantities.first_date_without_component is not None:
        msg = f"Reservation unit has no price on {base_quantities.first_date_without_component.isoformat()}."
        raise PriceCalculationError(msg)

    lines = _build_calculation_lines(base_quantities)

    total_duration = datetime.timedelta(minutes=duration_minutes)
    surcharge_components = [
        component
        for component in components
        if component.kind == PriceComponentKind.SURCHARGE
        and _conditions_match(component=component, total_duration=total_duration)
    ]
    for surcharge_component in surcharge_components:
        surcharge_quantities = _count_quantities(components=[surcharge_component], begin=begin, end=end)
        lines += _build_calculation_lines(surcharge_quantities)

    total = sum((line.amount for line in lines), start=Decimal(0))
    can_apply_for_discount = any(line.component.can_apply_for_discount for line in lines)

    return PriceCalculation(
        lines=lines,
        total=total,
        payment_type=payment_type if total > 0 else None,
        can_apply_for_discount=can_apply_for_discount,
    )


# Internals


def _validate_reservation_ends_after_it_begins(*, begin: datetime.datetime, end: datetime.datetime) -> None:
    # Python compares two datetimes with the same timezone in wall time, so compare in UTC.
    begin_utc = begin.astimezone(datetime.UTC)
    end_utc = end.astimezone(datetime.UTC)
    if begin_utc >= end_utc:
        msg = "Reservation must end after it begins."
        raise PriceCalculationError(msg)


@dataclasses.dataclass(frozen=True, slots=True)
class _Quantities:
    # Keyed by the identity of the component, because an unsaved component has no primary key.
    quantities: dict[int, Decimal]
    components_by_key: dict[int, PriceComponent]
    first_date_without_component: datetime.date | None


def _count_quantities(
    *,
    components: list[PriceComponent],
    begin: datetime.datetime,
    end: datetime.datetime,
) -> _Quantities:
    """
    Walk through the reservation and count the quantity of each component.
    The components must not overlap. A date with no active component is skipped.
    """
    quantities: dict[int, Decimal] = {}
    components_by_key: dict[int, PriceComponent] = {}
    first_date_without_component: datetime.date | None = None

    moment = begin

    while moment < end:
        moment_date = moment.astimezone(DEFAULT_TIMEZONE).date()
        next_midnight = local_start_of_day(moment_date + datetime.timedelta(days=1)).astimezone(datetime.UTC)

        component = _component_for_date(components=components, date=moment_date)
        if component is None:
            if first_date_without_component is None:
                first_date_without_component = moment_date
            moment = next_midnight
            continue

        key = id(component)
        components_by_key[key] = component
        quantity = quantities.get(key, Decimal(0))
        price_unit = PriceUnit(component.price_unit)

        if price_unit == PriceUnit.FIXED:
            quantities[key] = quantity + 1
            break

        if price_unit in {PriceUnit.PER_HALF_DAY, PriceUnit.PER_DAY, PriceUnit.PER_WEEK}:
            quantities[key] = quantity + 1
            moment = _start_of_next_unit(moment=moment, price_unit=price_unit)
            continue

        step_end = min(next_midnight, end)
        step_minutes = Decimal(int((step_end - moment).total_seconds()) // 60)
        quantities[key] = quantity + step_minutes / price_unit.in_minutes
        moment = step_end

    return _Quantities(
        quantities=quantities,
        components_by_key=components_by_key,
        first_date_without_component=first_date_without_component,
    )


def _build_calculation_lines(quantities: _Quantities) -> list[PriceCalculationLine]:
    lines: list[PriceCalculationLine] = []
    for key, quantity in quantities.quantities.items():
        component = quantities.components_by_key[key]
        amount = round_decimal(component.amount * quantity, 2)
        line = PriceCalculationLine(
            component=component,
            quantity=quantity,
            unit_amount=component.amount,
            amount=amount,
        )
        lines.append(line)

    return lines


def _conditions_match(*, component: PriceComponent, total_duration: datetime.timedelta) -> bool:
    """A condition that is not set always matches."""
    if component.min_total_duration is not None and total_duration < component.min_total_duration:
        return False

    return component.max_total_duration is None or total_duration < component.max_total_duration


def _component_for_date(*, components: list[PriceComponent], date: datetime.date) -> PriceComponent | None:
    for component in components:
        if component.valid_from <= date and (component.valid_until is None or component.valid_until > date):
            return component

    return None


def _start_of_next_unit(*, moment: datetime.datetime, price_unit: PriceUnit) -> datetime.datetime:
    unit_length = datetime.timedelta(minutes=price_unit.in_minutes)
    if price_unit == PriceUnit.PER_HALF_DAY:
        return moment + unit_length

    # Python adds to a datetime with a zoneinfo timezone in wall time, so a day stays a calendar day.
    local_moment = moment.astimezone(DEFAULT_TIMEZONE)
    next_local_moment = local_moment + unit_length
    return next_local_moment.astimezone(datetime.UTC)
