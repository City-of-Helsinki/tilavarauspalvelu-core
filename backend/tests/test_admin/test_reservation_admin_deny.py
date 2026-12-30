import datetime
import uuid
from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
from django.contrib.admin import helpers
from django.urls import reverse

from tilavarauspalvelu.enums import OrderStatus, ReservationStateChoice
from tilavarauspalvelu.integrations.verkkokauppa.order.types import WebShopOrderStatus
from tilavarauspalvelu.integrations.verkkokauppa.verkkokauppa_api_client import VerkkokauppaAPIClient
from tilavarauspalvelu.models import PaymentOrder, Reservation, ReservationStatistic
from utils.date_utils import local_datetime

from tests.factories import (
    OrderFactory,
    PaymentOrderFactory,
    ReservationDenyReasonFactory,
    ReservationFactory,
    UserFactory,
)
from tests.helpers import as_mock, patch_method

if TYPE_CHECKING:
    from pytest_django import DjangoCaptureOnCommitCallbacks, Settings
    from rest_framework.test import APIClient

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


# ── Helpers ──


def create_invoiced_reservation(*, begins_at: datetime.datetime) -> Reservation:
    reservation = ReservationFactory.create(
        state=ReservationStateChoice.CONFIRMED,
        begins_at=begins_at,
        ends_at=begins_at + datetime.timedelta(hours=1),
        price_lines__amount=Decimal("10.00"),
    )
    PaymentOrderFactory.create(
        reservation=reservation,
        remote_id=uuid.uuid4(),
        reservation_user_uuid=uuid.uuid4(),
        status=OrderStatus.PAID_BY_INVOICE,
    )
    return reservation


# ── Deny with refund ──


def test_reservation_admin__deny_with_refund__confirmation_page__future_invoice_is_cancellable(
    api_client: APIClient,
) -> None:
    user = UserFactory.create_superuser()
    api_client.force_login(user)

    reservation = create_invoiced_reservation(begins_at=local_datetime() + datetime.timedelta(days=7))

    url = reverse("admin:tilavarauspalvelu_reservation_changelist")
    data = {
        "action": "deny_reservations_with_refund",
        helpers.ACTION_CHECKBOX_NAME: [reservation.pk],
    }
    response = api_client.post(path=url, data=data)

    assert response.status_code == 200
    assert response.context_data is not None
    assert response.context_data["queryset_cancellable_reservation_count"] == 1


@patch_method(VerkkokauppaAPIClient.cancel_order)
def test_reservation_admin__deny_with_refund__future_invoice_is_cancelled(api_client: APIClient) -> None:
    user = UserFactory.create_superuser()
    api_client.force_login(user)

    reservation = create_invoiced_reservation(begins_at=local_datetime() + datetime.timedelta(days=7))
    deny_reason = ReservationDenyReasonFactory.create()

    as_mock(VerkkokauppaAPIClient.cancel_order).return_value = OrderFactory.create(status=WebShopOrderStatus.CANCELLED)

    url = reverse("admin:tilavarauspalvelu_reservation_changelist")
    data = {
        "action": "deny_reservations_with_refund",
        helpers.ACTION_CHECKBOX_NAME: [reservation.pk],
        "confirmed": "true",
        "deny_reason": deny_reason.pk,
    }
    response = api_client.post(path=url, data=data)

    assert response.status_code == 302

    reservation = Reservation.objects.get(pk=reservation.pk)
    assert reservation.state == ReservationStateChoice.DENIED

    payment_order = PaymentOrder.objects.get(reservation=reservation)
    assert payment_order.status == OrderStatus.CANCELLED

    assert as_mock(VerkkokauppaAPIClient.cancel_order).call_count == 1


# ── Deny without refund ──


def test_reservation_admin__deny_without_refund__updates_statistics(
    api_client: APIClient, settings: Settings, django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks
) -> None:
    settings.SAVE_RESERVATION_STATISTICS = True

    user = UserFactory.create_superuser()
    api_client.force_login(user)

    with django_capture_on_commit_callbacks(execute=True):
        reservation = ReservationFactory.create(
            state=ReservationStateChoice.CONFIRMED,
            begins_at=local_datetime() + datetime.timedelta(days=7),
            ends_at=local_datetime() + datetime.timedelta(days=7, hours=1),
        )
    deny_reason = ReservationDenyReasonFactory.create()

    url = reverse("admin:tilavarauspalvelu_reservation_changelist")
    data = {
        "action": "deny_reservations_without_refund",
        helpers.ACTION_CHECKBOX_NAME: [reservation.pk],
        "confirmed": "true",
        "deny_reason": deny_reason.pk,
    }
    with django_capture_on_commit_callbacks(execute=True):
        response = api_client.post(path=url, data=data)

    assert response.status_code == 302

    statistic = ReservationStatistic.objects.get(reservation=reservation)
    assert statistic.state == ReservationStateChoice.DENIED
    assert statistic.deny_reason == deny_reason.pk


# ── Deny reasons ──


def test_reservation_admin__deny__confirmation_page__archived_deny_reasons_are_not_options(
    api_client: APIClient,
) -> None:
    user = UserFactory.create_superuser()
    api_client.force_login(user)

    reservation = ReservationFactory.create(state=ReservationStateChoice.CONFIRMED)
    deny_reason = ReservationDenyReasonFactory.create()
    ReservationDenyReasonFactory.create(is_archived=True)

    url = reverse("admin:tilavarauspalvelu_reservation_changelist")
    data = {
        "action": "deny_reservations_with_refund",
        helpers.ACTION_CHECKBOX_NAME: [reservation.pk],
    }
    response = api_client.post(path=url, data=data)

    assert response.status_code == 200
    assert response.context_data is not None
    assert list(response.context_data["deny_reasons"]) == [deny_reason]
