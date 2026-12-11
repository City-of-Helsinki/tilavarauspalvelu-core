from typing import TYPE_CHECKING

import freezegun
import pytest

from tilavarauspalvelu.enums import OrderStatus
from tilavarauspalvelu.models import PaymentOrder

from .helpers import get_order, order_query

if TYPE_CHECKING:
    from tests.helpers import GraphQLClient

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


@freezegun.freeze_time("2021-01-01T12:00:00Z")
def test_order__query(graphql: GraphQLClient) -> None:
    order = get_order()

    graphql.login_with_superuser()
    query = order_query(order_uuid=order.remote_id)
    response = graphql(query)

    assert response.has_errors is False

    assert order.reservation is not None
    assert response.first_query_object == {
        "orderUuid": str(order.remote_id),
        "status": str(order.status),
        "paymentType": str(order.payment_type),
        "receiptUrl": order.receipt_url,
        "checkoutUrl": order.checkout_url,
        "reservation": {"pk": order.reservation.pk},
        "refundUuid": str(order.refund_id),
        "expiresInMinutes": 5,
    }


@freezegun.freeze_time("2021-01-01T12:00:00Z")
def test_order__query__checkout_url_not_visible_when_expired(graphql: GraphQLClient) -> None:
    order = get_order()

    graphql.login_with_superuser()
    query = order_query(order_uuid=order.remote_id)
    response_1 = graphql(query)

    assert response_1.has_errors is False
    assert response_1.first_query_object["checkoutUrl"] == order.checkout_url
    assert response_1.first_query_object["expiresInMinutes"] == 5

    with freezegun.freeze_time("2021-01-01T12:11:00Z"):
        response_2 = graphql(query)

    assert response_2.has_errors is False
    assert response_2.first_query_object["checkoutUrl"] is None
    assert response_2.first_query_object["expiresInMinutes"] is None


@freezegun.freeze_time("2021-01-01T12:00:00Z")
def test_order__query__checkout_url_not_visible_when_not_draft(graphql: GraphQLClient) -> None:
    order = get_order()

    graphql.login_with_superuser()
    query = order_query(order_uuid=order.remote_id)
    response_1 = graphql(query)

    assert response_1.has_errors is False
    assert response_1.first_query_object["checkoutUrl"] == order.checkout_url

    order.status = OrderStatus.CANCELLED
    order.save()

    response_2 = graphql(query)
    assert response_2.has_errors is False
    assert response_2.first_query_object["checkoutUrl"] is None


@freezegun.freeze_time("2021-01-01T12:00:00Z")
def test_order__query__expires_in_minutes_keeps_updating_based_on_current_time(graphql: GraphQLClient) -> None:
    order = get_order()

    graphql.login_with_superuser()
    query = order_query(order_uuid=order.remote_id)
    response_1 = graphql(query)

    assert response_1.has_errors is False
    assert response_1.first_query_object["expiresInMinutes"] == 5

    with freezegun.freeze_time("2021-01-01T12:04:00Z"):
        response_2 = graphql(query)

    assert response_2.has_errors is False
    assert response_2.first_query_object["expiresInMinutes"] == 1

    with freezegun.freeze_time("2021-01-01T12:04:59Z"):
        response_3 = graphql(query)

    assert response_3.has_errors is False
    assert response_3.first_query_object["expiresInMinutes"] == 0

    with freezegun.freeze_time("2021-01-01T12:05:00Z"):
        response_4 = graphql(query)

    assert response_4.has_errors is False
    assert response_4.first_query_object["expiresInMinutes"] is None


# The clocks move from 04:00 back to 03:00 local time at 01:00 UTC on this night.
@pytest.mark.parametrize("now", ["2026-10-25T00:58:00Z", "2026-10-25T01:05:00Z"])
def test_order__query__expires_in_minutes__over_daylight_saving_time_change(graphql: GraphQLClient, now: str) -> None:
    with freezegun.freeze_time(now):
        order = get_order()

        graphql.login_with_superuser()
        query = order_query(order_uuid=order.remote_id)
        response = graphql(query)

    assert response.has_errors is False
    assert response.first_query_object["checkoutUrl"] == order.checkout_url
    assert response.first_query_object["expiresInMinutes"] == 5


@freezegun.freeze_time("2021-01-01T12:00:00Z")
def test_order__query__reservation_is_deleted__nothing_returned(graphql: GraphQLClient) -> None:
    order = get_order()
    assert order.reservation is not None
    order.reservation.delete()

    graphql.login_with_superuser()
    query = order_query(order_uuid=order.remote_id)
    response = graphql(query)

    assert response.has_errors is False
    assert response.first_query_object is None
    assert PaymentOrder.objects.filter(remote_id=order.remote_id).exists() is True  # Order still exists in DB


def test_order__query__order_uuid_not_a_uuid(graphql: GraphQLClient) -> None:
    graphql.login_with_superuser()
    query = order_query(order_uuid="not-a-uuid")
    response = graphql(query)

    assert response.has_errors is True
    assert response.error_message() == (
        "Expected value of type 'UUID!', found \"not-a-uuid\"; badly formed hexadecimal UUID string"
    )
