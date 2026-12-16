import uuid
from decimal import Decimal
from typing import TYPE_CHECKING, Any

import pytest
from django.urls import reverse

from tilavarauspalvelu.enums import ApplicationSubscriptionStatus, ReservationStateChoice
from tilavarauspalvelu.integrations.sentry import SentryLogger
from tilavarauspalvelu.integrations.verkkokauppa.verkkokauppa_api_client import VerkkokauppaAPIClient
from tilavarauspalvelu.models import ApplicationSubscription
from utils.date_utils import local_datetime

from tests.factories import (
    ApplicationSectionFactory,
    ApplicationSubscriptionFactory,
    ReservationFactory,
    ReservationSeriesFactory,
)
from tests.factories.application import ApplicationBuilder
from tests.helpers import ResponseMock, as_mock, patch_method

if TYPE_CHECKING:
    from django.core.mail import EmailMultiAlternatives
    from pytest_django import DjangoCaptureOnCommitCallbacks, Settings
    from rest_framework.test import APIClient

    from tilavarauspalvelu.models import Application

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


# ── Helpers ──

ORDER_ID = "57869a32-4243-3c78-8289-3427d7cf3abb"
SUBSCRIPTION_ID = "0f3a1b2c-4d5e-4f60-8a7b-9c0d1e2f3a4b"

# Built from the webshop source code (verkkokauppa-core 00ebfcf). Not recorded from a real webshop.
subscription_created_event: dict[str, Any] = {
    "subscriptionId": SUBSCRIPTION_ID,
    "orderId": ORDER_ID,
    "orderItemId": ORDER_ID,
    "namespace": "tilanvaraus",
    "eventType": "SUBSCRIPTION_CREATED",
    "timestamp": "2026-12-10T12:00:00.123456",
    "eventTimestamp": "2026-12-10T12:00:01.234",
}

# Recorded from the webshop test environment on 2026-12-10, for an order without items.
# The test webshop does not save the subscription type yet, so "namespace", "type" and "subscriptionId" are changed.
get_subscription_order_response: dict[str, Any] = {
    "orderId": ORDER_ID,
    "namespace": "tilanvaraus",
    "user": "736a63a0-9644-4d47-8ae3-cdf0535e45ec",
    "createdAt": "2026-12-10T10:58:27.935",
    "items": [],
    "status": "draft",
    "type": "subscription",
    "subscriptionId": SUBSCRIPTION_ID,
    "invoice": None,
    "checkoutUrl": f"https://checkout-test.test.hel.ninja/{ORDER_ID}?user=736a63a0-9644-4d47-8ae3-cdf0535e45ec",
    "receiptUrl": f"https://checkout-test.test.hel.ninja/{ORDER_ID}/receipt?user=736a63a0-9644-4d47-8ae3-cdf0535e45ec",
    "loggedInCheckoutUrl": f"https://checkout-test.test.hel.ninja/profile/{ORDER_ID}",
    "updateCardUrl": f"https://checkout-test.test.hel.ninja/{ORDER_ID}/update-card?user=736a63a0-9644-4d47-8ae3-cdf0535e45ec",
    "flowSteps": None,
    "paymentMethod": None,
    "incrementId": 1000008766,
    "lastValidPurchaseDateTime": "2026-12-17T12:58:27.000Z",
    "isValidForCheckout": True,
    "merchant": {
        "merchantUrl": "https://varaamo.dev.hel.ninja/",
        "merchantTermsOfServiceUrl": "https://varaamo.dev.hel.ninja/terms/general",
    },
}


def create_application_with_price(*, amount: Decimal) -> Application:
    application = ApplicationBuilder().results_sent(sections=False).create()
    section = ApplicationSectionFactory.create(application=application)
    series = ReservationSeriesFactory.create(allocated_time_slot__reservation_unit_option__application_section=section)
    ReservationFactory.create(
        reservation_series=series,
        state=ReservationStateChoice.CONFIRMED,
        price_lines__amount=amount,
    )
    return application


