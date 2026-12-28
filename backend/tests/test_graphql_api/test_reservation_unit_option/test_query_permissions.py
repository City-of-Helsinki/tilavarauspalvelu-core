from typing import TYPE_CHECKING

import pytest
from graphene_django_extensions.testing import build_query
from graphql_relay import to_global_id

from tilavarauspalvelu.enums import UserRoleChoice

from tests.factories import ApplicationFactory

from .helpers import section_options_query

if TYPE_CHECKING:
    from tests.helpers import GraphQLClient

pytestmark = [
    pytest.mark.django_db,
]


def test_reservation_unit_option__query__perms__superuser(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_in_status_handled()
    section = application.application_sections.get()
    option = section.reservation_unit_options.get()

    graphql.login_with_superuser()

    query = section_options_query()
    response = graphql(query)

    assert response.has_errors is False, response.errors
    assert len(response.edges) == 1

    assert response.node(0) == {"reservationUnitOptions": [{"pk": option.pk}]}


def test_reservation_unit_option__query__perms__general_admin(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_in_status_handled()
    section = application.application_sections.get()
    option = section.reservation_unit_options.get()

    graphql.login_user_with_role(role=UserRoleChoice.ADMIN)

    query = section_options_query()
    response = graphql(query)

    assert response.has_errors is False, response.errors
    assert len(response.edges) == 1

    assert response.node(0) == {"reservationUnitOptions": [{"pk": option.pk}]}


def test_reservation_unit_option__query__perms__application_owner(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_in_status_handled()
    section = application.application_sections.get()
    option = section.reservation_unit_options.get()

    graphql.force_login(application.user)

    query = section_options_query()
    response = graphql(query)

    assert response.has_errors is False, response.errors
    assert len(response.edges) == 1

    assert response.node(0) == {"reservationUnitOptions": [{"pk": option.pk}]}


@pytest.mark.parametrize("field", ["isLocked", "isRejected"])
def test_reservation_unit_option__query__perms__application_owner__cant_see_restricted_info(
    graphql: GraphQLClient, field: str
) -> None:
    application = ApplicationFactory.create_in_status_handled()
    section = application.application_sections.get()
    assert section.reservation_unit_options.exists()

    graphql.force_login(application.user)

    fields = f"""
        reservationUnitOptions {{
            pk
            {field}
        }}
    """

    query = section_options_query(fields=fields)
    response = graphql(query)

    assert response.error_message() == "No permission to access field."


def test_reservation_unit_option__query__perms__regular_user(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_in_status_handled()
    section = application.application_sections.get()
    assert section.reservation_unit_options.exists()

    graphql.login_with_regular_user()

    query = section_options_query()
    response = graphql(query)

    assert response.has_errors is False, response.errors
    assert len(response.edges) == 0


def test_reservation_unit_option__query__perms__anonymous_user__through_application(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_in_status_handled()

    global_id = to_global_id("ApplicationNode", application.pk)
    fields = "pk applicationSections { reservationUnitOptions { pk } }"
    query = build_query("application", fields=fields, id=global_id)
    response = graphql(query)

    assert response.json == {"data": {"application": None}}
