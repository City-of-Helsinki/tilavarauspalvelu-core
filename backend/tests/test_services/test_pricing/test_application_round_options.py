import datetime
from typing import TYPE_CHECKING, Any

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from tilavarauspalvelu.models import PriceComponent, ReservationUnitPricingGroup
from tilavarauspalvelu.services.pricing.application_round_options import (
    RoundOptionError,
    application_round_price_options,
    check_application_round_change,
    check_price_option_change_keeps_round_options,
    check_pricing_change_keeps_round_options,
    check_reservation_unit_schedule_keeps_round_options,
)
from tilavarauspalvelu.typing import error_codes

from tests.helpers import freeze_time

if TYPE_CHECKING:
    from tilavarauspalvelu.models import ApplicationRound, PricingGroup, ReservationUnit
from utils.date_utils import local_datetime, local_start_of_day

from tests.factories import (
    ApplicationFactory,
    ApplicationRoundFactory,
    PriceComponentFactory,
    PriceOptionFactory,
    PricingGroupFactory,
    ReservationFactory,
    ReservationUnitFactory,
    ReservationUnitPricingGroupFactory,
    UnitGroupFactory,
)

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


PERIOD_BEGIN = datetime.date(2027, 5, 1)
PERIOD_END = datetime.date(2027, 8, 31)
JAN_1 = datetime.date(2027, 1, 1)
JUN_1 = datetime.date(2027, 6, 1)


# ── Helpers ──


def create_round(reservation_units: list[ReservationUnit], **kwargs: Any) -> ApplicationRound:
    return ApplicationRoundFactory.create(
        reservation_units=reservation_units,
        application_period_begins_at=local_datetime() - datetime.timedelta(weeks=8),
        application_period_ends_at=local_datetime() - datetime.timedelta(weeks=4),
        reservation_period_begin_date=PERIOD_BEGIN,
        reservation_period_end_date=PERIOD_END,
        **kwargs,
    )


def create_unit_using(pricing_group: PricingGroup, begins: datetime.date = JAN_1) -> ReservationUnit:
    reservation_unit = ReservationUnitFactory.create()
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=pricing_group,
        begins=begins,
    )
    return reservation_unit


def complete_reservation_creation(application_round: ApplicationRound) -> None:
    application_round.handled_at = local_datetime()
    application_round.save()
    application = ApplicationFactory.create_in_status_handled(application_round=application_round)
    ReservationFactory.create(
        reservation_series__allocated_time_slot__reservation_unit_option__application_section__application=application,
    )


# ── Offered options ──


def test_round_price_options__no_reservation_units() -> None:
    application_round = create_round([])

    assert application_round_price_options(application_round) == []


def test_round_price_options__reservation_units_without_pricing_group() -> None:
    application_round = create_round([ReservationUnitFactory.create()])

    assert application_round_price_options(application_round) == []


def test_round_price_options__shared_group__ordered_by_name() -> None:
    unit_group = UnitGroupFactory.create()
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    juniors = PriceOptionFactory.create(unit_group=unit_group, name="Juniors")
    adults = PriceOptionFactory.create(unit_group=unit_group, name="Adults")
    PriceComponentFactory.create(pricing_group=pricing_group, price_option=juniors, valid_from=JAN_1)
    PriceComponentFactory.create(pricing_group=pricing_group, price_option=adults, valid_from=JAN_1)

    application_round = create_round([create_unit_using(pricing_group), create_unit_using(pricing_group)])

    assert application_round_price_options(application_round) == [adults, juniors]


def test_round_price_options__inactive_option_is_not_offered() -> None:
    unit_group = UnitGroupFactory.create()
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    adults = PriceOptionFactory.create(unit_group=unit_group, is_active=False)
    PriceComponentFactory.create(pricing_group=pricing_group, price_option=adults, valid_from=JAN_1)

    application_round = create_round([create_unit_using(pricing_group)])

    assert application_round_price_options(application_round) == []


def test_round_price_options__component_without_option_offers_active_unit_group_options() -> None:
    unit_group = UnitGroupFactory.create()
    adults = PriceOptionFactory.create(unit_group=unit_group, name="Adults")
    juniors = PriceOptionFactory.create(unit_group=unit_group, name="Juniors")
    PriceOptionFactory.create(unit_group=unit_group, is_active=False)
    PriceOptionFactory.create()
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=pricing_group, price_option=None, valid_from=JAN_1)

    application_round = create_round([create_unit_using(pricing_group)])

    assert application_round_price_options(application_round) == [adults, juniors]


