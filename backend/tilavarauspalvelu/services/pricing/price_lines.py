import dataclasses
from decimal import Decimal
from typing import TYPE_CHECKING

from django.db import transaction
from whenever import Instant

from tilavarauspalvelu.models import ReservationPriceLine
from utils.date_utils import local_date
from utils.decimal_utils import round_decimal

from .price_calculation import (
    calculate_price_with_data,
    calculate_pricing_group_price,
    load_pricing_data,
    load_tax_rates,
)

if TYPE_CHECKING:
    import datetime

    from tilavarauspalvelu.models import PriceComponent, PriceOption, PricingGroup, Reservation, ReservationUnit

    from .price_calculation import PriceCalculation, PricingData, TaxRates

__all__ = [
    "PriceLines",
    "build_price_lines",
    "build_price_lines_with_data",
    "build_pricing_group_price_lines",
    "save_reservation_price_lines",
    "set_price_line_taxes",
    "set_reservation_price_lines",
]


@dataclasses.dataclass(frozen=True, slots=True)
class PriceLines:
    lines: list[ReservationPriceLine]
    calculation: PriceCalculation


def build_price_lines(
    *,
    reservation_unit: ReservationUnit,
    price_option: PriceOption | None,
    begin: datetime.datetime,
    end: datetime.datetime,
) -> PriceLines:
    """
    Make the unsaved price lines that a reservation with the given input gets.

    :raises PriceCalculationError: If the price cannot be calculated.
    """
    pricing_data = load_pricing_data(reservation_unit_pks=[reservation_unit.pk])
    return build_price_lines_with_data(
        pricing_data=pricing_data,
        reservation_unit=reservation_unit,
        price_option=price_option,
        begin=begin,
        end=end,
    )


def build_price_lines_with_data(
    *,
    pricing_data: PricingData,
    reservation_unit: ReservationUnit,
    price_option: PriceOption | None,
    begin: datetime.datetime,
    end: datetime.datetime,
) -> PriceLines:
    """
    Make the unsaved price lines that a reservation with the given input gets.
    The pricing comes from `pricing_data`, so this makes no queries.

    :raises PriceCalculationError: If the price cannot be calculated.
    """
    calculation = calculate_price_with_data(
        pricing_data=pricing_data,
        reservation_unit=reservation_unit,
        price_option=price_option,
        begin=Instant(begin),
        end=Instant(end),
    )
    lines = _build_lines(calculation=calculation, price_option=price_option, tax_rates=pricing_data.tax_rates)
    return PriceLines(lines=lines, calculation=calculation)


def build_pricing_group_price_lines(
    *,
    pricing_group: PricingGroup,
    components: list[PriceComponent],
    price_option: PriceOption | None,
    begin: datetime.datetime,
    end: datetime.datetime,
) -> PriceLines:
    """
    Make the unsaved price lines that a reservation with the given input gets from the given components
    of a pricing group. No reservation unit is involved, so the calculation has no payment type.

    :param components: The components of the pricing group, saved or not, ordered by their start date.
    :raises PriceCalculationError: If the price cannot be calculated.
    """
    tax_level_pks = {component.tax_level_id for component in components}
    tax_rates = load_tax_rates(tax_level_pks=tax_level_pks)
    calculation = calculate_pricing_group_price(
        pricing_group=pricing_group,
        components=components,
        price_option=price_option,
        payment_type=None,
        begin=Instant(begin),
        end=Instant(end),
    )
    lines = _build_lines(calculation=calculation, price_option=price_option, tax_rates=tax_rates)
    return PriceLines(lines=lines, calculation=calculation)


def set_reservation_price_lines(*, reservation: Reservation, price_option: PriceOption | None) -> None:
    """
    Replace the price lines of the reservation.

    :raises PriceCalculationError: If the price cannot be calculated. Nothing is changed then.
    """
    price_lines = build_price_lines(
        reservation_unit=reservation.reservation_unit,
        price_option=price_option,
        begin=reservation.begins_at,
        end=reservation.ends_at,
    )
    save_reservation_price_lines(reservation=reservation, price_lines=price_lines)


def save_reservation_price_lines(*, reservation: Reservation, price_lines: PriceLines) -> None:
    """Replace the price lines of the reservation with the given unsaved lines."""
    for line in price_lines.lines:
        line.reservation = reservation

    with transaction.atomic():
        reservation.price_lines.all().delete()

        # Save each line, so that the audit log gets an entry. Bulk writes make none.
        for line in price_lines.lines:
            line.save()


def set_price_line_taxes(*, reservation: Reservation, on_date: datetime.date) -> None:
    """
    Set the tax percentage of each price line of the reservation from the rate of its tax level on the given date.
    The amounts do not change. A reservation without price lines does not change.

    :raises TaxLevelHasNoRateError: If a tax level has no rate on the given date.
    """
    price_lines: list[ReservationPriceLine] = list(reservation.price_lines.select_related("tax_level"))
    if not price_lines:
        return

    for line in price_lines:
        line.tax_percentage = line.tax_level.actions.get_percentage(on_date=on_date)

    # Save each line, so that the audit log gets an entry. Bulk writes make none.
    with transaction.atomic():
        for line in price_lines:
            line.save(update_fields=["tax_percentage"])


# Internals


def _build_lines(
    *,
    calculation: PriceCalculation,
    price_option: PriceOption | None,
    tax_rates: TaxRates,
) -> list[ReservationPriceLine]:
    """Make the unsaved price lines of the calculation, with the tax percentages of today."""
    today = local_date()

    lines: list[ReservationPriceLine] = []
    for calculation_line in calculation.lines:
        component = calculation_line.component
        tax_level = component.tax_level

        # The calculation keeps only components with no option or with the selected option.
        line_option = price_option if component.price_option_id is not None else None

        line = ReservationPriceLine(
            price_component=component,
            description_fi=line_option.name_fi if line_option is not None else "",
            description_en=line_option.name_en if line_option is not None else "",
            description_sv=line_option.name_sv if line_option is not None else "",
            material_price_description_fi=component.material_price_description_fi or "",
            material_price_description_en=component.material_price_description_en or "",
            material_price_description_sv=component.material_price_description_sv or "",
            quantity=round_decimal(calculation_line.quantity, 4),
            price_unit=component.price_unit,
            can_apply_for_discount=component.can_apply_for_discount,
            unit_amount=calculation_line.unit_amount,
            amount_before_adjustment=calculation_line.amount,
            adjustment_percentage=Decimal(0),
            amount=calculation_line.amount,
            override_amount=None,
            sales_item=component.sales_item,
            tax_level=tax_level,
            tax_percentage=tax_rates.tax_percentage(tax_level=tax_level, on_date=today),
            vat_code="",
            payment_product=None,
        )
        lines.append(line)

    return lines
