import datetime
from typing import TYPE_CHECKING

import pytest
from graphql_relay import to_global_id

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

from .helpers import reservation_unit_query

if TYPE_CHECKING:
    from tests.helpers import GraphQLClient

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


# ── Pricing groups ──


def test_reservation_unit__query__pricing_groups_exclude_past_rows(graphql: GraphQLClient) -> None:
    today = local_date()
    reservation_unit = ReservationUnitFactory.create()

    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        begins=today - datetime.timedelta(days=20),
    )
    active = ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        begins=today - datetime.timedelta(days=10),
    )
    future = ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        begins=today + datetime.timedelta(days=10),
    )

    fields = "reservationUnitPricingGroups { begins pricingGroup { pk } }"
    query = reservation_unit_query(fields=fields, id=to_global_id("ReservationUnitNode", reservation_unit.pk))
    graphql.login_with_superuser()
    response = graphql(query)

    assert response.has_errors is False, response
    assert response.first_query_object == {
        "reservationUnitPricingGroups": [
            {"begins": active.begins.isoformat(), "pricingGroup": {"pk": active.pricing_group.pk}},
            {"begins": future.begins.isoformat(), "pricingGroup": {"pk": future.pricing_group.pk}},
        ],
    }


def test_reservation_unit__query__only_future_pricing_group(graphql: GraphQLClient) -> None:
    today = local_date()
    reservation_unit = ReservationUnitFactory.create()
    future = ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        begins=today + datetime.timedelta(days=10),
    )

    fields = "reservationUnitPricingGroups { begins }"
    query = reservation_unit_query(fields=fields, id=to_global_id("ReservationUnitNode", reservation_unit.pk))
    response = graphql(query)

    assert response.has_errors is False, response
    assert response.first_query_object == {"reservationUnitPricingGroups": [{"begins": future.begins.isoformat()}]}


def test_reservation_unit__query__unit_admin_sees_shared_pricing_group(graphql: GraphQLClient) -> None:
    unit = UnitFactory.create()
    reservation_unit = ReservationUnitFactory.create(unit=unit)
    pricing_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create(units=[unit]))
    row = ReservationUnitPricingGroupFactory.create(reservation_unit=reservation_unit, pricing_group=pricing_group)
    user = UserFactory.create_with_unit_role(units=[unit], role=UserRoleChoice.ADMIN)
    graphql.force_login(user)

    fields = "reservationUnitPricingGroups { begins pricingGroup { pk } }"
    query = reservation_unit_query(fields=fields, id=to_global_id("ReservationUnitNode", reservation_unit.pk))
    response = graphql(query)

    assert response.has_errors is False, response
    assert response.first_query_object == {
        "reservationUnitPricingGroups": [{"begins": row.begins.isoformat(), "pricingGroup": {"pk": pricing_group.pk}}],
    }


def test_reservation_unit__query__shared_pricing_group_permissions_do_not_query_per_row(
    graphql: GraphQLClient,
) -> None:
    today = local_date()
    unit = UnitFactory.create()
    reservation_unit = ReservationUnitFactory.create(unit=unit)
    unit_group = UnitGroupFactory.create(units=[unit])
    for days in [10, 20, 30]:
        ReservationUnitPricingGroupFactory.create(
            reservation_unit=reservation_unit,
            pricing_group=PricingGroupFactory.create(unit_group=unit_group),
            begins=today + datetime.timedelta(days=days),
        )
    user = UserFactory.create_with_unit_role(units=[unit], role=UserRoleChoice.ADMIN)
    graphql.force_login(user)

    fields = "reservationUnitPricingGroups { pricingGroup { pk } }"
    query = reservation_unit_query(fields=fields, id=to_global_id("ReservationUnitNode", reservation_unit.pk))
    response = graphql(query)

    assert response.has_errors is False, response
    assert len(response.first_query_object["reservationUnitPricingGroups"]) == 3
    response.assert_query_count(9)


def test_reservation_unit__query__own_pricing_group_permissions_do_not_query_per_row(
    graphql: GraphQLClient,
) -> None:
    today = local_date()
    unit = UnitFactory.create()
    reservation_unit = ReservationUnitFactory.create(unit=unit)
    for days in [10, 20, 30]:
        ReservationUnitPricingGroupFactory.create(
            reservation_unit=reservation_unit,
            pricing_group=PricingGroupFactory.create(unit_group=None),
            begins=today + datetime.timedelta(days=days),
        )
    user = UserFactory.create_with_unit_role(units=[unit], role=UserRoleChoice.ADMIN)
    graphql.force_login(user)

    fields = "reservationUnitPricingGroups { pricingGroup { pk } }"
    query = reservation_unit_query(fields=fields, id=to_global_id("ReservationUnitNode", reservation_unit.pk))
    response = graphql(query)

    assert response.has_errors is False, response
    assert len(response.first_query_object["reservationUnitPricingGroups"]) == 3
    response.assert_query_count(8)


def test_reservation_unit__query__anonymous_user_cannot_see_pricing_group(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create()
    ReservationUnitPricingGroupFactory.create(reservation_unit=reservation_unit)

    fields = "reservationUnitPricingGroups { pricingGroup { pk } }"
    query = reservation_unit_query(fields=fields, id=to_global_id("ReservationUnitNode", reservation_unit.pk))
    response = graphql(query)

    assert response.error_message() == "No permission to access node."