def test_round_price_options__component_without_option_does_not_offer_sports_event_option() -> None:
    unit_group = UnitGroupFactory.create()
    adults = PriceOptionFactory.create(unit_group=unit_group, name="Adults")
    PriceOptionFactory.create(unit_group=unit_group, name="Events", is_sports_event=True)
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=pricing_group, price_option=None, valid_from=JAN_1)

    application_round = create_round([create_unit_using(pricing_group)])

    assert application_round_price_options(application_round) == [adults]


def test_round_price_options__sports_event_option_is_not_offered() -> None:
    unit_group = UnitGroupFactory.create()
    adults = PriceOptionFactory.create(unit_group=unit_group, name="Adults")
    events = PriceOptionFactory.create(unit_group=unit_group, name="Events", is_sports_event=True)
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=pricing_group, price_option=adults, valid_from=JAN_1)
    PriceComponentFactory.create(pricing_group=pricing_group, price_option=events, valid_from=JAN_1)

    application_round = create_round([create_unit_using(pricing_group)])

    assert application_round_price_options(application_round) == [adults]


def test_round_price_options__own_group_component_without_option_offers_no_option() -> None:
    pricing_group = PricingGroupFactory.create(unit_group=None)
    PriceComponentFactory.create(pricing_group=pricing_group, price_option=None, valid_from=JAN_1)

    application_round = create_round([create_unit_using(pricing_group)])

    assert application_round_price_options(application_round) == []


def test_round_price_options__explicit_and_implicit_options_match() -> None:
    unit_group = UnitGroupFactory.create()
    adults = PriceOptionFactory.create(unit_group=unit_group, name="Adults")
    juniors = PriceOptionFactory.create(unit_group=unit_group, name="Juniors")

    explicit_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=explicit_group, price_option=adults, valid_from=JAN_1)
    PriceComponentFactory.create(pricing_group=explicit_group, price_option=juniors, valid_from=JAN_1)
    implicit_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=implicit_group, price_option=None, valid_from=JAN_1)

    application_round = create_round([create_unit_using(explicit_group), create_unit_using(implicit_group)])

    assert application_round_price_options(application_round) == [adults, juniors]


def test_round_price_options__groups_with_different_options() -> None:
    unit_group = UnitGroupFactory.create()
    adults = PriceOptionFactory.create(unit_group=unit_group)
    juniors = PriceOptionFactory.create(unit_group=unit_group)

    first_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=first_group, price_option=adults, valid_from=JAN_1)
    PriceComponentFactory.create(pricing_group=first_group, price_option=juniors, valid_from=JAN_1)

    second_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=second_group, price_option=adults, valid_from=JAN_1)

    application_round = create_round([create_unit_using(first_group), create_unit_using(second_group)])

    assert application_round_price_options(application_round) == [adults]


def test_round_price_options__option_ends_during_period() -> None:
    unit_group = UnitGroupFactory.create()
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    adults = PriceOptionFactory.create(unit_group=unit_group)
    juniors = PriceOptionFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=pricing_group, price_option=adults, valid_from=JAN_1)
    PriceComponentFactory.create(pricing_group=pricing_group, price_option=juniors, valid_from=JAN_1, valid_until=JUN_1)

    application_round = create_round([create_unit_using(pricing_group)])

    assert application_round_price_options(application_round) == [adults]


def test_round_price_options__option_ends_on_last_day_of_period() -> None:
    unit_group = UnitGroupFactory.create()
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    adults = PriceOptionFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(
        pricing_group=pricing_group,
        price_option=adults,
        valid_from=JAN_1,
        valid_until=PERIOD_END,
    )

    application_round = create_round([create_unit_using(pricing_group)])

    assert application_round_price_options(application_round) == []


def test_round_price_options__pricing_group_changes_during_period() -> None:
    unit_group = UnitGroupFactory.create()
    adults = PriceOptionFactory.create(unit_group=unit_group)

    first_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=first_group, price_option=adults, valid_from=JAN_1)
    second_group = PricingGroupFactory.create(unit_group=None)
    PriceComponentFactory.create(pricing_group=second_group, price_option=None, valid_from=JAN_1)

    reservation_unit = create_unit_using(first_group)
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=second_group,
        begins=JUN_1,
    )

    application_round = create_round([reservation_unit])

    assert application_round_price_options(application_round) == []


# ── Round change ──


