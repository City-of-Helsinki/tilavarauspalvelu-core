import uuid

import pytest

from tilavarauspalvelu.enums import OrderStatus
from tilavarauspalvelu.integrations.sentry import SentryLogger
from tilavarauspalvelu.integrations.verkkokauppa.order.exceptions import CancelOrderError
from tilavarauspalvelu.integrations.verkkokauppa.order.types import WebShopOrderStatus
from tilavarauspalvelu.integrations.verkkokauppa.verkkokauppa_api_client import VerkkokauppaAPIClient
from tilavarauspalvelu.tasks import cancel_payment_order_for_invoice_task

from tests.factories import OrderFactory, PaymentOrderFactory, ReservationFactory
from tests.helpers import as_mock, patch_method

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


def test_cancel_payment_order_for_invoice__does_not_fail_when_payment_order_is_missing() -> None:
    cancel_payment_order_for_invoice_task(0)


@patch_method(VerkkokauppaAPIClient.cancel_order)
def test_cancel_payment_order_for_invoice__updates_payment_order_on_success() -> None:
    reservation = ReservationFactory.create()
    payment_order = PaymentOrderFactory.create(
        reservation=reservation,
        remote_id=uuid.uuid4(),
        reservation_user_uuid=uuid.uuid4(),
        status=OrderStatus.PAID_BY_INVOICE,
    )

    order = OrderFactory.create(status=WebShopOrderStatus.CANCELLED)
    as_mock(VerkkokauppaAPIClient.cancel_order).return_value = order

    cancel_payment_order_for_invoice_task(payment_order.pk)

    assert as_mock(VerkkokauppaAPIClient.cancel_order).call_count == 1

    payment_order.refresh_from_db()
    assert payment_order.status == OrderStatus.CANCELLED


@patch_method(VerkkokauppaAPIClient.cancel_order, side_effect=CancelOrderError("Error"))
@patch_method(SentryLogger.log_exception)
def test_cancel_payment_order_for_invoice__not_cancelled_on_verkkokauppa_error() -> None:
    reservation = ReservationFactory.create()
    payment_order = PaymentOrderFactory.create(
        reservation=reservation,
        remote_id=uuid.uuid4(),
        reservation_user_uuid=uuid.uuid4(),
        status=OrderStatus.PAID_BY_INVOICE,
    )

    with pytest.raises(CancelOrderError):
        cancel_payment_order_for_invoice_task(payment_order.pk)

    assert as_mock(VerkkokauppaAPIClient.cancel_order).call_count == 1
    assert as_mock(SentryLogger.log_exception).call_count == 0

    payment_order.refresh_from_db()
    assert payment_order.status == OrderStatus.PAID_BY_INVOICE


@patch_method(VerkkokauppaAPIClient.cancel_order, side_effect=CancelOrderError("Error"))
@patch_method(SentryLogger.log_exception)
def test_cancel_payment_order__reports_error_when_cancellation_is_suppressed() -> None:
    reservation = ReservationFactory.create()
    remote_order_id = uuid.uuid4()
    payment_order = PaymentOrderFactory.create(
        reservation=reservation,
        remote_id=remote_order_id,
        reservation_user_uuid=uuid.uuid4(),
        status=OrderStatus.PAID_BY_INVOICE,
    )

    payment_order.actions.cancel_together_with_verkkokauppa(cancel_on_error=True)

    assert as_mock(SentryLogger.log_exception).call_count == 1
    assert as_mock(SentryLogger.log_exception).call_args.kwargs == {
        "details": "Verkkokauppa: Failed to cancel order",
        "payment_order_id": payment_order.pk,
        "remote_order_id": str(remote_order_id),
    }

    payment_order.refresh_from_db()
    assert payment_order.status == OrderStatus.CANCELLED
