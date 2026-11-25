from __future__ import annotations

import datetime
from decimal import Decimal

import pytest

from tilavarauspalvelu.enums import PriceComponentKind
from tilavarauspalvelu.services.pricing.coverage import CoverageError, check_pricing_group_coverage
from tilavarauspalvelu.typing import error_codes

from tests.factories import PriceComponentFactory, PriceOptionFactory, PricingGroupFactory, UnitGroupFactory

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


JAN_1 = datetime.date(2026, 1, 1)
FEB_1 = datetime.date(2026, 2, 1)
MAR_1 = datetime.date(2026, 3, 1)
APR_1 = datetime.date(2026, 4, 1)


# ── No errors ──


def test_coverage__one_component_with_no_end() -> None:
    component = PriceComponentFactory.build(valid_from=JAN_1, valid_until=None)

    errors = check_pricing_group_coverage(components=[component], reservation_unit_begin_dates=[JAN_1])

    assert errors == []


def test_coverage__price_change_with_no_gap() -> None:
    first = PriceComponentFactory.build(valid_from=JAN_1, valid_until=FEB_1)
    second = PriceComponentFactory.build(valid_from=FEB_1, valid_until=None)

    errors = check_pricing_group_coverage(components=[first, second], reservation_unit_begin_dates=[JAN_1])

    assert errors == []


def test_coverage__no_components_and_no_reservation_units() -> None:
    errors = check_pricing_group_coverage(components=[], reservation_unit_begin_dates=[])

    assert errors == []


def test_coverage__options_with_their_own_components() -> None:
    unit_group = UnitGroupFactory.create()
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    adults = PriceOptionFactory.create(unit_group=unit_group)
    juniors = PriceOptionFactory.create(unit_group=unit_group)

    components = [
        PriceComponentFactory.build(pricing_group=pricing_group, price_option=adults, valid_from=JAN_1),
        PriceComponentFactory.build(pricing_group=pricing_group, price_option=juniors, valid_from=JAN_1),
    ]

    errors = check_pricing_group_coverage(components=components, reservation_unit_begin_dates=[])

    assert errors == []


def test_coverage__option_starts_later() -> None:
    unit_group = UnitGroupFactory.create()
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    adults = PriceOptionFactory.create(unit_group=unit_group)
    juniors = PriceOptionFactory.create(unit_group=unit_group)

    components = [
        PriceComponentFactory.build(pricing_group=pricing_group, price_option=adults, valid_from=JAN_1),
        PriceComponentFactory.build(pricing_group=pricing_group, price_option=juniors, valid_from=FEB_1),
    ]

    errors = check_pricing_group_coverage(components=components, reservation_unit_begin_dates=[])

    assert errors == []


def test_coverage__free_and_paid_components_on_the_same_date() -> None:
    unit_group = UnitGroupFactory.create()
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    adults = PriceOptionFactory.create(unit_group=unit_group)
    juniors = PriceOptionFactory.create(unit_group=unit_group)

    components = [
        PriceComponentFactory.build(
            pricing_group=pricing_group,
            price_option=adults,
            valid_from=JAN_1,
        ),
        PriceComponentFactory.build(
            pricing_group=pricing_group,
            price_option=juniors,
            valid_from=JAN_1,
            amount=Decimal(0),
        ),
    ]

    errors = check_pricing_group_coverage(components=components, reservation_unit_begin_dates=[])

    assert errors == []


def test_coverage__surcharges_can_overlap_each_other_and_the_base_price() -> None:
    base = PriceComponentFactory.build(valid_from=JAN_1, valid_until=None)
    first_surcharge = PriceComponentFactory.build(kind=PriceComponentKind.SURCHARGE, valid_from=JAN_1)
    second_surcharge = PriceComponentFactory.build(kind=PriceComponentKind.SURCHARGE, valid_from=FEB_1)

    errors = check_pricing_group_coverage(
        components=[base, first_surcharge, second_surcharge],
        reservation_unit_begin_dates=[JAN_1],
    )

    assert errors == []


# ── Gaps ──


def test_coverage__gap_between_dates() -> None:
    first = PriceComponentFactory.build(valid_from=JAN_1, valid_until=FEB_1)
    second = PriceComponentFactory.build(valid_from=MAR_1, valid_until=None)

    errors = check_pricing_group_coverage(components=[first, second], reservation_unit_begin_dates=[])

    assert errors == [
        CoverageError(
            code=error_codes.PRICING_GROUP_COVERAGE_GAP,
            message="Pricing group has no price from 2026-02-01 until 2026-03-01.",
            components=[],
            begin=FEB_1,
            end=MAR_1,
        ),
    ]