def test_round_change__new_round_with_same_options() -> None:
    unit_group = UnitGroupFactory.create()
    adults = PriceOptionFactory.create(unit_group=unit_group)
    first_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=first_group, price_option=adults, valid_from=JAN_1)
    second_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=second_group, price_option=adults, valid_from=JAN_1)

    first_unit = create_unit_using(first_group)
    second_unit = create_unit_using(second_group)

    errors = check_application_round_change(
        application_round_pk=None,
        reservation_unit_pks=[first_unit.pk, second_unit.pk],
        period_begin=PERIOD_BEGIN,
        period_end=PERIOD_END,
    )

    assert errors == []


def test_round_change__new_round_with_different_options() -> None:
    unit_group = UnitGroupFactory.create()
    adults = PriceOptionFactory.create(unit_group=unit_group, name="Adults")
    juniors = PriceOptionFactory.create(unit_group=unit_group, name="Juniors")
    first_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=first_group, price_option=adults, valid_from=JAN_1)
    PriceComponentFactory.create(pricing_group=first_group, price_option=juniors, valid_from=JAN_1)
    second_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=second_group, price_option=adults, valid_from=JAN_1)

    first_unit = create_unit_using(first_group)
    second_unit = create_unit_using(second_group)

    errors = check_application_round_change(
        application_round_pk=None,
        reservation_unit_pks=[first_unit.pk, second_unit.pk],
        period_begin=PERIOD_BEGIN,
        period_end=PERIOD_END,
    )

    message = (
        f"Reservation unit {second_unit.pk} has price options 'Adults' on 2027-05-01, "
        f"but reservation unit {first_unit.pk} has 'Adults', 'Juniors' on 2027-05-01. "
        f"All reservation units must have the same price options for the whole reservation period."
    )
    assert errors == [RoundOptionError(code=error_codes.APPLICATION_ROUND_PRICE_OPTIONS_INCONSISTENT, message=message)]


def test_round_change__new_round_with_option_for_part_of_period() -> None:
    unit_group = UnitGroupFactory.create()
    adults = PriceOptionFactory.create(unit_group=unit_group, name="Adults")
    juniors = PriceOptionFactory.create(unit_group=unit_group, name="Juniors")
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=pricing_group, price_option=adults, valid_from=JUN_1)
    PriceComponentFactory.create(pricing_group=pricing_group, price_option=juniors, valid_from=JAN_1)

    reservation_unit = create_unit_using(pricing_group)

    errors = check_application_round_change(
        application_round_pk=None,
        reservation_unit_pks=[reservation_unit.pk],
        period_begin=PERIOD_BEGIN,
        period_end=PERIOD_END,
    )

    message = (
        f"Reservation unit {reservation_unit.pk} has price options 'Adults', 'Juniors' on 2027-06-01, "
        f"but reservation unit {reservation_unit.pk} has 'Juniors' on 2027-05-01. "
        f"All reservation units must have the same price options for the whole reservation period."
    )
    assert errors == [RoundOptionError(code=error_codes.APPLICATION_ROUND_PRICE_OPTIONS_INCONSISTENT, message=message)]


def test_round_change__saved_round_loses_option() -> None:
    unit_group = UnitGroupFactory.create()
    adults = PriceOptionFactory.create(unit_group=unit_group, name="Adults")
    juniors = PriceOptionFactory.create(unit_group=unit_group, name="Juniors")
    first_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=first_group, price_option=adults, valid_from=JAN_1)
    PriceComponentFactory.create(pricing_group=first_group, price_option=juniors, valid_from=JAN_1)
    second_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=second_group, price_option=adults, valid_from=JAN_1)

    first_unit = create_unit_using(first_group)
    second_unit = create_unit_using(second_group)
    application_round = create_round([first_unit])

    errors = check_application_round_change(
        application_round_pk=application_round.pk,
        reservation_unit_pks=[second_unit.pk],
        period_begin=PERIOD_BEGIN,
        period_end=PERIOD_END,
    )

    message = (
        "The change removes price options 'Juniors' from the application round. "
        "Applicants can select them until the reservations of the round are made."
    )
    assert errors == [RoundOptionError(code=error_codes.APPLICATION_ROUND_PRICE_OPTIONS_REMOVED, message=message)]


def test_round_change__saved_round_with_reservations_can_lose_option() -> None:
    unit_group = UnitGroupFactory.create()
    adults = PriceOptionFactory.create(unit_group=unit_group)
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=pricing_group, price_option=adults, valid_from=JAN_1)

    application_round = create_round([create_unit_using(pricing_group)])
    complete_reservation_creation(application_round)

    other_unit = ReservationUnitFactory.create()

    errors = check_application_round_change(
        application_round_pk=application_round.pk,
        reservation_unit_pks=[other_unit.pk],
        period_begin=PERIOD_BEGIN,
        period_end=PERIOD_END,
    )

    assert errors == []


