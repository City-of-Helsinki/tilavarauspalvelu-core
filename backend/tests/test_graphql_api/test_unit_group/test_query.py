from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from graphene_django_extensions.testing import build_query

from tilavarauspalvelu.enums import UserRoleChoice

from tests.factories import PriceOptionFactory, UnitFactory, UnitGroupFactory, UserFactory

if TYPE_CHECKING:
    from tests.helpers import GraphQLClient

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


def test_unit_groups__query(graphql: GraphQLClient) -> None:
    unit_1 = UnitFactory.create(rank=1)
    unit_2 = UnitFactory.create(rank=2)
    unit_group = UnitGroupFactory.create(units=[unit_1, unit_2])

    graphql.login_user_with_role(role=UserRoleChoice.ADMIN)

    fields = """
        pk
        nameFi
        units {
            pk
            nameFi
        }
    """
    query = build_query("unitGroups", fields=fields, connection=True)
    response = graphql(query)

    assert response.has_errors is False, response.errors
    assert len(response.edges) == 1
    assert response.node(0) == {
        "pk": unit_group.pk,
        "nameFi": unit_group.name_fi,
        "units": [
            {"pk": unit_1.pk, "nameFi": unit_1.name_fi},
            {"pk": unit_2.pk, "nameFi": unit_2.name_fi},
        ],
    }


def test_unit_groups__query__price_options__ordered_by_name(graphql: GraphQLClient) -> None:
    unit_group = UnitGroupFactory.create(units=[UnitFactory.create()])
    regular_option = PriceOptionFactory.create(unit_group=unit_group, name="Regular", is_sports_event=False)
    event_option = PriceOptionFactory.create(unit_group=unit_group, name="Event", is_sports_event=True)

    graphql.login_user_with_role(role=UserRoleChoice.ADMIN)

    fields = """
        pk
        priceOptions {
            pk
            nameFi
            isActive
            isSportsEvent
        }
    """
    query = build_query("unitGroups", fields=fields, connection=True)
    response = graphql(query)

    assert response.has_errors is False, response.errors
    assert len(response.edges) == 1
    assert response.node(0) == {
        "pk": unit_group.pk,
        "priceOptions": [
            {"pk": event_option.pk, "nameFi": "Event", "isActive": True, "isSportsEvent": True},
            {"pk": regular_option.pk, "nameFi": "Regular", "isActive": True, "isSportsEvent": False},
        ],
    }


def test_unit_groups__query__price_options__unit_viewer_can_see_them(graphql: GraphQLClient) -> None:
    unit = UnitFactory.create()
    unit_group = UnitGroupFactory.create(units=[unit])
    option = PriceOptionFactory.create(unit_group=unit_group, is_sports_event=True)

    user = UserFactory.create_with_unit_role(units=[unit], role=UserRoleChoice.VIEWER)
    graphql.force_login(user)

    fields = """
        pk
        priceOptions {
            pk
            isSportsEvent
        }
    """
    query = build_query("unitGroups", fields=fields, connection=True)
    response = graphql(query)

    assert response.has_errors is False, response.errors
    assert len(response.edges) == 1
    assert response.node(0) == {
        "pk": unit_group.pk,
        "priceOptions": [{"pk": option.pk, "isSportsEvent": True}],
    }


def test_unit_groups__query__regular_user(graphql: GraphQLClient) -> None:
    UnitGroupFactory.create()

    graphql.login_with_regular_user()

    query = build_query("unitGroups", connection=True)
    response = graphql(query)

    assert response.has_errors is True, response
    assert response.error_message() == "No permission to access node."


def test_unit_groups__query__unit_groups_with_no_units_are_excluded(graphql: GraphQLClient) -> None:
    UnitGroupFactory.create()

    graphql.login_user_with_role(role=UserRoleChoice.ADMIN)

    query = build_query("unitGroups", connection=True)
    response = graphql(query)

    assert response.has_errors is False, response.errors
    assert len(response.edges) == 0