def test_coverage__last_component_has_an_end() -> None:
    component = PriceComponentFactory.build(valid_from=JAN_1, valid_until=FEB_1)

    errors = check_pricing_group_coverage(components=[component], reservation_unit_begin_dates=[])

    assert errors == [
        CoverageError(
            code=error_codes.PRICING_GROUP_COVERAGE_GAP,
            message="Pricing group has no price from 2026-02-01 onward.",
            components=[],
            begin=FEB_1,
            end=None,
        ),
    ]


# ── Overlaps ──


def test_coverage__overlap_without_options() -> None:
    first = PriceComponentFactory.build(valid_from=JAN_1, valid_until=MAR_1)
    second = PriceComponentFactory.build(valid_from=FEB_1, valid_until=None)

    errors = check_pricing_group_coverage(components=[first, second], reservation_unit_begin_dates=[])

    assert errors == [
        CoverageError(
            code=error_codes.PRICING_GROUP_COVERAGE_OVERLAP,
            message=(
                "Pricing group has more than one price from 2026-02-01 until 2026-03-01. "
                "Price components: new from 2026-01-01, new from 2026-02-01."
            ),
            components=[first, second],
            begin=FEB_1,
            end=MAR_1,
        ),
    ]


def test_coverage__overlap_names_saved_components() -> None:
    first = PriceComponentFactory.create(valid_from=JAN_1, valid_until=None)
    second = PriceComponentFactory.create(pricing_group=first.pricing_group, valid_from=FEB_1, valid_until=None)

    errors = check_pricing_group_coverage(components=[first, second], reservation_unit_begin_dates=[])

    assert [error.message for error in errors] == [
        f"Pricing group has more than one price from 2026-02-01 onward. Price components: {first.pk}, {second.pk}.",
    ]


def test_coverage__overlap_for_one_option() -> None:
    unit_group = UnitGroupFactory.create()
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    adults = PriceOptionFactory.create(unit_group=unit_group, name="Adults")

    first = PriceComponentFactory.build(pricing_group=pricing_group, price_option=adults, valid_from=JAN_1)
    second = PriceComponentFactory.build(pricing_group=pricing_group, price_option=adults, valid_from=FEB_1)

    errors = check_pricing_group_coverage(components=[first, second], reservation_unit_begin_dates=[])

    assert errors == [
        CoverageError(
            code=error_codes.PRICING_GROUP_COVERAGE_OVERLAP,
            message=(
                "Pricing group has more than one price for option 'Adults' from 2026-02-01 onward. "
                "Price components: new from 2026-01-01, new from 2026-02-01."
            ),
            components=[first, second],
            begin=FEB_1,
            end=None,
        ),
    ]


def test_coverage__component_for_all_options_overlaps_an_option() -> None:
    unit_group = UnitGroupFactory.create()
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    adults = PriceOptionFactory.create(unit_group=unit_group, name="Adults")

    for_adults = PriceComponentFactory.build(pricing_group=pricing_group, price_option=adults, valid_from=JAN_1)
    for_all = PriceComponentFactory.build(pricing_group=pricing_group, price_option=None, valid_from=JAN_1)

    errors = check_pricing_group_coverage(components=[for_adults, for_all], reservation_unit_begin_dates=[])

    assert errors == [
        CoverageError(
            code=error_codes.PRICING_GROUP_COVERAGE_OVERLAP,
            message=(
                "Pricing group has more than one price for option 'Adults' from 2026-01-01 onward. "
                "Price components: new from 2026-01-01, new from 2026-01-01."
            ),
            components=[for_adults, for_all],
            begin=JAN_1,
            end=None,
        ),
    ]


# ── Reservation units ──


def test_coverage__reservation_unit_begins_before_components() -> None:
    component = PriceComponentFactory.build(valid_from=FEB_1, valid_until=None)

    errors = check_pricing_group_coverage(components=[component], reservation_unit_begin_dates=[APR_1, JAN_1])

    assert errors == [
        CoverageError(
            code=error_codes.PRICING_GROUP_BEGINS_BEFORE_COMPONENTS,
            message="A reservation unit uses the pricing group from 2026-01-01, but its prices begin on 2026-02-01.",
            components=[],
            begin=JAN_1,
            end=FEB_1,
        ),
    ]


def test_coverage__reservation_unit_uses_a_group_with_no_components() -> None:
    errors = check_pricing_group_coverage(components=[], reservation_unit_begin_dates=[JAN_1])

    assert errors == [
        CoverageError(
            code=error_codes.PRICING_GROUP_BEGINS_BEFORE_COMPONENTS,
            message="Pricing group has no prices, but a reservation unit uses it.",
            components=[],
            begin=JAN_1,
            end=None,
        ),
    ]