# ── Pricing change ──


def test_pricing_change__option_removed_from_shared_group() -> None:
    unit_group = UnitGroupFactory.create()
    adults = PriceOptionFactory.create(unit_group=unit_group, name="Adults")
    juniors = PriceOptionFactory.create(unit_group=unit_group, name="Juniors")
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    adults_component = PriceComponentFactory.create(pricing_group=pricing_group, price_option=adults, valid_from=JAN_1)
    PriceComponentFactory.create(pricing_group=pricing_group, price_option=juniors, valid_from=JAN_1)

    application_round = create_round([create_unit_using(pricing_group)], name="Summer")

    errors = check_pricing_change_keeps_round_options(
        pricing_group=pricing_group,
        components=[adults_component],
        reservation_unit_rows=None,
    )

    message = (
        f"Application round '{application_round.name}': "
        "The change removes price options 'Juniors' from the application round. "
        "Applicants can select them until the reservations of the round are made."
    )
    assert errors == [RoundOptionError(code=error_codes.APPLICATION_ROUND_PRICE_OPTIONS_REMOVED, message=message)]


def test_pricing_change__option_added_to_only_group() -> None:
    unit_group = UnitGroupFactory.create()
    adults = PriceOptionFactory.create(unit_group=unit_group)
    juniors = PriceOptionFactory.create(unit_group=unit_group)
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    adults_component = PriceComponentFactory.create(pricing_group=pricing_group, price_option=adults, valid_from=JAN_1)

    create_round([create_unit_using(pricing_group)])

    juniors_component = PriceComponentFactory.build(pricing_group=pricing_group, price_option=juniors, valid_from=JAN_1)
    errors = check_pricing_change_keeps_round_options(
        pricing_group=pricing_group,
        components=[adults_component, juniors_component],
        reservation_unit_rows=None,
    )

    assert errors == []


def test_pricing_change__explicit_options_replaced_by_component_without_option() -> None:
    unit_group = UnitGroupFactory.create()
    adults = PriceOptionFactory.create(unit_group=unit_group)
    juniors = PriceOptionFactory.create(unit_group=unit_group)
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=pricing_group, price_option=adults, valid_from=JAN_1)
    PriceComponentFactory.create(pricing_group=pricing_group, price_option=juniors, valid_from=JAN_1)

    create_round([create_unit_using(pricing_group)])

    component_for_all = PriceComponentFactory.build(pricing_group=pricing_group, price_option=None, valid_from=JAN_1)
    errors = check_pricing_change_keeps_round_options(
        pricing_group=pricing_group,
        components=[component_for_all],
        reservation_unit_rows=None,
    )

    assert errors == []


def test_pricing_change__option_added_to_one_of_two_groups() -> None:
    unit_group = UnitGroupFactory.create()
    adults = PriceOptionFactory.create(unit_group=unit_group, name="Adults")
    juniors = PriceOptionFactory.create(unit_group=unit_group, name="Juniors")
    first_group = PricingGroupFactory.create(unit_group=unit_group)
    first_component = PriceComponentFactory.create(pricing_group=first_group, price_option=adults, valid_from=JAN_1)
    second_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=second_group, price_option=adults, valid_from=JAN_1)

    first_unit = create_unit_using(first_group)
    second_unit = create_unit_using(second_group)
    application_round = create_round([first_unit, second_unit])

    juniors_component = PriceComponentFactory.build(pricing_group=first_group, price_option=juniors, valid_from=JAN_1)
    errors = check_pricing_change_keeps_round_options(
        pricing_group=first_group,
        components=[first_component, juniors_component],
        reservation_unit_rows=None,
    )

    message = (
        f"Application round '{application_round.name}': "
        f"Reservation unit {second_unit.pk} has price options 'Adults' on 2027-05-01, "
        f"but reservation unit {first_unit.pk} has 'Adults', 'Juniors' on 2027-05-01. "
        f"All reservation units must have the same price options for the whole reservation period."
    )
    assert errors == [RoundOptionError(code=error_codes.APPLICATION_ROUND_PRICE_OPTIONS_INCONSISTENT, message=message)]


