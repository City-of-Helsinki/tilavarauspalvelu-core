import uuid
from contextlib import contextmanager
from typing import TYPE_CHECKING
from unittest.mock import patch

import pytest
from django.test import override_settings

from tilavarauspalvelu.enums import AccessType, OrderStatus, ReservationStateChoice
from tilavarauspalvelu.integrations.email.main import EmailService
from tilavarauspalvelu.integrations.keyless_entry import PindoraService
from tilavarauspalvelu.integrations.keyless_entry.exceptions import PindoraAPIError
from tilavarauspalvelu.integrations.sentry import SentryLogger
from tilavarauspalvelu.integrations.verkkokauppa.order.exceptions import CancelOrderError
from tilavarauspalvelu.integrations.verkkokauppa.payment.types import WebShopPaymentStatus
from tilavarauspalvelu.integrations.verkkokauppa.verkkokauppa_api_client import VerkkokauppaAPIClient
from tilavarauspalvelu.models import Reservation
from tilavarauspalvelu.tasks import delete_pindora_reservation_task

from tests.factories import OrderFactory, PaymentFactory, PaymentOrderFactory, ReservationFactory
from tests.helpers import as_mock, patch_method

from .helpers import DELETE_MUTATION, get_delete_data

if TYPE_CHECKING:
    from collections.abc import Generator
    from unittest.mock import NonCallableMock

    from tests.helpers import GraphQLClient

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


