import datetime
from typing import TYPE_CHECKING

import pytest

from tilavarauspalvelu.enums import PaymentType, UserRoleChoice
from tilavarauspalvelu.models import PricingGroup, ReservationUnitPricingGroup
from tilavarauspalvelu.typing import error_codes
from utils.date_utils import local_date

from tests.factories import (
    ApplicationRoundFactory,
    PriceComponentFactory,
    PriceOptionFactory,
    PricingGroupFactory,
    ReservationPriceLineFactory,
    ReservationUnitFactory,
    ReservationUnitPricingGroupFactory,
    SalesItemFactory,
    UnitFactory,
    UnitGroupFactory,
    UserFactory,
)

from .helpers import SCHEDULE_PRICING_GROUPS_MUTATION

if TYPE_CHECKING:
    from tilavarauspalvelu.models import ReservationUnit, UnitGroup

    from tests.helpers import GraphQLClient

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


# ── Helpers ──


def create_reservation_unit() -> ReservationUnit:
    """A reservation unit that uses its own pricing group from 2021 and is paid on site."""
    return ReservationUnitFactory.create_paid_on_site(unit=UnitFactory.create())


def create_shared_group(unit_group: UnitGroup) -> PricingGroup:
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=pricing_group, price_option=None, valid_from=datetime.date(2021, 1, 1))
    return pricing_group


def scheduled(pricing_group: PricingGroup, begins: datetime.date) -> dict:
    return {"pricingGroup": pricing_group.pk, "begins": begins.isoformat()}


def schedule_rows(reservation_unit: ReservationUnit) -> list[tuple[int, datetime.date]]:
    rows = ReservationUnitPricingGroup.objects.filter(reservation_unit=reservation_unit).order_by("begins")
    return [(row.pricing_group_id, row.begins) for row in rows]


# ── Schedule ──


def test_reservation_unit__pricing_schedule__switch_to_shared_group(graphql: GraphQLClient) -> None:
    switch_date = local_date() + datetime.timedelta(days=30)
    reservation_unit = create_reservation_unit()
    own_group = reservation_unit.reservation_unit_pricing_groups.get().pricing_group
    shared_group = create_shared_group(UnitGroupFactory.create(units=[reservation_unit.unit]))
    graphql.login_with_superuser()

    input_data = {"pk": reservation_unit.pk, "scheduledPricingGroups": [scheduled(shared_group, switch_date)]}
    response = graphql(SCHEDULE_PRICING_GROUPS_MUTATION, input_data=input_data)

    assert response.has_errors is False, response
    assert schedule_rows(reservation_unit) == [
        (own_group.pk, datetime.date(2021, 1, 1)),
        (shared_group.pk, switch_date),
    ]


def test_reservation_unit__pricing_schedule__replaces_future_rows(graphql: GraphQLClient) -> None:
    today = local_date()
    reservation_unit = create_reservation_unit()
    own_group = reservation_unit.reservation_unit_pricing_groups.get().pricing_group
    unit_group = UnitGroupFactory.create(units=[reservation_unit.unit])
    group_1 = create_shared_group(unit_group)
    group_2 = create_shared_group(unit_group)
    kept_row = ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=group_1,
        begins=today + datetime.timedelta(days=10),
    )
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=group_2,
        begins=today + datetime.timedelta(days=20),
    )
    graphql.login_with_superuser()

    input_data = {
        "pk": reservation_unit.pk,
        "scheduledPricingGroups": [
            scheduled(group_1, today + datetime.timedelta(days=10)),
            scheduled(group_2, today + datetime.timedelta(days=40)),
        ],
    }
    response = graphql(SCHEDULE_PRICING_GROUPS_MUTATION, input_data=input_data)

    assert response.has_errors is False, response
    assert schedule_rows(reservation_unit) == [
        (own_group.pk, datetime.date(2021, 1, 1)),
        (group_1.pk, today + datetime.timedelta(days=10)),
        (group_2.pk, today + datetime.timedelta(days=40)),
    ]
    assert ReservationUnitPricingGroup.objects.filter(pk=kept_row.pk).exists()


