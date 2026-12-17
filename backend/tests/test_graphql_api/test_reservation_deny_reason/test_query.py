from functools import partial
from typing import TYPE_CHECKING

import pytest
from graphene_django_extensions.testing import build_query

from tests.factories import ReservationDenyReasonFactory

if TYPE_CHECKING:
    from tests.helpers import GraphQLClient

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


deny_query = partial(build_query, "reservationDenyReasonsAll")


def test_reservation_deny_reasons__query(graphql: GraphQLClient) -> None:
    deny_reason = ReservationDenyReasonFactory.create()

    graphql.login_with_superuser()

    query = deny_query(fields="pk reasonFi reasonEn reasonSv")
    response = graphql(query)

    assert response.has_errors is False

    assert len(response.first_query_object) == 1
    assert response.first_query_object[0] == {
        "pk": deny_reason.pk,
        "reasonFi": deny_reason.reason_fi,
        "reasonEn": deny_reason.reason_en,
        "reasonSv": deny_reason.reason_sv,
    }


def test_reservation_deny_reasons__query__anonymous_user(graphql: GraphQLClient) -> None:
    ReservationDenyReasonFactory.create()

    query = deny_query()
    response = graphql(query)

    assert response.error_message() == "No permission to access node."


def test_reservation_deny_reasons__order__by_rank(graphql: GraphQLClient) -> None:
    deny_reason_1 = ReservationDenyReasonFactory.create(rank=1)
    deny_reason_2 = ReservationDenyReasonFactory.create(rank=3)
    deny_reason_3 = ReservationDenyReasonFactory.create(rank=2)

    graphql.login_with_superuser()

    query = deny_query(order_by="rankAsc")
    response = graphql(query)

    assert response.has_errors is False

    assert len(response.first_query_object) == 3
    assert response.first_query_object[0] == {"pk": deny_reason_1.pk}
    assert response.first_query_object[1] == {"pk": deny_reason_3.pk}
    assert response.first_query_object[2] == {"pk": deny_reason_2.pk}

    query = deny_query(order_by="rankDesc")
    response = graphql(query)

    assert response.has_errors is False

    assert len(response.first_query_object) == 3
    assert response.first_query_object[0] == {"pk": deny_reason_2.pk}
    assert response.first_query_object[1] == {"pk": deny_reason_3.pk}
    assert response.first_query_object[2] == {"pk": deny_reason_1.pk}


def test_reservation_deny_reasons__query__archived_deny_reasons_are_excluded(graphql: GraphQLClient) -> None:
    deny_reason = ReservationDenyReasonFactory.create()
    ReservationDenyReasonFactory.create(is_archived=True)

    graphql.login_with_superuser()

    query = deny_query()
    response = graphql(query)

    assert response.has_errors is False, response.errors
    assert response.first_query_object == [{"pk": deny_reason.pk}]
