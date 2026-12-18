import re
import uuid
from typing import TYPE_CHECKING

import pytest
from django.urls import reverse
from django.utils.html import escape
from freezegun import freeze_time

from tilavarauspalvelu.enums import ApplicationSubscriptionStatus
from tilavarauspalvelu.integrations.sentry import SentryLogger
from utils.date_utils import local_datetime

from tests.factories import ApplicationSubscriptionFactory
from tests.helpers import as_mock, patch_method
from tests.test_rest_api.helpers import confirm_url, create_application

if TYPE_CHECKING:
    from django.test import Client
    from pytest_django import Settings
    from rest_framework.test import APIClient

pytestmark = [
    pytest.mark.django_db,
    pytest.mark.urls("tests.test_rest_api.helpers"),
]


# ── Helpers ──


@pytest.fixture(autouse=True)
def mock_verkkokauppa(settings: Settings) -> None:
    settings.CORS_ALLOWED_ORIGINS = ["https://fake.varaamo.hel.fi"]
    settings.MOCK_VERKKOKAUPPA_API_ENABLED = True
    settings.MOCK_VERKKOKAUPPA_FRONTEND_URL = "https://fake.varaamo.hel.fi"


# ── Application subscription ──


@freeze_time("2024-01-01T12:00:00+02:00")
def test_mock_checkout__application_subscription__shows_application(client: Client) -> None:
    application = create_application()
    subscription = ApplicationSubscriptionFactory.create(application=application)

    url = reverse("mock_verkkokauppa:checkout", args=[subscription.remote_id])
    response = client.get(url)

    assert response.status_code == 200

    content = response.content.decode()
    order_block = re.search(r"<div>\s*<h1>.*?</div>", content, flags=re.DOTALL)
    assert order_block is not None
    order_block_lines = [line.strip() for line in order_block.group(0).splitlines() if line.strip()]
    assert order_block_lines == [
        "<div>",
        "<h1>Mock Verkkokauppa Checkout</h1>",
        f"<p>Order UUID: {subscription.remote_id}</p>",
        "<p>Subscription Status: DRAFT</p>",
        f"<p>Application ID: {application.pk}</p>",
        f"<p>Application Applicant: {escape(application.applicant)}</p>",
        "<p>Application Price: 10,00€</p>",
        "</div>",
    ]


@freeze_time("2024-01-01T12:00:00+02:00")
def test_mock_checkout__application_subscription__success_confirms_application(
    api_client: APIClient,
    client: Client,
) -> None:
    application = create_application()

    api_client.force_login(application.user)
    confirm_response = api_client.get(confirm_url(application))
    checkout_url = confirm_response["Location"].removesuffix("?lang=fi")

    response = client.post(checkout_url, data={"payment_success": ""})

    application.refresh_from_db()
    subscription = application.subscription
    assert response.status_code == 302
    assert response["Location"] == f"https://fake.varaamo.hel.fi/success?orderId={subscription.remote_id}"
    assert subscription.status == ApplicationSubscriptionStatus.CONFIRMED
    assert subscription.subscription_id is not None
    assert subscription.confirmed_at == local_datetime()


@freeze_time("2024-01-01T12:00:00+02:00")
def test_mock_checkout__application_subscription__cancel_keeps_application_unconfirmed(
    api_client: APIClient,
    client: Client,
) -> None:
    application = create_application()

    api_client.force_login(application.user)
    confirm_response = api_client.get(confirm_url(application))
    checkout_url = confirm_response["Location"].removesuffix("?lang=fi")

    response = client.post(checkout_url, data={"payment_cancelled": ""})

    application.refresh_from_db()
    subscription = application.subscription
    assert response.status_code == 302
    assert response["Location"] == f"https://fake.varaamo.hel.fi/reservation/cancel?orderId={subscription.remote_id}"
    assert subscription.status == ApplicationSubscriptionStatus.DRAFT
    assert subscription.confirmed_at is None


@freeze_time("2024-01-01T12:00:00+02:00")
def test_mock_checkout__application_subscription__success_for_cancelled_subscription(client: Client) -> None:
    application = create_application()
    subscription = ApplicationSubscriptionFactory.create(
        application=application,
        status=ApplicationSubscriptionStatus.CANCELLED,
    )

    url = reverse("mock_verkkokauppa:checkout", args=[subscription.remote_id])
    response = client.post(url, data={"payment_success": ""})

    assert response.status_code == 400

    subscription.refresh_from_db()
    assert subscription.status == ApplicationSubscriptionStatus.CANCELLED


@freeze_time("2024-01-01T12:00:00+02:00")
def test_mock_checkout__application_subscription__success_after_deadline(client: Client) -> None:
    application = create_application(confirmation_deadline=local_datetime(2024, 1, 1, 12))
    subscription = ApplicationSubscriptionFactory.create(application=application)

    url = reverse("mock_verkkokauppa:checkout", args=[subscription.remote_id])
    response = client.post(url, data={"payment_success": ""})

    assert response.status_code == 400
    assert response.content.decode() == "Order has expired."

    subscription.refresh_from_db()
    assert subscription.status == ApplicationSubscriptionStatus.DRAFT
    assert subscription.confirmed_at is None


@freeze_time("2024-01-01T12:00:00+02:00")
@patch_method(SentryLogger.log_message)
def test_mock_checkout__application_subscription__success_for_confirmed_subscription(client: Client) -> None:
    application = create_application()
    subscription_id = uuid.uuid4()
    confirmed_at = local_datetime(2023, 12, 31, 12)
    subscription = ApplicationSubscriptionFactory.create(
        application=application,
        status=ApplicationSubscriptionStatus.CONFIRMED,
        subscription_id=subscription_id,
        confirmed_at=confirmed_at,
    )

    url = reverse("mock_verkkokauppa:checkout", args=[subscription.remote_id])
    response = client.post(url, data={"payment_success": ""})

    assert response.status_code == 400
    assert response.content.decode() == "Order is already paid."

    subscription.refresh_from_db()
    assert subscription.status == ApplicationSubscriptionStatus.CONFIRMED
    assert subscription.subscription_id == subscription_id
    assert subscription.confirmed_at == confirmed_at

    assert as_mock(SentryLogger.log_message).call_count == 0


def test_mock_checkout__order_not_found(client: Client) -> None:
    url = reverse("mock_verkkokauppa:checkout", args=["a3fbd5b0-9e5a-4bb7-a6ed-07e1e0b6d4f2"])
    response = client.get(url)

    assert response.status_code == 404
