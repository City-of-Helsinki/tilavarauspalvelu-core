from typing import TYPE_CHECKING

import pytest
from graphene_django_extensions.testing import build_query

from tests.factories import ReservationUnitCancellationRuleFactory

if TYPE_CHECKING:
    from tests.helpers import GraphQLClient

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


def test_reservation_unit_cancellation_rules__query(graphql: GraphQLClient) -> None:
    rules = ReservationUnitCancellationRuleFactory.create()

    graphql.login_with_superuser()

    fields = """
        pk
        nameFi
        nameSv
        nameEn
    """
    query = build_query("reservationUnitCancellationRules", fields=fields, connection=True)
    response = graphql(query)

    assert response.has_errors is False

    assert len(response.edges) == 1
    assert response.node() == {
        "pk": rules.pk,
        "nameFi": rules.name_fi,
        "nameSv": rules.name_sv,
        "nameEn": rules.name_en,
    }


def test_reservation_unit_cancellation_rules__query__anonymous_user(graphql: GraphQLClient) -> None:
    ReservationUnitCancellationRuleFactory.create()

    fields = """
        pk
        nameFi
        nameSv
        nameEn
    """
    query = build_query("reservationUnitCancellationRules", fields=fields, connection=True)
    response = graphql(query)

    assert response.error_message() == "No permission to access node."


def test_reservation_unit_cancellation_rules__query__archived_rules_are_excluded(graphql: GraphQLClient) -> None:
    cancellation_rule = ReservationUnitCancellationRuleFactory.create()
    ReservationUnitCancellationRuleFactory.create(is_archived=True)

    graphql.login_with_superuser()

    query = build_query("reservationUnitCancellationRulesAll")
    response = graphql(query)

    assert response.has_errors is False, response.errors
    assert response.first_query_object == [{"pk": cancellation_rule.pk}]
