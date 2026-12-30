import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

import pytest

from tilavarauspalvelu.enums import ApplicationRoundStatusChoice, ApplicationStatusChoice, Weekday
from utils.date_utils import local_datetime

from tests.factories import (
    AllocatedTimeSlotFactory,
    ApplicationFactory,
    ApplicationRoundFactory,
    ApplicationSectionFactory,
    PriceComponentFactory,
    PriceOptionFactory,
    PricingGroupFactory,
    ReservationUnitFactory,
    ReservationUnitOptionFactory,
    ReservationUnitPricingGroupFactory,
    TaxLevelFactory,
    UnitGroupFactory,
    UserFactory,
)
from tests.factories.application import ApplicationBuilder
from tests.helpers import freeze_time

from .helpers import SET_HANDLED_MUTATION, disable_reservation_generation

if TYPE_CHECKING:
    from tilavarauspalvelu.models import ApplicationRound, PriceOption, ReservationUnit

    from tests.helpers import GraphQLClient

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


# ── Helpers ──


JAN_1 = datetime.date(2027, 1, 1)
MAY_3 = datetime.date(2027, 5, 3)  # Monday
MAY_17 = datetime.date(2027, 5, 17)  # Monday
MAY_31 = datetime.date(2027, 5, 31)  # Monday


def create_allocation(
    *,
    application_round: ApplicationRound,
    reservation_unit: ReservationUnit,
    section_name: str = "Kenttä",
    price_option: PriceOption | None = None,
) -> None:
    """An allocation on Mondays 12-14 in May 2027, in a handled application."""
    application = ApplicationFactory.create_in_status_handled_no_sections(application_round=application_round)
    section = ApplicationSectionFactory.create(
        application=application,
        name=section_name,
        price_option=price_option,
        applied_reservations_per_week=1,
        reservations_begin_date=MAY_3,
        reservations_end_date=MAY_31,
    )
    option = ReservationUnitOptionFactory.create(application_section=section, reservation_unit=reservation_unit)
    AllocatedTimeSlotFactory.create(
        reservation_unit_option=option,
        day_of_the_week=Weekday.MONDAY,
        begin_time=datetime.time(12),
        end_time=datetime.time(14),
    )


def create_unit_with_price(
    *, name: str, price_option: PriceOption | None = None, valid_until: datetime.date | None = None
) -> ReservationUnit:
    unit_group = price_option.unit_group if price_option is not None else None
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(
        pricing_group=pricing_group,
        price_option=price_option,
        valid_from=JAN_1,
        valid_until=valid_until,
        amount=Decimal(10),
    )
    reservation_unit = ReservationUnitFactory.create(name=name)
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=pricing_group,
        begins=JAN_1,
    )
    return reservation_unit


# ── Set handled ──


def test_application_round__set_handled(graphql: GraphQLClient) -> None:
    application_round = ApplicationRoundFactory.create_in_status_in_allocation()
    assert application_round.status == ApplicationRoundStatusChoice.IN_ALLOCATION

    ApplicationFactory.create_in_status_handled(application_round=application_round)

    graphql.login_with_superuser()

    with disable_reservation_generation() as mock:
        response = graphql(SET_HANDLED_MUTATION, input_data={"pk": application_round.pk})

    assert mock.call_count == 1

    assert response.has_errors is False, response.errors

    application_round.refresh_from_db()
    assert application_round.status == ApplicationRoundStatusChoice.HANDLED


# The application period ends between 00:00 and 03:00 local time, when the UTC date is still the previous day.
@freeze_time(local_datetime(2026, 10, 12, 2))
def test_application_round__set_handled__on_the_night_the_application_period_ends(graphql: GraphQLClient) -> None:
    application_round = ApplicationRoundFactory.create_in_status_in_allocation(
        application_period_ends_at=local_datetime(2026, 10, 12, 1),
    )
    assert application_round.status == ApplicationRoundStatusChoice.IN_ALLOCATION

    ApplicationFactory.create_in_status_handled(application_round=application_round)

    graphql.login_with_superuser()

    with disable_reservation_generation():
        response = graphql(SET_HANDLED_MUTATION, input_data={"pk": application_round.pk})

    assert response.has_errors is False, response.errors

    application_round.refresh_from_db()
    assert application_round.status == ApplicationRoundStatusChoice.HANDLED


