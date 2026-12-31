import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
from graphql_relay import to_global_id

from tilavarauspalvelu.enums import PriceComponentKind, PriceUnit, UserRoleChoice
from utils.date_utils import local_date

from tests.factories import (
    PriceComponentFactory,
    PriceOptionFactory,
    PricingGroupFactory,
    ReservationUnitFactory,
    ReservationUnitPricingGroupFactory,
    UnitFactory,
    UnitGroupFactory,
    UserFactory,
)

from .helpers import pricing_group_query

if TYPE_CHECKING:
    from tests.helpers import GraphQLClient

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


# ── Pricing group ──


def test_pricing_group__query__components_and_options(graphql: GraphQLClient) -> None:
    unit_group = UnitGroupFactory.create()
    pricing_group = PricingGroupFactory.create(unit_group=unit_group, name="Sports 1")
    option = PriceOptionFactory.create(unit_group=unit_group, name="Adults")
    component = PriceComponentFactory.create(
        pricing_group=pricing_group,
        price_option=option,
        valid_from=datetime.date(2026, 1, 1),
        amount=Decimal("12.50"),
        price_unit=PriceUnit.PER_HOUR,
    )

    fields = """
        pk
        nameFi
        components {
            pk
            validFrom
            validUntil
            amount
            priceUnit
            priceOption { pk nameFi }
            taxLevel { pk currentPercentage }
        }
    """
    query = pricing_group_query(fields=fields, id=to_global_id("PricingGroupNode", pricing_group.pk))
    graphql.login_with_superuser()
    response = graphql(query)

    assert response.has_errors is False, response
    assert response.first_query_object == {
        "pk": pricing_group.pk,
        "nameFi": "Sports 1",
        "components": [
            {
                "pk": component.pk,
                "validFrom": "2026-01-01",
                "validUntil": None,
                "amount": "12.50",
                "priceUnit": PriceUnit.PER_HOUR,
                "priceOption": {"pk": option.pk, "nameFi": "Adults"},
                "taxLevel": {"pk": component.tax_level.pk, "currentPercentage": "25.50"},
            },
        ],
    }


def test_pricing_group__query__total_duration_condition(graphql: GraphQLClient) -> None:
    pricing_group = PricingGroupFactory.create()
    base = PriceComponentFactory.create(pricing_group=pricing_group, valid_from=datetime.date(2026, 1, 1))
    surcharge = PriceComponentFactory.create(
        pricing_group=pricing_group,
        kind=PriceComponentKind.SURCHARGE,
        valid_from=datetime.date(2026, 1, 1),
        price_unit=PriceUnit.FIXED,
        min_total_duration=datetime.timedelta(hours=6),
        max_total_duration=datetime.timedelta(hours=8),
    )

    fields = """
        components {
            pk
            minTotalDuration
            maxTotalDuration
        }
    """
    query = pricing_group_query(fields=fields, id=to_global_id("PricingGroupNode", pricing_group.pk))
    graphql.login_with_superuser()
    response = graphql(query)

    assert response.has_errors is False, response
    assert response.first_query_object == {
        "components": [
            {"pk": base.pk, "minTotalDuration": None, "maxTotalDuration": None},
            {"pk": surcharge.pk, "minTotalDuration": 21600, "maxTotalDuration": 28800},
        ],
    }


# ── Permissions ──


def test_pricing_group__query__unit_group_admin_sees_group_of_own_unit_group(graphql: GraphQLClient) -> None:
    unit_group = UnitGroupFactory.create()
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    user = UserFactory.create_with_unit_role(unit_groups=[unit_group], role=UserRoleChoice.ADMIN)
    graphql.force_login(user)

    query = pricing_group_query(fields="pk", id=to_global_id("PricingGroupNode", pricing_group.pk))
    response = graphql(query)

    assert response.has_errors is False, response
    assert response.first_query_object == {"pk": pricing_group.pk}


def test_pricing_group__query__unit_admin_sees_group_of_unit_group_of_unit(graphql: GraphQLClient) -> None:
    unit = UnitFactory.create()
    pricing_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create(units=[unit]))
    user = UserFactory.create_with_unit_role(units=[unit], role=UserRoleChoice.ADMIN)
    graphql.force_login(user)

    query = pricing_group_query(fields="pk", id=to_global_id("PricingGroupNode", pricing_group.pk))
    response = graphql(query)

    assert response.has_errors is False, response
    assert response.first_query_object == {"pk": pricing_group.pk}


def test_pricing_group__query__unit_admin_through_other_unit_group_sees_group(graphql: GraphQLClient) -> None:
    unit = UnitFactory.create()
    pricing_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create(units=[unit]))
    other_unit_group = UnitGroupFactory.create(units=[unit])
    user = UserFactory.create_with_unit_role(unit_groups=[other_unit_group], role=UserRoleChoice.ADMIN)
    graphql.force_login(user)

    query = pricing_group_query(fields="pk", id=to_global_id("PricingGroupNode", pricing_group.pk))
    response = graphql(query)

    assert response.has_errors is False, response
    assert response.first_query_object == {"pk": pricing_group.pk}


