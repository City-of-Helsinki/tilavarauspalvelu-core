from typing import TYPE_CHECKING

import pytest
from graphene_django_extensions.testing import build_query

from tilavarauspalvelu.enums import UserRoleChoice

from tests.factories import UnitFactory, UnitGroupFactory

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

    query = build_query("unitGroupsAll", fields="pk nameFi")
    response = graphql(query)

    assert response.has_errors is False, response.errors
    assert len(response.first_query_object) == 1
    assert response.first_query_object[0] == {
        "pk": unit_group.pk,
        "nameFi": unit_group.name_fi,
    }


def test_unit_groups__query__regular_user(graphql: GraphQLClient) -> None:
    UnitGroupFactory.create()

    graphql.login_with_regular_user()

    query = build_query("unitGroupsAll")
    response = graphql(query)

    assert response.has_errors is True, response
    assert response.error_message() == "No permission to access node."


def test_unit_groups__query__unit_groups_with_no_units_are_excluded(graphql: GraphQLClient) -> None:
    UnitGroupFactory.create()

    graphql.login_user_with_role(role=UserRoleChoice.ADMIN)

    query = build_query("unitGroupsAll")
    response = graphql(query)

    assert response.has_errors is False, response.errors
    assert len(response.first_query_object) == 0


def test_unit_groups__query__archived_unit_groups_are_excluded(graphql: GraphQLClient) -> None:
    unit = UnitFactory.create()
    unit_group = UnitGroupFactory.create(units=[unit])
    UnitGroupFactory.create(units=[unit], is_archived=True)

    graphql.login_user_with_role(role=UserRoleChoice.ADMIN)

    query = build_query("unitGroupsAll")
    response = graphql(query)

    assert response.has_errors is False, response.errors
    assert response.first_query_object == [{"pk": unit_group.pk}]
