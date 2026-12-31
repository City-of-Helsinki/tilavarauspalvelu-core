import datetime
from typing import TYPE_CHECKING

import pytest

from tilavarauspalvelu.enums import UserRoleChoice
from utils.date_utils import local_date

from tests.factories import (
    PricingGroupFactory,
    ReservationUnitFactory,
    ReservationUnitPricingGroupFactory,
    UnitFactory,
    UnitGroupFactory,
    UserFactory,
)

from .helpers import pricing_groups_query

if TYPE_CHECKING:
    from tests.helpers import GraphQLClient

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


# ── Visibility ──


def test_pricing_groups__superuser_sees_only_shared_groups(graphql: GraphQLClient) -> None:
    shared_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create())
    PricingGroupFactory.create(unit_group=None)
    graphql.login_with_superuser()

    response = graphql(pricing_groups_query(fields="pk"))

    assert response.has_errors is False, response
    assert response.edges == [{"node": {"pk": shared_group.pk}}]


def test_pricing_groups__unit_group_admin_sees_groups_of_own_unit_group(graphql: GraphQLClient) -> None:
    unit_group = UnitGroupFactory.create()
    own_group = PricingGroupFactory.create(unit_group=unit_group)
    PricingGroupFactory.create(unit_group=UnitGroupFactory.create())
    user = UserFactory.create_with_unit_role(unit_groups=[unit_group], role=UserRoleChoice.ADMIN)
    graphql.force_login(user)

    response = graphql(pricing_groups_query(fields="pk"))

    assert response.has_errors is False, response
    assert response.edges == [{"node": {"pk": own_group.pk}}]


def test_pricing_groups__unit_group_viewer_sees_nothing(graphql: GraphQLClient) -> None:
    unit_group = UnitGroupFactory.create()
    PricingGroupFactory.create(unit_group=unit_group)
    user = UserFactory.create_with_unit_role(unit_groups=[unit_group], role=UserRoleChoice.VIEWER)
    graphql.force_login(user)

    response = graphql(pricing_groups_query(fields="pk"))

    assert response.has_errors is False, response
    assert response.edges == []


def test_pricing_groups__general_admin_sees_every_shared_group(graphql: GraphQLClient) -> None:
    group_1 = PricingGroupFactory.create(unit_group=UnitGroupFactory.create())
    group_2 = PricingGroupFactory.create(unit_group=UnitGroupFactory.create())
    user = UserFactory.create_with_general_role(role=UserRoleChoice.ADMIN)
    graphql.force_login(user)

    response = graphql(pricing_groups_query(fields="pk"))

    assert response.has_errors is False, response
    assert response.edges == [{"node": {"pk": group_1.pk}}, {"node": {"pk": group_2.pk}}]


def test_pricing_groups__anonymous_user_sees_nothing(graphql: GraphQLClient) -> None:
    PricingGroupFactory.create(unit_group=UnitGroupFactory.create())

    response = graphql(pricing_groups_query(fields="pk"))

    assert response.has_errors is False, response
    assert response.edges == []


# ── Reservation unit filter ──


def test_pricing_groups__reservation_unit__groups_whose_unit_group_has_its_unit(graphql: GraphQLClient) -> None:
    unit = UnitFactory.create()
    reservation_unit = ReservationUnitFactory.create(unit=unit)
    usable_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create(units=[unit]))
    PricingGroupFactory.create(unit_group=UnitGroupFactory.create(units=[UnitFactory.create()]))
    graphql.login_with_superuser()

    response = graphql(pricing_groups_query(fields="pk", reservation_unit=reservation_unit.pk))

    assert response.has_errors is False, response
    assert response.edges == [{"node": {"pk": usable_group.pk}}]


def test_pricing_groups__reservation_unit__unit_admin_sees_usable_groups(graphql: GraphQLClient) -> None:
    unit = UnitFactory.create()
    reservation_unit = ReservationUnitFactory.create(unit=unit)
    usable_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create(units=[unit]))
    user = UserFactory.create_with_unit_role(units=[unit], role=UserRoleChoice.ADMIN)
    graphql.force_login(user)

    response = graphql(pricing_groups_query(fields="pk", reservation_unit=reservation_unit.pk))

    assert response.has_errors is False, response
    assert response.edges == [{"node": {"pk": usable_group.pk}}]


def test_pricing_groups__reservation_unit__general_admin_sees_usable_groups(graphql: GraphQLClient) -> None:
    unit = UnitFactory.create()
    reservation_unit = ReservationUnitFactory.create(unit=unit)
    usable_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create(units=[unit]))
    PricingGroupFactory.create(unit_group=UnitGroupFactory.create(units=[UnitFactory.create()]))
    user = UserFactory.create_with_general_role(role=UserRoleChoice.ADMIN)
    graphql.force_login(user)

    response = graphql(pricing_groups_query(fields="pk", reservation_unit=reservation_unit.pk))

    assert response.has_errors is False, response
    assert response.edges == [{"node": {"pk": usable_group.pk}}]


def test_pricing_groups__reservation_unit__admin_of_other_unit_sees_nothing(graphql: GraphQLClient) -> None:
    unit = UnitFactory.create()
    reservation_unit = ReservationUnitFactory.create(unit=unit)
    PricingGroupFactory.create(unit_group=UnitGroupFactory.create(units=[unit]))
    user = UserFactory.create_with_unit_role(units=[UnitFactory.create()], role=UserRoleChoice.ADMIN)
    graphql.force_login(user)

    response = graphql(pricing_groups_query(fields="pk", reservation_unit=reservation_unit.pk))

    assert response.has_errors is False, response
    assert response.edges == []


def test_pricing_groups__unit_admin_without_reservation_unit_filter_sees_nothing(graphql: GraphQLClient) -> None:
    unit = UnitFactory.create()
    PricingGroupFactory.create(unit_group=UnitGroupFactory.create(units=[unit]))
    user = UserFactory.create_with_unit_role(units=[unit], role=UserRoleChoice.ADMIN)
    graphql.force_login(user)

    response = graphql(pricing_groups_query(fields="pk"))

    assert response.has_errors is False, response
    assert response.edges == []


# ── In use ──


def test_pricing_groups__is_in_use(graphql: GraphQLClient) -> None:
    today = local_date()
    unit_group = UnitGroupFactory.create()

    active_group = PricingGroupFactory.create(unit_group=unit_group)
    ReservationUnitPricingGroupFactory.create(pricing_group=active_group, begins=today)

    future_group = PricingGroupFactory.create(unit_group=unit_group)
    ReservationUnitPricingGroupFactory.create(pricing_group=future_group, begins=today + datetime.timedelta(days=5))

    past_group = PricingGroupFactory.create(unit_group=unit_group)
    past_row = ReservationUnitPricingGroupFactory.create(
        pricing_group=past_group,
        begins=today - datetime.timedelta(days=10),
    )
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=past_row.reservation_unit,
        pricing_group=active_group,
        begins=today - datetime.timedelta(days=5),
    )

    unused_group = PricingGroupFactory.create(unit_group=unit_group)
    graphql.login_with_superuser()

    response = graphql(pricing_groups_query(fields="pk isInUse"))

    assert response.has_errors is False, response
    assert response.edges == [
        {"node": {"pk": active_group.pk, "isInUse": True}},
        {"node": {"pk": future_group.pk, "isInUse": True}},
        {"node": {"pk": past_group.pk, "isInUse": False}},
        {"node": {"pk": unused_group.pk, "isInUse": False}},
    ]