def test_pricing_change__reservation_unit_moves_to_group_without_option() -> None:
    unit_group = UnitGroupFactory.create()
    adults = PriceOptionFactory.create(unit_group=unit_group, name="Adults")
    shared_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=shared_group, price_option=adults, valid_from=JAN_1)
    other_group = PricingGroupFactory.create(unit_group=None)
    other_component = PriceComponentFactory.create(pricing_group=other_group, price_option=None, valid_from=JAN_1)

    reservation_unit = create_unit_using(shared_group)
    application_round = create_round([reservation_unit])

    new_row = ReservationUnitPricingGroupFactory.build(
        reservation_unit=reservation_unit,
        pricing_group=other_group,
        begins=JUN_1,
    )
    errors = check_pricing_change_keeps_round_options(
        pricing_group=other_group,
        components=[other_component],
        reservation_unit_rows=[new_row],
    )

    assert [error.code for error in errors] == [
        error_codes.APPLICATION_ROUND_PRICE_OPTIONS_INCONSISTENT,
        error_codes.APPLICATION_ROUND_PRICE_OPTIONS_REMOVED,
    ]
    assert all(error.message.startswith(f"Application round '{application_round.name}': ") for error in errors)


def test_pricing_change__new_group_without_pk() -> None:
    unit_group = UnitGroupFactory.create()
    adults = PriceOptionFactory.create(unit_group=unit_group)
    shared_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=shared_group, price_option=adults, valid_from=JAN_1)

    reservation_unit = create_unit_using(shared_group)
    create_round([reservation_unit])

    new_group = PricingGroupFactory.build(unit_group=unit_group)
    new_component = PriceComponent(pricing_group=new_group, price_option=adults, valid_from=JAN_1)
    new_row = ReservationUnitPricingGroup(reservation_unit=reservation_unit, pricing_group=new_group, begins=JUN_1)

    errors = check_pricing_change_keeps_round_options(
        pricing_group=new_group,
        components=[new_component],
        reservation_unit_rows=[new_row],
    )

    assert errors == []


def test_pricing_change__round_with_reservations_is_not_checked() -> None:
    unit_group = UnitGroupFactory.create()
    adults = PriceOptionFactory.create(unit_group=unit_group)
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=pricing_group, price_option=adults, valid_from=JAN_1)

    application_round = create_round([create_unit_using(pricing_group)])
    complete_reservation_creation(application_round)

    errors = check_pricing_change_keeps_round_options(
        pricing_group=pricing_group,
        components=[],
        reservation_unit_rows=None,
    )

    assert errors == []


def test_pricing_change__handled_round_without_reservations_is_checked() -> None:
    unit_group = UnitGroupFactory.create()
    adults = PriceOptionFactory.create(unit_group=unit_group)
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=pricing_group, price_option=adults, valid_from=JAN_1)

    application_round = create_round([create_unit_using(pricing_group)])
    application_round.handled_at = local_datetime()
    application_round.save()

    errors = check_pricing_change_keeps_round_options(
        pricing_group=pricing_group,
        components=[],
        reservation_unit_rows=None,
    )

    assert [error.code for error in errors] == [error_codes.APPLICATION_ROUND_PRICE_OPTIONS_REMOVED]


def test_pricing_change__round_with_ended_reservation_period_is_not_checked() -> None:
    unit_group = UnitGroupFactory.create()
    adults = PriceOptionFactory.create(unit_group=unit_group)
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=pricing_group, price_option=adults, valid_from=JAN_1)

    application_round = create_round([create_unit_using(pricing_group)])
    application_round.handled_at = local_datetime()
    application_round.save()

    day_after_period = PERIOD_END + datetime.timedelta(days=1)
    start_of_day_after_period = local_start_of_day(day_after_period)
    with freeze_time(start_of_day_after_period):
        errors = check_pricing_change_keeps_round_options(
            pricing_group=pricing_group,
            components=[],
            reservation_unit_rows=None,
        )

    assert errors == []


def test_pricing_change__query_count_does_not_grow_with_rounds() -> None:
    unit_group = UnitGroupFactory.create()
    adults = PriceOptionFactory.create(unit_group=unit_group)
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    component = PriceComponentFactory.create(pricing_group=pricing_group, price_option=adults, valid_from=JAN_1)
    create_round([create_unit_using(pricing_group)])

    with CaptureQueriesContext(connection) as one_round:
        check_pricing_change_keeps_round_options(
            pricing_group=pricing_group,
            components=[component],
            reservation_unit_rows=None,
        )

    create_round([create_unit_using(pricing_group), create_unit_using(pricing_group)])
    create_round([create_unit_using(pricing_group)])

    with CaptureQueriesContext(connection) as three_rounds:
        errors = check_pricing_change_keeps_round_options(
            pricing_group=pricing_group,
            components=[component],
            reservation_unit_rows=None,
        )

    assert errors == []
    assert len(three_rounds) == len(one_round)