def create_draft_subscription() -> ApplicationSubscription:
    application = create_application_with_price(amount=Decimal(10))
    return ApplicationSubscriptionFactory.create(application=application, remote_id=uuid.UUID(ORDER_ID))


# ── Confirm ──


@patch_method(VerkkokauppaAPIClient.request)
def test_subscription_webhook__confirms_application(
    api_client: APIClient,
    settings: Settings,
    outbox: list[EmailMultiAlternatives],
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
) -> None:
    settings.SEND_EMAILS = True
    as_mock(VerkkokauppaAPIClient.request).return_value = ResponseMock(
        status_code=200,
        json_data=get_subscription_order_response,
    )
    subscription = create_draft_subscription()

    with django_capture_on_commit_callbacks(execute=True):
        response = api_client.post(reverse("subscription-list"), data=subscription_created_event, format="json")

    assert response.status_code == 200, response.data
    assert response.data == {"message": "Application subscription confirmed successfully"}

    subscription = ApplicationSubscription.objects.get(pk=subscription.pk)
    assert subscription.status == ApplicationSubscriptionStatus.CONFIRMED
    assert subscription.subscription_id == uuid.UUID(SUBSCRIPTION_ID)
    assert subscription.confirmed_at is not None

    assert len(outbox) == 1


@patch_method(VerkkokauppaAPIClient.request)
def test_subscription_webhook__repeated_event_does_nothing(
    api_client: APIClient,
    settings: Settings,
    outbox: list[EmailMultiAlternatives],
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
) -> None:
    settings.SEND_EMAILS = True
    confirmed_at = local_datetime()
    subscription = create_draft_subscription()
    subscription.status = ApplicationSubscriptionStatus.CONFIRMED
    subscription.subscription_id = uuid.UUID(SUBSCRIPTION_ID)
    subscription.confirmed_at = confirmed_at
    subscription.save(update_fields=["status", "subscription_id", "confirmed_at"])

    with django_capture_on_commit_callbacks(execute=True):
        response = api_client.post(reverse("subscription-list"), data=subscription_created_event, format="json")

    assert response.status_code == 200, response.data
    assert response.data == {"message": "Application subscription is already confirmed"}

    subscription = ApplicationSubscription.objects.get(pk=subscription.pk)
    assert subscription.status == ApplicationSubscriptionStatus.CONFIRMED
    assert subscription.confirmed_at == confirmed_at

    assert as_mock(VerkkokauppaAPIClient.request).call_count == 0
    assert len(outbox) == 0


@patch_method(VerkkokauppaAPIClient.request)
@patch_method(SentryLogger.log_message)
def test_subscription_webhook__second_subscription_for_confirmed_application(
    api_client: APIClient,
    settings: Settings,
    outbox: list[EmailMultiAlternatives],
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
) -> None:
    settings.SEND_EMAILS = True
    as_mock(VerkkokauppaAPIClient.request).return_value = ResponseMock(
        status_code=200,
        json_data=get_subscription_order_response,
    )
    confirmed_at = local_datetime()
    confirmed_subscription_id = uuid.uuid4()
    subscription = create_draft_subscription()
    subscription.status = ApplicationSubscriptionStatus.CONFIRMED
    subscription.subscription_id = confirmed_subscription_id
    subscription.confirmed_at = confirmed_at
    subscription.save(update_fields=["status", "subscription_id", "confirmed_at"])

    with django_capture_on_commit_callbacks(execute=True):
        response = api_client.post(reverse("subscription-list"), data=subscription_created_event, format="json")

    assert response.status_code == 200, response.data
    assert response.data == {"message": "Application subscription is already confirmed with another subscription"}

    subscription = ApplicationSubscription.objects.get(pk=subscription.pk)
    assert subscription.status == ApplicationSubscriptionStatus.CONFIRMED
    assert subscription.subscription_id == confirmed_subscription_id
    assert subscription.confirmed_at == confirmed_at

    assert len(outbox) == 0

    assert as_mock(SentryLogger.log_message).call_count == 1
    assert as_mock(SentryLogger.log_message).call_args.kwargs["level"] == "error"