@pytest.mark.parametrize(
    "status",
    [
        ApplicationRoundStatusChoice.UPCOMING,
        ApplicationRoundStatusChoice.OPEN,
        ApplicationRoundStatusChoice.HANDLED,
        ApplicationRoundStatusChoice.RESULTS_SENT,
    ],
)
def test_application_round__set_handled__wrong_status(
    graphql: GraphQLClient, status: ApplicationRoundStatusChoice
) -> None:
    application_round = ApplicationRoundFactory.create_in_status(status)
    assert application_round.status == status

    graphql.login_with_superuser()

    with disable_reservation_generation():
        response = graphql(SET_HANDLED_MUTATION, input_data={"pk": application_round.pk})

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == ["Application round is not in allocation status."]


def test_application_round__set_handled__general_admin(graphql: GraphQLClient) -> None:
    application_round = ApplicationRoundFactory.create_in_status_in_allocation()
    assert application_round.status == ApplicationRoundStatusChoice.IN_ALLOCATION

    admin = UserFactory.create_with_general_role()
    graphql.force_login(admin)

    with disable_reservation_generation():
        response = graphql(SET_HANDLED_MUTATION, input_data={"pk": application_round.pk})

    assert response.has_errors is False, response.errors

    application_round.refresh_from_db()
    assert application_round.status == ApplicationRoundStatusChoice.HANDLED