# ── Price option change ──


def test_price_option_change__deactivated_implicit_option_is_checked() -> None:
    unit_group = UnitGroupFactory.create()
    adults = PriceOptionFactory.create(unit_group=unit_group)
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=pricing_group, price_option=None, valid_from=JAN_1)
    create_round([create_unit_using(pricing_group)])

    adults.is_active = False

    errors = check_price_option_change_keeps_round_options(adults)

    assert [error.code for error in errors] == [error_codes.APPLICATION_ROUND_PRICE_OPTIONS_REMOVED]


def test_price_option_change__deactivated_explicit_option_is_checked() -> None:
    unit_group = UnitGroupFactory.create()
    adults = PriceOptionFactory.create(unit_group=unit_group)
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=pricing_group, price_option=adults, valid_from=JAN_1)
    create_round([create_unit_using(pricing_group)])

    adults.is_active = False

    errors = check_price_option_change_keeps_round_options(adults)

    assert [error.code for error in errors] == [error_codes.APPLICATION_ROUND_PRICE_OPTIONS_REMOVED]


def test_price_option_change__implicit_option_marked_as_sports_event_is_checked() -> None:
    unit_group = UnitGroupFactory.create()
    adults = PriceOptionFactory.create(unit_group=unit_group)
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=pricing_group, price_option=None, valid_from=JAN_1)
    create_round([create_unit_using(pricing_group)])

    adults.is_sports_event = True

    errors = check_price_option_change_keeps_round_options(adults)

    assert [error.code for error in errors] == [error_codes.APPLICATION_ROUND_PRICE_OPTIONS_REMOVED]


def test_price_option_change__explicit_option_marked_as_sports_event_is_checked() -> None:
    unit_group = UnitGroupFactory.create()
    adults = PriceOptionFactory.create(unit_group=unit_group)
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=pricing_group, price_option=adults, valid_from=JAN_1)
    create_round([create_unit_using(pricing_group)])

    adults.is_sports_event = True

    errors = check_price_option_change_keeps_round_options(adults)

    assert [error.code for error in errors] == [error_codes.APPLICATION_ROUND_PRICE_OPTIONS_REMOVED]


def test_price_option_change__new_sports_event_option_for_round_with_explicit_and_implicit_groups() -> None:
    unit_group = UnitGroupFactory.create()
    adults = PriceOptionFactory.create(unit_group=unit_group)
    explicit_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=explicit_group, price_option=adults, valid_from=JAN_1)
    implicit_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=implicit_group, price_option=None, valid_from=JAN_1)
    create_round([create_unit_using(explicit_group), create_unit_using(implicit_group)])

    events = PriceOptionFactory.build(unit_group=unit_group, is_sports_event=True)

    errors = check_price_option_change_keeps_round_options(events)

    assert errors == []


def test_price_option_change__sports_event_flag_removed_for_round_with_explicit_and_implicit_groups() -> None:
    unit_group = UnitGroupFactory.create()
    adults = PriceOptionFactory.create(unit_group=unit_group)
    events = PriceOptionFactory.create(unit_group=unit_group, is_sports_event=True)
    explicit_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=explicit_group, price_option=adults, valid_from=JAN_1)
    implicit_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=implicit_group, price_option=None, valid_from=JAN_1)
    create_round([create_unit_using(explicit_group), create_unit_using(implicit_group)])

    events.is_sports_event = False

    errors = check_price_option_change_keeps_round_options(events)

    assert [error.code for error in errors] == [error_codes.APPLICATION_ROUND_PRICE_OPTIONS_INCONSISTENT]


def test_price_option_change__round_with_ended_reservation_period_is_not_checked() -> None:
    unit_group = UnitGroupFactory.create()
    adults = PriceOptionFactory.create(unit_group=unit_group)
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=pricing_group, price_option=None, valid_from=JAN_1)
    application_round = create_round([create_unit_using(pricing_group)])
    application_round.handled_at = local_datetime()
    application_round.save()

    adults.is_active = False

    day_after_period = PERIOD_END + datetime.timedelta(days=1)
    start_of_day_after_period = local_start_of_day(day_after_period)
    with freeze_time(start_of_day_after_period):
        errors = check_price_option_change_keeps_round_options(adults)

    assert errors == []