def test_reservation_unit__pricing_schedule__empty_list_cancels_future_rows(graphql: GraphQLClient) -> None:
    reservation_unit = create_reservation_unit()
    own_group = reservation_unit.reservation_unit_pricing_groups.get().pricing_group
    shared_group = create_shared_group(UnitGroupFactory.create(units=[reservation_unit.unit]))
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=shared_group,
        begins=local_date() + datetime.timedelta(days=10),
    )
    graphql.login_with_superuser()

    input_data = {"pk": reservation_unit.pk, "scheduledPricingGroups": []}
    response = graphql(SCHEDULE_PRICING_GROUPS_MUTATION, input_data=input_data)

    assert response.has_errors is False, response
    assert schedule_rows(reservation_unit) == [(own_group.pk, datetime.date(2021, 1, 1))]


def test_reservation_unit__pricing_schedule__keeps_future_own_group(graphql: GraphQLClient) -> None:
    today = local_date()
    reservation_unit = create_reservation_unit()
    old_own_group = reservation_unit.reservation_unit_pricing_groups.get().pricing_group
    future_own_group = PricingGroupFactory.create(unit_group=None)
    PriceComponentFactory.create(pricing_group=future_own_group, valid_from=today + datetime.timedelta(days=10))
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=future_own_group,
        begins=today + datetime.timedelta(days=10),
    )
    graphql.login_with_superuser()

    input_data = {
        "pk": reservation_unit.pk,
        "scheduledPricingGroups": [scheduled(future_own_group, today + datetime.timedelta(days=10))],
    }
    response = graphql(SCHEDULE_PRICING_GROUPS_MUTATION, input_data=input_data)

    assert response.has_errors is False, response
    assert schedule_rows(reservation_unit) == [
        (old_own_group.pk, datetime.date(2021, 1, 1)),
        (future_own_group.pk, today + datetime.timedelta(days=10)),
    ]


def test_reservation_unit__pricing_schedule__deletes_own_group_without_rows(graphql: GraphQLClient) -> None:
    today = local_date()
    reservation_unit = create_reservation_unit()
    old_own_group = reservation_unit.reservation_unit_pricing_groups.get().pricing_group
    future_own_group = PricingGroupFactory.create(unit_group=None)
    PriceComponentFactory.create(pricing_group=future_own_group, valid_from=today + datetime.timedelta(days=10))
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=future_own_group,
        begins=today + datetime.timedelta(days=10),
    )
    graphql.login_with_superuser()

    input_data = {"pk": reservation_unit.pk, "scheduledPricingGroups": []}
    response = graphql(SCHEDULE_PRICING_GROUPS_MUTATION, input_data=input_data)

    assert response.has_errors is False, response
    assert schedule_rows(reservation_unit) == [(old_own_group.pk, datetime.date(2021, 1, 1))]
    assert not PricingGroup.objects.filter(pk=future_own_group.pk).exists()


def test_reservation_unit__pricing_schedule__keeps_own_group_with_price_lines(graphql: GraphQLClient) -> None:
    today = local_date()
    reservation_unit = create_reservation_unit()
    own_group = reservation_unit.reservation_unit_pricing_groups.get().pricing_group
    future_own_group = PricingGroupFactory.create(unit_group=None)
    component = PriceComponentFactory.create(
        pricing_group=future_own_group,
        valid_from=today + datetime.timedelta(days=10),
    )
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=future_own_group,
        begins=today + datetime.timedelta(days=10),
    )
    price_line = ReservationPriceLineFactory.create(price_component=component)
    graphql.login_with_superuser()

    input_data = {"pk": reservation_unit.pk, "scheduledPricingGroups": []}
    response = graphql(SCHEDULE_PRICING_GROUPS_MUTATION, input_data=input_data)

    assert response.has_errors is False, response
    assert schedule_rows(reservation_unit) == [(own_group.pk, datetime.date(2021, 1, 1))]
    assert PricingGroup.objects.filter(pk=future_own_group.pk).exists()
    price_line.refresh_from_db()
    assert price_line.price_component == component


# ── Validation ──