def test_pricing_group__query__unit_admin_is_denied_group_used_outside_unit_group(graphql: GraphQLClient) -> None:
    unit = UnitFactory.create()
    pricing_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create(units=[UnitFactory.create()]))
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=ReservationUnitFactory.create(unit=unit),
        pricing_group=pricing_group,
        begins=local_date() + datetime.timedelta(days=10),
    )
    user = UserFactory.create_with_unit_role(units=[unit], role=UserRoleChoice.ADMIN)
    graphql.force_login(user)

    query = pricing_group_query(fields="pk", id=to_global_id("PricingGroupNode", pricing_group.pk))
    response = graphql(query)

    assert response.error_message() == "No permission to access node."


def test_pricing_group__query__admin_of_unit_outside_unit_group_is_denied(graphql: GraphQLClient) -> None:
    pricing_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create(units=[UnitFactory.create()]))
    user = UserFactory.create_with_unit_role(units=[UnitFactory.create()], role=UserRoleChoice.ADMIN)
    graphql.force_login(user)

    query = pricing_group_query(fields="pk", id=to_global_id("PricingGroupNode", pricing_group.pk))
    response = graphql(query)

    assert response.error_message() == "No permission to access node."


def test_pricing_group__query__unit_viewer_is_denied(graphql: GraphQLClient) -> None:
    unit = UnitFactory.create()
    pricing_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create(units=[unit]))
    user = UserFactory.create_with_unit_role(units=[unit], role=UserRoleChoice.VIEWER)
    graphql.force_login(user)

    query = pricing_group_query(fields="pk", id=to_global_id("PricingGroupNode", pricing_group.pk))
    response = graphql(query)

    assert response.error_message() == "No permission to access node."


def test_pricing_group__query__anonymous_user_is_denied(graphql: GraphQLClient) -> None:
    pricing_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create())

    query = pricing_group_query(fields="pk", id=to_global_id("PricingGroupNode", pricing_group.pk))
    response = graphql(query)

    assert response.error_message() == "No permission to access node."


def test_pricing_group__query__unit_admin_sees_own_group_of_reservation_unit(graphql: GraphQLClient) -> None:
    unit = UnitFactory.create()
    reservation_unit = ReservationUnitFactory.create(unit=unit)
    row = ReservationUnitPricingGroupFactory.create(reservation_unit=reservation_unit)
    user = UserFactory.create_with_unit_role(units=[unit], role=UserRoleChoice.ADMIN)
    graphql.force_login(user)

    query = pricing_group_query(fields="pk", id=to_global_id("PricingGroupNode", row.pricing_group.pk))
    response = graphql(query)

    assert response.has_errors is False, response
    assert response.first_query_object == {"pk": row.pricing_group.pk}


def test_pricing_group__query__admin_of_other_unit_is_denied_own_group(graphql: GraphQLClient) -> None:
    row = ReservationUnitPricingGroupFactory.create()
    user = UserFactory.create_with_unit_role(units=[UnitFactory.create()], role=UserRoleChoice.ADMIN)
    graphql.force_login(user)

    query = pricing_group_query(fields="pk", id=to_global_id("PricingGroupNode", row.pricing_group.pk))
    response = graphql(query)

    assert response.error_message() == "No permission to access node."


def test_pricing_group__query__unit_group_admin_sees_own_group_of_reservation_unit(graphql: GraphQLClient) -> None:
    unit = UnitFactory.create()
    unit_group = UnitGroupFactory.create(units=[unit])
    row = ReservationUnitPricingGroupFactory.create(reservation_unit=ReservationUnitFactory.create(unit=unit))
    user = UserFactory.create_with_unit_role(unit_groups=[unit_group], role=UserRoleChoice.ADMIN)
    graphql.force_login(user)

    query = pricing_group_query(fields="pk", id=to_global_id("PricingGroupNode", row.pricing_group.pk))
    response = graphql(query)

    assert response.has_errors is False, response
    assert response.first_query_object == {"pk": row.pricing_group.pk}


def test_pricing_group__query__unit_admin_sees_own_group_used_only_in_past(graphql: GraphQLClient) -> None:
    unit = UnitFactory.create()
    row = ReservationUnitPricingGroupFactory.create(
        reservation_unit=ReservationUnitFactory.create(unit=unit),
        begins=local_date() - datetime.timedelta(days=30),
    )
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=row.reservation_unit,
        begins=local_date() - datetime.timedelta(days=10),
    )
    user = UserFactory.create_with_unit_role(units=[unit], role=UserRoleChoice.ADMIN)
    graphql.force_login(user)

    query = pricing_group_query(fields="pk", id=to_global_id("PricingGroupNode", row.pricing_group.pk))
    response = graphql(query)

    assert response.has_errors is False, response
    assert response.first_query_object == {"pk": row.pricing_group.pk}


def test_pricing_group__query__unit_admin_is_denied_own_group_also_used_in_other_unit(graphql: GraphQLClient) -> None:
    unit = UnitFactory.create()
    row = ReservationUnitPricingGroupFactory.create(reservation_unit=ReservationUnitFactory.create(unit=unit))
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=ReservationUnitFactory.create(),
        pricing_group=row.pricing_group,
    )
    user = UserFactory.create_with_unit_role(units=[unit], role=UserRoleChoice.ADMIN)
    graphql.force_login(user)

    query = pricing_group_query(fields="pk", id=to_global_id("PricingGroupNode", row.pricing_group.pk))
    response = graphql(query)

    assert response.error_message() == "No permission to access node."