def test_price_option_change__query_count_does_not_grow_with_rounds() -> None:
    unit_group = UnitGroupFactory.create()
    adults = PriceOptionFactory.create(unit_group=unit_group)
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=pricing_group, price_option=adults, valid_from=JAN_1)
    create_round([create_unit_using(pricing_group)])

    with CaptureQueriesContext(connection) as one_round:
        check_price_option_change_keeps_round_options(adults)

    create_round([create_unit_using(pricing_group), create_unit_using(pricing_group)])
    create_round([create_unit_using(pricing_group)])

    with CaptureQueriesContext(connection) as three_rounds:
        errors = check_price_option_change_keeps_round_options(adults)

    assert errors == []
    assert len(three_rounds) == len(one_round)


# ── Reservation unit schedule ──


def schedule_with_new_row(
    reservation_unit: ReservationUnit,
    pricing_group: PricingGroup,
    begins: datetime.date,
) -> list[ReservationUnitPricingGroup]:
    saved_rows = list(ReservationUnitPricingGroup.objects.filter(reservation_unit=reservation_unit))
    new_row = ReservationUnitPricingGroup(reservation_unit=reservation_unit, pricing_group=pricing_group, begins=begins)
    return [*saved_rows, new_row]


def test_schedule_change__move_to_group_without_option() -> None:
    unit_group = UnitGroupFactory.create()
    adults = PriceOptionFactory.create(unit_group=unit_group, name="Adults")
    shared_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=shared_group, price_option=adults, valid_from=JAN_1)
    own_group = PricingGroupFactory.create(unit_group=None)
    PriceComponentFactory.create(pricing_group=own_group, price_option=None, valid_from=JAN_1)

    reservation_unit = create_unit_using(shared_group)
    application_round = create_round([reservation_unit])

    errors = check_reservation_unit_schedule_keeps_round_options(
        reservation_unit_pk=reservation_unit.pk,
        rows=schedule_with_new_row(reservation_unit, own_group, JUN_1),
    )

    assert [error.code for error in errors] == [
        error_codes.APPLICATION_ROUND_PRICE_OPTIONS_INCONSISTENT,
        error_codes.APPLICATION_ROUND_PRICE_OPTIONS_REMOVED,
    ]
    assert [error.message for error in errors] == [
        (
            f"Application round '{application_round.name}': "
            f"Reservation unit {reservation_unit.pk} has price options (none) on {JUN_1.isoformat()}, "
            f"but reservation unit {reservation_unit.pk} has 'Adults' on {PERIOD_BEGIN.isoformat()}. "
            f"All reservation units must have the same price options for the whole reservation period."
        ),
        (
            f"Application round '{application_round.name}': "
            f"The change removes price options 'Adults' from the application round. "
            f"Applicants can select them until the reservations of the round are made."
        ),
    ]


def test_schedule_change__move_to_group_with_same_options() -> None:
    unit_group = UnitGroupFactory.create()
    adults = PriceOptionFactory.create(unit_group=unit_group)
    shared_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=shared_group, price_option=adults, valid_from=JAN_1)
    other_shared_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=other_shared_group, price_option=adults, valid_from=JAN_1)

    reservation_unit = create_unit_using(shared_group)
    create_round([reservation_unit, create_unit_using(shared_group)])

    errors = check_reservation_unit_schedule_keeps_round_options(
        reservation_unit_pk=reservation_unit.pk,
        rows=schedule_with_new_row(reservation_unit, other_shared_group, JUN_1),
    )

    assert errors == []


def test_schedule_change__other_reservation_unit_of_round_keeps_its_options() -> None:
    unit_group = UnitGroupFactory.create()
    adults = PriceOptionFactory.create(unit_group=unit_group, name="Adults")
    shared_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=shared_group, price_option=adults, valid_from=JAN_1)
    own_group = PricingGroupFactory.create(unit_group=None)
    PriceComponentFactory.create(pricing_group=own_group, price_option=None, valid_from=JAN_1)

    reservation_unit = create_unit_using(shared_group)
    other_reservation_unit = create_unit_using(shared_group)
    create_round([reservation_unit, other_reservation_unit])

    errors = check_reservation_unit_schedule_keeps_round_options(
        reservation_unit_pk=reservation_unit.pk,
        rows=schedule_with_new_row(reservation_unit, own_group, PERIOD_BEGIN),
    )

    assert [error.code for error in errors] == [
        error_codes.APPLICATION_ROUND_PRICE_OPTIONS_INCONSISTENT,
        error_codes.APPLICATION_ROUND_PRICE_OPTIONS_REMOVED,
    ]


