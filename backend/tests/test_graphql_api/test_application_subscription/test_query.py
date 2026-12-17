import uuid
from functools import partial
from typing import TYPE_CHECKING

import pytest
from graphene_django_extensions.testing import build_query

from tilavarauspalvelu.enums import ApplicationSubscriptionStatus
from utils.date_utils import local_datetime

from tests.factories import ApplicationSubscriptionFactory
from tests.test_graphql_api.test_order.helpers import get_order

if TYPE_CHECKING:
    from tests.helpers import GraphQLClient

pytestmark = [
    pytest.mark.django_db,
]


# ── Helpers ──


application_subscription_query = partial(
    build_query,
    "applicationSubscription",
    fields="""
        orderUuid
        applicationPk
        status
        confirmedAt
    """,
)

RETURN_PAGE_QUERY = """
    query ($orderUuid: UUID!) {
        order(orderUuid: $orderUuid) { reservation { pk } }
        applicationSubscription(orderUuid: $orderUuid) { applicationPk }
    }
"""


# ── Query ──


def test_application_subscription__query__owner(graphql: GraphQLClient) -> None:
    subscription = ApplicationSubscriptionFactory.create(
        status=ApplicationSubscriptionStatus.CONFIRMED,
        subscription_id=uuid.uuid4(),
        confirmed_at=local_datetime(2024, 1, 1, 12),
    )

    graphql.force_login(subscription.application.user)
    query = application_subscription_query(order_uuid=subscription.remote_id)
    response = graphql(query)

    assert response.has_errors is False
    assert response.first_query_object == {
        "orderUuid": str(subscription.remote_id),
        "applicationPk": subscription.application.pk,
        "status": ApplicationSubscriptionStatus.CONFIRMED.value,
        "confirmedAt": "2024-01-01T10:00:00+00:00",
    }
    response.assert_query_count(2)


def test_application_subscription__query__not_found(graphql: GraphQLClient) -> None:
    order_uuid = uuid.uuid4()

    graphql.login_with_regular_user()
    query = application_subscription_query(order_uuid=order_uuid)
    response = graphql(query)

    assert response.has_errors is False
    assert response.first_query_object is None


def test_application_subscription__query__order_uuid_not_a_uuid(graphql: GraphQLClient) -> None:
    graphql.login_with_regular_user()
    query = application_subscription_query(order_uuid="not-a-uuid")
    response = graphql(query)

    assert response.has_errors is True
    assert response.error_message() == (
        "Expected value of type 'UUID!', found \"not-a-uuid\"; badly formed hexadecimal UUID string"
    )


def test_application_subscription__query__with_order_query__subscription_order_id(graphql: GraphQLClient) -> None:
    subscription = ApplicationSubscriptionFactory.create()

    graphql.force_login(subscription.application.user)
    response = graphql(RETURN_PAGE_QUERY, variables={"orderUuid": str(subscription.remote_id)})

    assert response.has_errors is False
    assert response.json["data"] == {
        "order": None,
        "applicationSubscription": {"applicationPk": subscription.application.pk},
    }


def test_application_subscription__query__with_order_query__reservation_order_id(graphql: GraphQLClient) -> None:
    order = get_order()

    graphql.login_with_superuser()
    response = graphql(RETURN_PAGE_QUERY, variables={"orderUuid": str(order.remote_id)})

    assert order.reservation is not None
    assert response.has_errors is False
    assert response.json["data"] == {
        "order": {"reservation": {"pk": order.reservation.pk}},
        "applicationSubscription": None,
    }


# ── Permissions ──


def test_application_subscription__query__unauthenticated_user(graphql: GraphQLClient) -> None:
    subscription = ApplicationSubscriptionFactory.create()

    query = application_subscription_query(order_uuid=subscription.remote_id)
    response = graphql(query)

    assert response.has_errors is False
    assert response.first_query_object is None


def test_application_subscription__query__other_user(graphql: GraphQLClient) -> None:
    subscription = ApplicationSubscriptionFactory.create()

    graphql.login_with_regular_user()
    query = application_subscription_query(order_uuid=subscription.remote_id)
    response = graphql(query)

    assert response.has_errors is False
    assert response.first_query_object is None


def test_application_subscription__query__superuser(graphql: GraphQLClient) -> None:
    subscription = ApplicationSubscriptionFactory.create()

    graphql.login_with_superuser()
    query = application_subscription_query(order_uuid=subscription.remote_id)
    response = graphql(query)

    assert response.has_errors is False
    assert response.first_query_object is None