@patch_method(VerkkokauppaAPIClient.request)
@patch_method(SentryLogger.log_message)
def test_subscription_webhook__cancelled_subscription(api_client: APIClient) -> None:
    as_mock(VerkkokauppaAPIClient.request).return_value = ResponseMock(
        status_code=200,
        json_data=get_subscription_order_response,
    )
    subscription = create_draft_subscription()
    subscription.status = ApplicationSubscriptionStatus.CANCELLED
    subscription.save(update_fields=["status"])

    response = api_client.post(reverse("subscription-list"), data=subscription_created_event, format="json")

    assert response.status_code == 400, response.data
    assert response.data == {
        "message": "Verkkokauppa: Subscription was created for a cancelled application subscription."
    }

    subscription = ApplicationSubscription.objects.get(pk=subscription.pk)
    assert subscription.status == ApplicationSubscriptionStatus.CANCELLED
    assert subscription.subscription_id is None

    assert as_mock(SentryLogger.log_message).call_count == 1


@patch_method(VerkkokauppaAPIClient.request)
@patch_method(SentryLogger.log_message)
def test_subscription_webhook__application_does_not_require_confirmation(api_client: APIClient) -> None:
    as_mock(VerkkokauppaAPIClient.request).return_value = ResponseMock(
        status_code=200,
        json_data=get_subscription_order_response,
    )
    application = create_application_with_price(amount=Decimal(0))
    subscription = ApplicationSubscriptionFactory.create(application=application, remote_id=uuid.UUID(ORDER_ID))

    response = api_client.post(reverse("subscription-list"), data=subscription_created_event, format="json")

    assert response.status_code == 400, response.data
    assert response.data == {
        "message": "Verkkokauppa: Subscription was created for an application that does not require confirmation."
    }

    subscription = ApplicationSubscription.objects.get(pk=subscription.pk)
    assert subscription.status == ApplicationSubscriptionStatus.DRAFT
    assert subscription.subscription_id is None

    assert as_mock(SentryLogger.log_message).call_count == 1


# ── Invalid event ──


@patch_method(VerkkokauppaAPIClient.request)
@patch_method(SentryLogger.log_message)
def test_subscription_webhook__invalid_namespace(api_client: APIClient) -> None:
    subscription = create_draft_subscription()
    data = {**subscription_created_event, "namespace": "other-namespace"}

    response = api_client.post(reverse("subscription-list"), data=data, format="json")

    assert response.status_code == 400, response.data
    assert response.data == {"namespace": ["Invalid namespace: 'other-namespace'"]}

    subscription = ApplicationSubscription.objects.get(pk=subscription.pk)
    assert subscription.status == ApplicationSubscriptionStatus.DRAFT

    assert as_mock(VerkkokauppaAPIClient.request).call_count == 0
    assert as_mock(SentryLogger.log_message).call_count == 1


@patch_method(VerkkokauppaAPIClient.request)
@patch_method(SentryLogger.log_message)
def test_subscription_webhook__unsupported_event_type(api_client: APIClient) -> None:
    subscription = create_draft_subscription()
    data = {**subscription_created_event, "eventType": "SUBSCRIPTION_CANCELLED"}

    response = api_client.post(reverse("subscription-list"), data=data, format="json")

    assert response.status_code == 400, response.data
    assert response.data == {"eventType": ["Unsupported event type: 'SUBSCRIPTION_CANCELLED'"]}

    subscription = ApplicationSubscription.objects.get(pk=subscription.pk)
    assert subscription.status == ApplicationSubscriptionStatus.DRAFT

    assert as_mock(VerkkokauppaAPIClient.request).call_count == 0
    assert as_mock(SentryLogger.log_message).call_count == 1