def test_reservation_unit__pricing_schedule__begins_today(graphql: GraphQLClient) -> None:
    today = local_date()
    reservation_unit = create_reservation_unit()
    shared_group = create_shared_group(UnitGroupFactory.create(units=[reservation_unit.unit]))
    graphql.login_with_superuser()

    input_data = {"pk": reservation_unit.pk, "scheduledPricingGroups": [scheduled(shared_group, today)]}
    saved_rows = schedule_rows(reservation_unit)
    response = graphql(SCHEDULE_PRICING_GROUPS_MUTATION, input_data=input_data)

    assert response.field_error_messages() == [f"Pricing group must begin after today, not on {today.isoformat()}."]
    assert response.field_error_codes() == [error_codes.RESERVATION_UNIT_PRICING_GROUP_BEGINS_NOT_IN_FUTURE]
    assert schedule_rows(reservation_unit) == saved_rows


def test_reservation_unit__pricing_schedule__same_begin_date_twice(graphql: GraphQLClient) -> None:
    switch_date = local_date() + datetime.timedelta(days=30)
    reservation_unit = create_reservation_unit()
    unit_group = UnitGroupFactory.create(units=[reservation_unit.unit])
    group_1 = create_shared_group(unit_group)
    group_2 = create_shared_group(unit_group)
    graphql.login_with_superuser()

    input_data = {
        "pk": reservation_unit.pk,
        "scheduledPricingGroups": [scheduled(group_1, switch_date), scheduled(group_2, switch_date)],
    }
    saved_rows = schedule_rows(reservation_unit)
    response = graphql(SCHEDULE_PRICING_GROUPS_MUTATION, input_data=input_data)

    assert response.field_error_messages() == [f"Two pricing groups begin on {switch_date.isoformat()}."]
    assert response.field_error_codes() == [error_codes.RESERVATION_UNIT_PRICING_GROUP_BEGINS_TWICE]
    assert schedule_rows(reservation_unit) == saved_rows


def test_reservation_unit__pricing_schedule__unit_group_without_the_unit(graphql: GraphQLClient) -> None:
    reservation_unit = create_reservation_unit()
    shared_group = create_shared_group(UnitGroupFactory.create(units=[UnitFactory.create()]))
    graphql.login_with_superuser()

    input_data = {
        "pk": reservation_unit.pk,
        "scheduledPricingGroups": [scheduled(shared_group, local_date() + datetime.timedelta(days=30))],
    }
    saved_rows = schedule_rows(reservation_unit)
    response = graphql(SCHEDULE_PRICING_GROUPS_MUTATION, input_data=input_data)

    assert response.field_error_messages() == [
        (
            f"Reservation unit cannot use pricing group {shared_group.pk}. "
            f"The pricing group must be shared with the unit of the reservation unit, or be its own pricing group."
        )
    ]
    assert response.field_error_codes() == [error_codes.RESERVATION_UNIT_CANNOT_USE_PRICING_GROUP]
    assert schedule_rows(reservation_unit) == saved_rows


def test_reservation_unit__pricing_schedule__pricing_group_not_found(graphql: GraphQLClient) -> None:
    reservation_unit = create_reservation_unit()
    missing_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create(units=[reservation_unit.unit]))
    missing_pk = missing_group.pk
    missing_group.delete()
    graphql.login_with_superuser()

    input_data = {
        "pk": reservation_unit.pk,
        "scheduledPricingGroups": [{"pricingGroup": missing_pk, "begins": "2099-01-01"}],
    }
    saved_rows = schedule_rows(reservation_unit)
    response = graphql(SCHEDULE_PRICING_GROUPS_MUTATION, input_data=input_data)

    assert response.field_error_messages("scheduledPricingGroups.0.pricingGroup") == [
        f'Invalid pk "{missing_pk}" - object does not exist.'
    ]
    assert schedule_rows(reservation_unit) == saved_rows


def test_reservation_unit__pricing_schedule__query_count(graphql: GraphQLClient) -> None:
    today = local_date()
    reservation_unit = create_reservation_unit()
    unit_group = UnitGroupFactory.create(units=[reservation_unit.unit])
    shared_groups = [create_shared_group(unit_group) for _ in range(3)]
    graphql.login_with_superuser()

    input_data = {
        "pk": reservation_unit.pk,
        "scheduledPricingGroups": [
            scheduled(shared_group, today + datetime.timedelta(days=30 * (index + 1)))
            for index, shared_group in enumerate(shared_groups)
        ],
    }
    response = graphql(SCHEDULE_PRICING_GROUPS_MUTATION, input_data=input_data)

    assert response.has_errors is False, response
    response.assert_query_count(14)