def test_schedule_change__each_round_is_checked_for_its_own_period() -> None:
    unit_group = UnitGroupFactory.create()
    adults = PriceOptionFactory.create(unit_group=unit_group, name="Adults")
    shared_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=shared_group, price_option=adults, valid_from=JAN_1)
    own_group = PricingGroupFactory.create(unit_group=None)
    PriceComponentFactory.create(pricing_group=own_group, price_option=None, valid_from=JAN_1)

    reservation_unit = create_unit_using(shared_group)
    create_round([reservation_unit], name="Summer 2027")
    ApplicationRoundFactory.create(
        name="Summer 2028",
        reservation_units=[reservation_unit],
        application_period_begins_at=local_datetime() - datetime.timedelta(weeks=8),
        application_period_ends_at=local_datetime() - datetime.timedelta(weeks=4),
        reservation_period_begin_date=datetime.date(2028, 5, 1),
        reservation_period_end_date=datetime.date(2028, 8, 31),
    )

    errors = check_reservation_unit_schedule_keeps_round_options(
        reservation_unit_pk=reservation_unit.pk,
        rows=schedule_with_new_row(reservation_unit, own_group, datetime.date(2028, 1, 1)),
    )

    assert [error.code for error in errors] == [error_codes.APPLICATION_ROUND_PRICE_OPTIONS_REMOVED]
    assert [error.message for error in errors] == [
        (
            "Application round 'Summer 2028': "
            "The change removes price options 'Adults' from the application round. "
            "Applicants can select them until the reservations of the round are made."
        ),
    ]


def test_schedule_change__round_with_reservations_is_not_checked() -> None:
    unit_group = UnitGroupFactory.create()
    adults = PriceOptionFactory.create(unit_group=unit_group)
    shared_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=shared_group, price_option=adults, valid_from=JAN_1)
    own_group = PricingGroupFactory.create(unit_group=None)

    reservation_unit = create_unit_using(shared_group)
    application_round = create_round([reservation_unit])
    complete_reservation_creation(application_round)

    errors = check_reservation_unit_schedule_keeps_round_options(
        reservation_unit_pk=reservation_unit.pk,
        rows=schedule_with_new_row(reservation_unit, own_group, JUN_1),
    )

    assert errors == []


def test_schedule_change__round_with_ended_reservation_period_is_not_checked() -> None:
    unit_group = UnitGroupFactory.create()
    adults = PriceOptionFactory.create(unit_group=unit_group)
    shared_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=shared_group, price_option=adults, valid_from=JAN_1)
    own_group = PricingGroupFactory.create(unit_group=None)

    reservation_unit = create_unit_using(shared_group)
    create_round([reservation_unit])

    day_after_period = PERIOD_END + datetime.timedelta(days=1)
    start_of_day_after_period = local_start_of_day(day_after_period)
    with freeze_time(start_of_day_after_period):
        errors = check_reservation_unit_schedule_keeps_round_options(
            reservation_unit_pk=reservation_unit.pk,
            rows=schedule_with_new_row(reservation_unit, own_group, PERIOD_END + datetime.timedelta(days=2)),
        )

    assert errors == []


def test_schedule_change__query_count_does_not_grow_with_rounds() -> None:
    unit_group = UnitGroupFactory.create()
    adults = PriceOptionFactory.create(unit_group=unit_group)
    shared_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=shared_group, price_option=adults, valid_from=JAN_1)
    other_shared_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=other_shared_group, price_option=adults, valid_from=JAN_1)

    reservation_unit = create_unit_using(shared_group)
    create_round([reservation_unit, create_unit_using(shared_group)])
    rows = schedule_with_new_row(reservation_unit, other_shared_group, JUN_1)

    with CaptureQueriesContext(connection) as one_round:
        check_reservation_unit_schedule_keeps_round_options(reservation_unit_pk=reservation_unit.pk, rows=rows)

    create_round([reservation_unit, create_unit_using(shared_group)])
    create_round([reservation_unit])

    with CaptureQueriesContext(connection) as three_rounds:
        errors = check_reservation_unit_schedule_keeps_round_options(reservation_unit_pk=reservation_unit.pk, rows=rows)

    assert errors == []
    assert len(three_rounds) == len(one_round)