@patch_method(VerkkokauppaAPIClient.request)
@patch_method(SentryLogger.log_message)
def test_subscription_webhook__unknown_order(api_client: APIClient) -> None:
    response = api_client.post(reverse("subscription-list"), data=subscription_created_event, format="json")

    assert response.status_code == 404, response.data
    assert response.data == {"message": "Application subscription not found"}

    assert as_mock(VerkkokauppaAPIClient.request).call_count == 0
    assert as_mock(SentryLogger.log_message).call_count == 1


# ── Webshop order ──


@patch_method(VerkkokauppaAPIClient.request)
@patch_method(SentryLogger.log_message)
def test_subscription_webhook__order_has_no_subscription_yet(api_client: APIClient) -> None:
    order_response = {**get_subscription_order_response, "subscriptionId": None}
    as_mock(VerkkokauppaAPIClient.request).return_value = ResponseMock(status_code=200, json_data=order_response)
    subscription = create_draft_subscription()

    response = api_client.post(reverse("subscription-list"), data=subscription_created_event, format="json")

    assert response.status_code == 409, response.data
    assert response.data == {"message": "Order is not linked to a subscription yet"}

    subscription = ApplicationSubscription.objects.get(pk=subscription.pk)
    assert subscription.status == ApplicationSubscriptionStatus.DRAFT
    assert subscription.subscription_id is None

    assert as_mock(VerkkokauppaAPIClient.request).call_count == 1
    assert as_mock(SentryLogger.log_message).call_count == 1


@patch_method(VerkkokauppaAPIClient.request)
@patch_method(SentryLogger.log_message)
def test_subscription_webhook__order_has_another_subscription(api_client: APIClient) -> None:
    order_response = {**get_subscription_order_response, "subscriptionId": str(uuid.uuid4())}
    as_mock(VerkkokauppaAPIClient.request).return_value = ResponseMock(status_code=200, json_data=order_response)
    subscription = create_draft_subscription()

    response = api_client.post(reverse("subscription-list"), data=subscription_created_event, format="json")

    assert response.status_code == 400, response.data
    assert response.data == {"message": "Subscription ID does not match the subscription ID of the order"}

    subscription = ApplicationSubscription.objects.get(pk=subscription.pk)
    assert subscription.status == ApplicationSubscriptionStatus.DRAFT

    assert as_mock(SentryLogger.log_message).call_count == 1


@patch_method(VerkkokauppaAPIClient.request)
@patch_method(SentryLogger.log_message)
def test_subscription_webhook__order_not_found_from_webshop(api_client: APIClient) -> None:
    as_mock(VerkkokauppaAPIClient.request).return_value = ResponseMock(
        status_code=404,
        json_data={"errors": [{"code": "order-not-found", "message": "Order not found"}]},
    )
    subscription = create_draft_subscription()

    response = api_client.post(reverse("subscription-list"), data=subscription_created_event, format="json")

    assert response.status_code == 404, response.data
    assert response.data == {"message": "Order not found from verkkokauppa"}

    subscription = ApplicationSubscription.objects.get(pk=subscription.pk)
    assert subscription.status == ApplicationSubscriptionStatus.DRAFT

    assert as_mock(SentryLogger.log_message).call_count == 1


@patch_method(VerkkokauppaAPIClient.request)
@patch_method(SentryLogger.log_message)
@patch_method(SentryLogger.log_exception)
def test_subscription_webhook__webshop_error(api_client: APIClient) -> None:
    as_mock(VerkkokauppaAPIClient.request).return_value = ResponseMock(
        status_code=500,
        json_data={"errors": [{"code": "failed-to-get-order", "message": "Failed to get order"}]},
    )
    subscription = create_draft_subscription()

    response = api_client.post(reverse("subscription-list"), data=subscription_created_event, format="json")

    assert response.status_code == 500, response.data
    assert response.data == {"message": "Could not get order from verkkokauppa"}

    subscription = ApplicationSubscription.objects.get(pk=subscription.pk)
    assert subscription.status == ApplicationSubscriptionStatus.DRAFT

    assert as_mock(SentryLogger.log_message).call_count == 2