def test_reservation_unit__pricing_schedule__own_group_of_other_reservation_unit(graphql: GraphQLClient) -> None:
    reservation_unit = create_reservation_unit()
    other_reservation_unit = create_reservation_unit()
    other_own_group = other_reservation_unit.reservation_unit_pricing_groups.get().pricing_group
    graphql.login_with_superuser()

    input_data = {
        "pk": reservation_unit.pk,
        "scheduledPricingGroups": [scheduled(other_own_group, local_date() + datetime.timedelta(days=30))],
    }
    saved_rows = schedule_rows(reservation_unit)
    response = graphql(SCHEDULE_PRICING_GROUPS_MUTATION, input_data=input_data)

    assert response.field_error_codes() == [error_codes.RESERVATION_UNIT_CANNOT_USE_PRICING_GROUP]
    assert schedule_rows(reservation_unit) == saved_rows


def test_reservation_unit__pricing_schedule__group_has_no_prices_on_begin_date(graphql: GraphQLClient) -> None:
    switch_date = local_date() + datetime.timedelta(days=30)
    reservation_unit = create_reservation_unit()
    shared_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create(units=[reservation_unit.unit]))
    PriceComponentFactory.create(pricing_group=shared_group, valid_from=switch_date + datetime.timedelta(days=1))
    graphql.login_with_superuser()

    input_data = {"pk": reservation_unit.pk, "scheduledPricingGroups": [scheduled(shared_group, switch_date)]}
    saved_rows = schedule_rows(reservation_unit)
    response = graphql(SCHEDULE_PRICING_GROUPS_MUTATION, input_data=input_data)

    assert response.field_error_messages() == [
        (
            f"A reservation unit uses the pricing group from {switch_date.isoformat()}, "
            f"but its prices begin on {(switch_date + datetime.timedelta(days=1)).isoformat()}."
        )
    ]
    assert response.field_error_codes() == [error_codes.PRICING_GROUP_BEGINS_BEFORE_COMPONENTS]
    assert schedule_rows(reservation_unit) == saved_rows


def test_reservation_unit__pricing_schedule__online_payment_needs_sales_items(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_paid_in_webshop(unit=UnitFactory.create(), name="Sauna")
    shared_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create(units=[reservation_unit.unit]))
    component = PriceComponentFactory.create(
        pricing_group=shared_group,
        valid_from=datetime.date(2021, 1, 1),
        sales_item=None,
    )
    graphql.login_with_superuser()

    input_data = {
        "pk": reservation_unit.pk,
        "scheduledPricingGroups": [scheduled(shared_group, local_date() + datetime.timedelta(days=30))],
    }
    saved_rows = schedule_rows(reservation_unit)
    response = graphql(SCHEDULE_PRICING_GROUPS_MUTATION, input_data=input_data)

    assert response.field_error_messages() == [
        (
            "Paid prices need a sales item, because these reservation units are paid online: Sauna. "
            f"Price components: {component.pk} from 2021-01-01."
        )
    ]
    assert response.field_error_codes() == [error_codes.PRICE_COMPONENT_SALES_ITEM_MISSING]
    assert schedule_rows(reservation_unit) == saved_rows


def test_reservation_unit__pricing_schedule__past_component_needs_no_sales_item(graphql: GraphQLClient) -> None:
    today = local_date()
    reservation_unit = ReservationUnitFactory.create_paid_in_webshop(unit=UnitFactory.create())
    shared_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create(units=[reservation_unit.unit]))
    PriceComponentFactory.create(
        pricing_group=shared_group,
        valid_from=datetime.date(2021, 1, 1),
        valid_until=today,
        sales_item=None,
    )
    PriceComponentFactory.create(pricing_group=shared_group, valid_from=today, sales_item=SalesItemFactory.create())
    graphql.login_with_superuser()

    switch_date = today + datetime.timedelta(days=30)
    input_data = {"pk": reservation_unit.pk, "scheduledPricingGroups": [scheduled(shared_group, switch_date)]}
    saved_rows = schedule_rows(reservation_unit)
    response = graphql(SCHEDULE_PRICING_GROUPS_MUTATION, input_data=input_data)

    assert response.has_errors is False, response
    assert schedule_rows(reservation_unit) == [*saved_rows, (shared_group.pk, switch_date)]