@patch_method(VerkkokauppaAPIClient.get_payment)  # Not called, as reservation has no PaymentOrders
def test_reservation__delete__waiting_for_payment__can_be_deleted(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_delete(state=ReservationStateChoice.WAITING_FOR_PAYMENT)

    graphql.login_with_superuser()
    data = get_delete_data(reservation)
    response = graphql(DELETE_MUTATION, input_data=data)

    assert as_mock(VerkkokauppaAPIClient.get_payment).called is False
    assert response.has_errors is False, response.errors
    assert Reservation.objects.filter(pk=reservation.pk).exists() is False


@patch_method(
    VerkkokauppaAPIClient.get_payment, return_value=PaymentFactory.create(status=WebShopPaymentStatus.CREATED.value)
)
@patch_method(VerkkokauppaAPIClient.cancel_order)
@pytest.mark.parametrize(
    "order_status",
    [
        # Mark order as cancelled when webshop call succeeds
        OrderStatus.CANCELLED,
        # Do not mark order cancelled if webshop call fails to cancel with and e.g. returns status="draft"
        OrderStatus.DRAFT,
    ],
)
def test_reservation__delete__draft__call_webshop_cancel(graphql: GraphQLClient, order_status: OrderStatus) -> None:
    as_mock(VerkkokauppaAPIClient.cancel_order).return_value = OrderFactory(status=order_status.value.lower())

    reservation = ReservationFactory.create_for_delete(state=ReservationStateChoice.WAITING_FOR_PAYMENT)
    payment_order = PaymentOrderFactory.create(
        remote_id=uuid.uuid4(), reservation=reservation, status=OrderStatus.DRAFT
    )

    graphql.login_with_superuser()
    data = get_delete_data(reservation)
    response = graphql(DELETE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors
    assert Reservation.objects.filter(pk=reservation.pk).exists() is False

    assert as_mock(VerkkokauppaAPIClient.get_payment).called is True
    assert as_mock(VerkkokauppaAPIClient.cancel_order).called is True
    payment_order.refresh_from_db()
    assert payment_order.status == order_status


@patch_method(
    VerkkokauppaAPIClient.get_payment,
    return_value=PaymentFactory.create(status=WebShopPaymentStatus.CANCELLED.value),
)
@patch_method(VerkkokauppaAPIClient.cancel_order)
def test_reservation__delete__cancelled__dont_call_webshop_cancel_when_order_is_already_cancelled(
    graphql: GraphQLClient,
) -> None:
    reservation = ReservationFactory.create_for_delete(state=ReservationStateChoice.WAITING_FOR_PAYMENT)
    payment_order = PaymentOrderFactory.create(
        remote_id=uuid.uuid4(), reservation=reservation, status=OrderStatus.CANCELLED
    )

    graphql.login_with_superuser()
    data = get_delete_data(reservation)
    response = graphql(DELETE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors
    assert Reservation.objects.filter(pk=reservation.pk).exists() is False

    assert as_mock(VerkkokauppaAPIClient.get_payment).called is True
    assert as_mock(VerkkokauppaAPIClient.cancel_order).called is False
    payment_order.refresh_from_db()
    assert payment_order.status == OrderStatus.CANCELLED


@patch_method(
    VerkkokauppaAPIClient.get_payment,
    return_value=PaymentFactory.create(status=WebShopPaymentStatus.CREATED.value),
)
@patch_method(VerkkokauppaAPIClient.cancel_order, side_effect=CancelOrderError("mock-error"))
@patch_method(SentryLogger.log_exception)
def test_reservation__delete__webshop_error__log_error_on_cancel_order_failure_but_mark_order_cancelled(
    graphql: GraphQLClient,
) -> None:
    reservation = ReservationFactory.create_for_delete(
        state=ReservationStateChoice.WAITING_FOR_PAYMENT,
    )
    payment_order = PaymentOrderFactory.create(
        remote_id=uuid.uuid4(),
        reservation=reservation,
        status=OrderStatus.DRAFT,
    )

    graphql.login_with_superuser()
    data = get_delete_data(reservation)
    response = graphql(DELETE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors
    assert Reservation.objects.filter(pk=reservation.pk).exists() is False

    payment_order.refresh_from_db()
    assert payment_order.status == OrderStatus.CANCELLED

    assert as_mock(VerkkokauppaAPIClient.get_payment).called is True
    assert as_mock(VerkkokauppaAPIClient.cancel_order).called is True
    assert as_mock(SentryLogger.log_exception).call_count == 1
    error = as_mock(SentryLogger.log_exception).call_args.args[0]
    assert isinstance(error, CancelOrderError)
    assert str(error) == "mock-error"
    assert as_mock(SentryLogger.log_exception).call_args.kwargs == {
        "details": "Verkkokauppa: Failed to cancel order",
        "payment_order_id": payment_order.pk,
        "remote_order_id": str(payment_order.remote_id),
    }


def test_reservation__delete__confirmed__cannot_delete_when_status_not_created_nor_waiting_for_payment(
    graphql: GraphQLClient,
) -> None:
    reservation = ReservationFactory.create_for_delete(state=ReservationStateChoice.CONFIRMED)

    graphql.login_with_superuser()
    data = get_delete_data(reservation)
    response = graphql(DELETE_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == [
        "Reservation which is not in 'CREATED' or 'WAITING_FOR_PAYMENT' state cannot be deleted."
    ]
    assert Reservation.objects.filter(pk=reservation.pk).exists() is True


@patch_method(VerkkokauppaAPIClient.get_payment, PaymentFactory.create(status=WebShopPaymentStatus.PAID_ONLINE.value))
@patch_method(VerkkokauppaAPIClient.cancel_order)
@patch_method(EmailService.send_reservation_created_email)
def test_reservation__delete__reservation_is_in_draft_state_but_paid_in_verkkokauppa(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_delete(state=ReservationStateChoice.WAITING_FOR_PAYMENT)
    payment_order = PaymentOrderFactory.create(
        remote_id=uuid.uuid4(), reservation=reservation, status=OrderStatus.DRAFT
    )

    graphql.login_with_superuser()
    data = get_delete_data(reservation)
    response = graphql(DELETE_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == ["Reservation which is paid cannot be deleted."]
    assert Reservation.objects.filter(pk=reservation.pk).exists() is True

    assert as_mock(VerkkokauppaAPIClient.get_payment).called is True
    assert as_mock(VerkkokauppaAPIClient.cancel_order).called is False
    reservation.refresh_from_db()
    assert reservation.state == ReservationStateChoice.CONFIRMED
    payment_order.refresh_from_db()
    assert payment_order.status == OrderStatus.PAID

    assert as_mock(EmailService.send_reservation_created_email).called is True


@override_settings(MOCK_VERKKOKAUPPA_API_ENABLED=True)
def test_reservation__delete__mock_verkkokauppa(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_delete(state=ReservationStateChoice.WAITING_FOR_PAYMENT)
    payment_order = PaymentOrderFactory.create(
        remote_id=uuid.uuid4(), reservation=reservation, status=OrderStatus.DRAFT
    )

    graphql.login_with_superuser()
    data = get_delete_data(reservation)
    response = graphql(DELETE_MUTATION, input_data=data)

    payment_order.refresh_from_db()

    assert response.has_errors is False
    assert payment_order.processed_at is not None
    assert payment_order.status == OrderStatus.CANCELLED


@patch_method(PindoraService.delete_access_code)
def test_reservation__delete__delete_from_pindora__call_succeeds(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_delete(
        state=ReservationStateChoice.WAITING_FOR_PAYMENT,
        access_type=AccessType.ACCESS_CODE,
    )

    graphql.login_with_superuser()
    data = get_delete_data(reservation)
    response = graphql(DELETE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    assert as_mock(PindoraService.delete_access_code).called is True


@patch_method(
    VerkkokauppaAPIClient.get_payment,
    return_value=PaymentFactory.create(status=WebShopPaymentStatus.CANCELLED.value),
)
@patch_method(PindoraService.delete_access_code)
@pytest.mark.parametrize("order_status", [OrderStatus.CANCELLED, OrderStatus.REFUNDED])
def test_reservation__delete__delete_from_pindora__order_not_cancellable(
    graphql: GraphQLClient, order_status: OrderStatus
) -> None:
    reservation = ReservationFactory.create_for_delete(
        state=ReservationStateChoice.WAITING_FOR_PAYMENT,
        access_type=AccessType.ACCESS_CODE,
    )
    PaymentOrderFactory.create(remote_id=uuid.uuid4(), reservation=reservation, status=order_status)

    graphql.login_with_superuser()
    data = get_delete_data(reservation)
    response = graphql(DELETE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors
    assert Reservation.objects.filter(pk=reservation.pk).exists() is False

    assert as_mock(PindoraService.delete_access_code).called is True


@contextmanager
def mock_delete_pindora_reservation_task() -> Generator[NonCallableMock]:
    path = "tilavarauspalvelu.api.graphql.types.reservation.mutations."
    path += delete_pindora_reservation_task.__name__
    path += ".delay"

    with patch(path) as mock:
        yield mock


@patch_method(PindoraService.delete_access_code, side_effect=PindoraAPIError())
def test_reservation__delete__delete_from_pindora__call_fails_runs_task(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_delete(
        state=ReservationStateChoice.WAITING_FOR_PAYMENT,
        access_type=AccessType.ACCESS_CODE,
    )

    graphql.login_with_superuser()
    data = get_delete_data(reservation)

    with mock_delete_pindora_reservation_task() as task:
        response = graphql(DELETE_MUTATION, variables={"input": data})

    assert response.has_errors is False, response.errors

    assert as_mock(PindoraService.delete_access_code).called is True
    assert task.called is True