def test_application_round__set_handled__unit_admin(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create()
    application_round = ApplicationRoundFactory.create_in_status_in_allocation(reservation_units=[reservation_unit])
    assert application_round.status == ApplicationRoundStatusChoice.IN_ALLOCATION

    unit = reservation_unit.unit
    admin = UserFactory.create_with_unit_role(units=[unit])
    graphql.force_login(admin)

    with disable_reservation_generation():
        response = graphql(SET_HANDLED_MUTATION, input_data={"pk": application_round.pk})

    assert response.has_errors is False, response.errors

    application_round.refresh_from_db()
    assert application_round.status == ApplicationRoundStatusChoice.HANDLED


def test_application_round__set_handled__unit_admin__no_perms_to_all_units(graphql: GraphQLClient) -> None:
    reservation_unit_1 = ReservationUnitFactory.create()
    reservation_unit_2 = ReservationUnitFactory.create()

    application_round = ApplicationRoundFactory.create_in_status_in_allocation(
        reservation_units=[reservation_unit_1, reservation_unit_2],
    )
    assert application_round.status == ApplicationRoundStatusChoice.IN_ALLOCATION

    unit = reservation_unit_1.unit
    admin = UserFactory.create_with_unit_role(units=[unit])
    graphql.force_login(admin)

    with disable_reservation_generation():
        response = graphql(SET_HANDLED_MUTATION, input_data={"pk": application_round.pk})

    assert response.error_message() == "No permission to update."


def test_application_round__set_handled__unit_admin__has_perms_to_all_units(graphql: GraphQLClient) -> None:
    reservation_unit_1 = ReservationUnitFactory.create()
    reservation_unit_2 = ReservationUnitFactory.create()

    application_round = ApplicationRoundFactory.create_in_status_in_allocation(
        reservation_units=[reservation_unit_1, reservation_unit_2],
    )
    assert application_round.status == ApplicationRoundStatusChoice.IN_ALLOCATION

    admin = UserFactory.create_with_unit_role(units=[reservation_unit_1.unit, reservation_unit_2.unit])
    graphql.force_login(admin)

    with disable_reservation_generation():
        response = graphql(SET_HANDLED_MUTATION, input_data={"pk": application_round.pk})

    assert response.has_errors is False, response.errors

    application_round.refresh_from_db()
    assert application_round.status == ApplicationRoundStatusChoice.HANDLED


@pytest.mark.parametrize(
    ("application_status", "raises_error"),
    [
        # ApplicationStatusChoice.DRAFT is an impossible status when  ApplicationRound status is not UPCOMING or OPEN
        # ApplicationStatusChoice.RECEIVED is an impossible status if ApplicationRound status is IN_ALLOCATION
        (ApplicationStatusChoice.IN_ALLOCATION, True),
        (ApplicationStatusChoice.HANDLED, False),
        # ApplicationStatusChoice.RESULTS_SENT is an impossible status if ApplicationRound status is IN_ALLOCATION
        (ApplicationStatusChoice.EXPIRED, False),
        (ApplicationStatusChoice.CANCELLED, False),
    ],
)
def test_application_round__set_handled__error__has_applications_in_status(
    graphql: GraphQLClient, application_status: ApplicationStatusChoice, raises_error: bool
) -> None:
    application_round = ApplicationRoundFactory.create_in_status_in_allocation()
    assert application_round.status == ApplicationRoundStatusChoice.IN_ALLOCATION

    application = ApplicationBuilder().with_status(application_status).in_application_round(application_round).create()
    assert application.status == application_status

    graphql.login_with_superuser()

    with disable_reservation_generation():
        response = graphql(SET_HANDLED_MUTATION, input_data={"pk": application_round.pk})

    if raises_error:
        assert response.has_errors is True, response.errors
        assert response.error_message() == "Mutation was unsuccessful."
        assert response.field_error_messages() == ["Application round has applications still in allocation."]
    else:
        assert response.has_errors is False, response.errors
        application_round.refresh_from_db()
        assert application_round.status == ApplicationRoundStatusChoice.HANDLED


# ── Prices ──


def test_application_round__set_handled__all_prices_exist(graphql: GraphQLClient) -> None:
    application_round = ApplicationRoundFactory.create_in_status_in_allocation()
    adults = PriceOptionFactory.create(unit_group=UnitGroupFactory.create())
    reservation_unit = create_unit_with_price(name="Halli", price_option=adults)
    create_allocation(application_round=application_round, reservation_unit=reservation_unit, price_option=adults)

    graphql.login_with_superuser()

    with disable_reservation_generation() as mock:
        response = graphql(SET_HANDLED_MUTATION, input_data={"pk": application_round.pk})

    assert response.has_errors is False, response.errors
    assert mock.call_count == 1

    application_round.refresh_from_db()
    assert application_round.status == ApplicationRoundStatusChoice.HANDLED


def test_application_round__set_handled__no_pricing_groups(graphql: GraphQLClient) -> None:
    application_round = ApplicationRoundFactory.create_in_status_in_allocation()
    reservation_unit = ReservationUnitFactory.create()
    create_allocation(application_round=application_round, reservation_unit=reservation_unit)

    graphql.login_with_superuser()

    with disable_reservation_generation() as mock:
        response = graphql(SET_HANDLED_MUTATION, input_data={"pk": application_round.pk})

    assert response.has_errors is False, response.errors
    assert mock.call_count == 1

    application_round.refresh_from_db()
    assert application_round.status == ApplicationRoundStatusChoice.HANDLED


def test_application_round__set_handled__mixed_pricing_groups(graphql: GraphQLClient) -> None:
    application_round = ApplicationRoundFactory.create_in_status_in_allocation()
    priced_unit = create_unit_with_price(name="Halli")
    unpriced_unit = ReservationUnitFactory.create(name="Kenttä")
    create_allocation(application_round=application_round, reservation_unit=priced_unit)
    create_allocation(application_round=application_round, reservation_unit=unpriced_unit)

    graphql.login_with_superuser()

    with disable_reservation_generation() as mock:
        response = graphql(SET_HANDLED_MUTATION, input_data={"pk": application_round.pk})

    assert mock.call_count == 0
    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == [
        (
            "Reservation units Kenttä have no pricing group, "
            "but other reservation units of the application round have one. "
            "All reservation units must have a pricing group, or none of them."
        ),
    ]
    assert response.field_error_codes() == ["APPLICATION_ROUND_PRICING_GROUPS_MIXED"]

    application_round.refresh_from_db()
    assert application_round.status == ApplicationRoundStatusChoice.IN_ALLOCATION


def test_application_round__set_handled__price_missing_on_a_date(graphql: GraphQLClient) -> None:
    application_round = ApplicationRoundFactory.create_in_status_in_allocation()
    adults = PriceOptionFactory.create(unit_group=UnitGroupFactory.create())
    reservation_unit = create_unit_with_price(name="Halli", price_option=adults, valid_until=MAY_17)
    create_allocation(
        application_round=application_round,
        reservation_unit=reservation_unit,
        section_name="Sulkapallo",
        price_option=adults,
    )

    graphql.login_with_superuser()

    with disable_reservation_generation() as mock:
        response = graphql(SET_HANDLED_MUTATION, input_data={"pk": application_round.pk})

    assert mock.call_count == 0
    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == [
        (
            "Application section 'Sulkapallo' cannot be priced in reservation unit 'Halli' on 2027-05-17: "
            "Reservation unit has no price on 2027-05-17."
        ),
    ]
    assert response.field_error_codes() == ["APPLICATION_ROUND_PRICE_MISSING"]

    application_round.refresh_from_db()
    assert application_round.status == ApplicationRoundStatusChoice.IN_ALLOCATION


# The clocks move from 03:00 to 04:00 on 2027-03-28, so these times do not fully exist on that day.
@pytest.mark.parametrize("end_time", [datetime.time(4), datetime.time(5)])
def test_application_round__set_handled__times_in_the_spring_gap_need_no_price(
    graphql: GraphQLClient, end_time: datetime.time
) -> None:
    application_round = ApplicationRoundFactory.create_in_status_in_allocation()
    application = ApplicationFactory.create_in_status_handled_no_sections(application_round=application_round)
    section = ApplicationSectionFactory.create(
        application=application,
        applied_reservations_per_week=1,
        reservations_begin_date=datetime.date(2027, 3, 21),
        reservations_end_date=datetime.date(2027, 3, 28),
    )
    reservation_unit = create_unit_with_price(name="Halli", valid_until=datetime.date(2027, 3, 27))
    option = ReservationUnitOptionFactory.create(application_section=section, reservation_unit=reservation_unit)
    AllocatedTimeSlotFactory.create(
        reservation_unit_option=option,
        day_of_the_week=Weekday.SUNDAY,
        begin_time=datetime.time(3),
        end_time=end_time,
    )

    graphql.login_with_superuser()

    with disable_reservation_generation() as mock:
        response = graphql(SET_HANDLED_MUTATION, input_data={"pk": application_round.pk})

    assert response.has_errors is False, response.errors
    assert mock.call_count == 1

    application_round.refresh_from_db()
    assert application_round.status == ApplicationRoundStatusChoice.HANDLED


@freeze_time(local_datetime(2026, 10, 12, 12))
def test_application_round__set_handled__tax_level_has_no_rate_today(graphql: GraphQLClient) -> None:
    application_round = ApplicationRoundFactory.create_in_status_in_allocation()
    tax_level = TaxLevelFactory.create(name="ALV", rates__begins=datetime.date(2027, 1, 1))
    pricing_group = PricingGroupFactory.create()
    PriceComponentFactory.create(
        pricing_group=pricing_group,
        tax_level=tax_level,
        valid_from=JAN_1,
        amount=Decimal(10),
    )
    reservation_unit = ReservationUnitFactory.create(name="Halli")
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=pricing_group,
        begins=JAN_1,
    )
    create_allocation(application_round=application_round, reservation_unit=reservation_unit, section_name="Sulkapallo")

    graphql.login_with_superuser()

    with disable_reservation_generation() as mock:
        response = graphql(SET_HANDLED_MUTATION, input_data={"pk": application_round.pk})

    assert mock.call_count == 0
    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == [
        (
            "Application section 'Sulkapallo' cannot be priced in reservation unit 'Halli' on 2027-05-03: "
            "Tax level 'ALV' has no rate on 2026-10-12."
        ),
    ]
    assert response.field_error_codes() == ["APPLICATION_ROUND_PRICE_MISSING"]

    application_round.refresh_from_db()
    assert application_round.status == ApplicationRoundStatusChoice.IN_ALLOCATION