def test_reservation_unit__pricing_schedule__component_that_ends_before_begin_needs_no_sales_item(
    graphql: GraphQLClient,
) -> None:
    today = local_date()
    reservation_unit = ReservationUnitFactory.create_paid_in_webshop(unit=UnitFactory.create())
    shared_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create(units=[reservation_unit.unit]))
    component_end = today + datetime.timedelta(days=10)
    PriceComponentFactory.create(
        pricing_group=shared_group,
        valid_from=datetime.date(2021, 1, 1),
        valid_until=component_end,
        sales_item=None,
    )
    PriceComponentFactory.create(
        pricing_group=shared_group,
        valid_from=component_end,
        sales_item=SalesItemFactory.create(),
    )
    graphql.login_with_superuser()

    switch_date = today + datetime.timedelta(days=30)
    input_data = {"pk": reservation_unit.pk, "scheduledPricingGroups": [scheduled(shared_group, switch_date)]}
    saved_rows = schedule_rows(reservation_unit)
    response = graphql(SCHEDULE_PRICING_GROUPS_MUTATION, input_data=input_data)

    assert response.has_errors is False, response
    assert schedule_rows(reservation_unit) == [*saved_rows, (shared_group.pk, switch_date)]


def test_reservation_unit__pricing_schedule__on_site_payment_needs_no_sales_items(graphql: GraphQLClient) -> None:
    reservation_unit = create_reservation_unit()
    assert reservation_unit.payment_type == PaymentType.ON_SITE
    shared_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create(units=[reservation_unit.unit]))
    PriceComponentFactory.create(pricing_group=shared_group, valid_from=datetime.date(2021, 1, 1), sales_item=None)
    graphql.login_with_superuser()

    switch_date = local_date() + datetime.timedelta(days=30)
    input_data = {
        "pk": reservation_unit.pk,
        "scheduledPricingGroups": [scheduled(shared_group, switch_date)],
    }
    saved_rows = schedule_rows(reservation_unit)
    response = graphql(SCHEDULE_PRICING_GROUPS_MUTATION, input_data=input_data)

    assert response.has_errors is False, response
    assert schedule_rows(reservation_unit) == [*saved_rows, (shared_group.pk, switch_date)]


def test_reservation_unit__pricing_schedule__switch_during_round_removes_option(graphql: GraphQLClient) -> None:
    today = local_date()
    unit = UnitFactory.create()
    unit_group = UnitGroupFactory.create(units=[unit])
    adults = PriceOptionFactory.create(unit_group=unit_group, name="Adults")
    kids = PriceOptionFactory.create(unit_group=unit_group, name="Kids")

    group_for_adults = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=group_for_adults, price_option=adults, valid_from=today)
    group_for_kids = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=group_for_kids, price_option=kids, valid_from=today)

    reservation_unit = ReservationUnitFactory.create(unit=unit, payment_type=PaymentType.ON_SITE)
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=group_for_adults,
        begins=today,
    )
    ApplicationRoundFactory.create(
        name="Kesä",
        reservation_units=[reservation_unit],
        reservation_period_begin_date=today + datetime.timedelta(days=30),
        reservation_period_end_date=today + datetime.timedelta(days=90),
    )
    graphql.login_with_superuser()

    switch_date = today + datetime.timedelta(days=60)
    input_data = {"pk": reservation_unit.pk, "scheduledPricingGroups": [scheduled(group_for_kids, switch_date)]}
    response = graphql(SCHEDULE_PRICING_GROUPS_MUTATION, input_data=input_data)

    assert response.field_error_codes() == [
        error_codes.APPLICATION_ROUND_PRICE_OPTIONS_INCONSISTENT,
        error_codes.APPLICATION_ROUND_PRICE_OPTIONS_REMOVED,
    ]
    assert schedule_rows(reservation_unit) == [(group_for_adults.pk, today)]


# ── Permissions ──


def test_reservation_unit__pricing_schedule__anonymous_user(graphql: GraphQLClient) -> None:
    reservation_unit = create_reservation_unit()
    shared_group = create_shared_group(UnitGroupFactory.create(units=[reservation_unit.unit]))

    input_data = {
        "pk": reservation_unit.pk,
        "scheduledPricingGroups": [scheduled(shared_group, local_date() + datetime.timedelta(days=30))],
    }
    saved_rows = schedule_rows(reservation_unit)
    response = graphql(SCHEDULE_PRICING_GROUPS_MUTATION, input_data=input_data)

    assert response.error_message() == "No permission to update."
    assert schedule_rows(reservation_unit) == saved_rows


def test_reservation_unit__pricing_schedule__unit_admin(graphql: GraphQLClient) -> None:
    reservation_unit = create_reservation_unit()
    shared_group = create_shared_group(UnitGroupFactory.create(units=[reservation_unit.unit]))
    user = UserFactory.create_with_unit_role(units=[reservation_unit.unit], role=UserRoleChoice.ADMIN)
    graphql.force_login(user)

    switch_date = local_date() + datetime.timedelta(days=30)
    input_data = {
        "pk": reservation_unit.pk,
        "scheduledPricingGroups": [scheduled(shared_group, switch_date)],
    }
    saved_rows = schedule_rows(reservation_unit)
    response = graphql(SCHEDULE_PRICING_GROUPS_MUTATION, input_data=input_data)

    assert response.has_errors is False, response
    assert schedule_rows(reservation_unit) == [*saved_rows, (shared_group.pk, switch_date)]


def test_reservation_unit__pricing_schedule__other_unit_admin(graphql: GraphQLClient) -> None:
    reservation_unit = create_reservation_unit()
    shared_group = create_shared_group(UnitGroupFactory.create(units=[reservation_unit.unit]))
    user = UserFactory.create_with_unit_role(units=[UnitFactory.create()], role=UserRoleChoice.ADMIN)
    graphql.force_login(user)

    input_data = {
        "pk": reservation_unit.pk,
        "scheduledPricingGroups": [scheduled(shared_group, local_date() + datetime.timedelta(days=30))],
    }
    saved_rows = schedule_rows(reservation_unit)
    response = graphql(SCHEDULE_PRICING_GROUPS_MUTATION, input_data=input_data)

    assert response.error_message() == "No permission to update."
    assert schedule_rows(reservation_unit) == saved_rows


def test_reservation_unit__pricing_schedule__unit_group_admin(graphql: GraphQLClient) -> None:
    reservation_unit = create_reservation_unit()
    unit_group = UnitGroupFactory.create(units=[reservation_unit.unit])
    shared_group = create_shared_group(unit_group)
    user = UserFactory.create_with_unit_role(unit_groups=[unit_group], role=UserRoleChoice.ADMIN)
    graphql.force_login(user)

    switch_date = local_date() + datetime.timedelta(days=30)
    input_data = {"pk": reservation_unit.pk, "scheduledPricingGroups": [scheduled(shared_group, switch_date)]}
    saved_rows = schedule_rows(reservation_unit)
    response = graphql(SCHEDULE_PRICING_GROUPS_MUTATION, input_data=input_data)

    assert response.has_errors is False, response
    assert schedule_rows(reservation_unit) == [*saved_rows, (shared_group.pk, switch_date)]


def test_reservation_unit__pricing_schedule__general_admin(graphql: GraphQLClient) -> None:
    reservation_unit = create_reservation_unit()
    shared_group = create_shared_group(UnitGroupFactory.create(units=[reservation_unit.unit]))
    user = UserFactory.create_with_general_role(role=UserRoleChoice.ADMIN)
    graphql.force_login(user)

    switch_date = local_date() + datetime.timedelta(days=30)
    input_data = {"pk": reservation_unit.pk, "scheduledPricingGroups": [scheduled(shared_group, switch_date)]}
    saved_rows = schedule_rows(reservation_unit)
    response = graphql(SCHEDULE_PRICING_GROUPS_MUTATION, input_data=input_data)

    assert response.has_errors is False, response
    assert schedule_rows(reservation_unit) == [*saved_rows, (shared_group.pk, switch_date)]
