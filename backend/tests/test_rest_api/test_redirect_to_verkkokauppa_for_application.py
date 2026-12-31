import datetime
import re
import uuid
from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
from django.urls import reverse
from freezegun import freeze_time

from tilavarauspalvelu.enums import ApplicationSubscriptionStatus, Language, ReservationStateChoice
from tilavarauspalvelu.integrations.sentry import SentryLogger
from tilavarauspalvelu.integrations.verkkokauppa.verkkokauppa_api_client import VerkkokauppaAPIClient
from tilavarauspalvelu.models import ApplicationSubscription
from utils.date_utils import local_datetime, utc_datetime
from utils.utils import get_query_params, update_query_params

from tests.factories import (
    ApplicationSectionFactory,
    ApplicationSubscriptionFactory,
    ReservationFactory,
    ReservationSeriesFactory,
    UserFactory,
)
from tests.factories.application import ApplicationBuilder
from tests.helpers import (
    ResponseMock,
    as_mock,
    create_order_validation_error_response,
    create_subscription_order_response,
    patch_method,
)
from tests.test_rest_api.helpers import (
    CONFIRMATION_DEADLINE,
    confirm_url,
    create_application,
    mock_checkout_url_pattern,
)

if TYPE_CHECKING:
    from pytest_django import Settings
    from rest_framework.test import APIClient

    from tilavarauspalvelu.models import Application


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


def create_application_with_reservations(
    *, states_by_begins_at: dict[datetime.datetime, ReservationStateChoice]
) -> Application:
    application = (
        ApplicationBuilder()
        .results_sent(sections=False)
        .create(
            application_round__confirmation_deadline=CONFIRMATION_DEADLINE,
            application_round__sent_at=local_datetime(),
        )
    )
    section = ApplicationSectionFactory.create(application=application)
    series = ReservationSeriesFactory.create(allocated_time_slot__reservation_unit_option__application_section=section)
    for begins_at, state in states_by_begins_at.items():
        ReservationFactory.create(
            reservation_series=series,
            state=state,
            begins_at=begins_at,
            ends_at=begins_at + datetime.timedelta(hours=1),
            price_lines__amount=Decimal(10),
        )
    return application


# ── Confirm application ──


@freeze_time("2024-01-01T12:00:00+02:00")
def test_confirm_application__creates_subscription_and_redirects_to_checkout(api_client: APIClient) -> None:
    application = create_application()
    application.user.preferred_language = Language.SV
    application.user.save(update_fields=["preferred_language"])

    api_client.force_login(application.user)
    response = api_client.get(confirm_url(application))

    assert response.status_code == 302
    match = re.fullmatch(mock_checkout_url_pattern(path=r"paymentmethod\?lang=fi"), response["Location"])
    assert match is not None

    application.refresh_from_db()
    subscription = application.subscription
    assert str(subscription.remote_id) == match["order_uuid"]
    assert subscription.status == ApplicationSubscriptionStatus.DRAFT
    assert subscription.language == Language.SV
    assert subscription.subscription_id is None
    assert subscription.confirmed_at is None
    assert re.fullmatch(mock_checkout_url_pattern(), subscription.checkout_url)
    assert subscription.expires_at == CONFIRMATION_DEADLINE


@freeze_time("2024-01-01T12:00:00+02:00")
def test_confirm_application__second_click_uses_same_subscription(api_client: APIClient) -> None:
    application = create_application()

    api_client.force_login(application.user)
    first_response = api_client.get(confirm_url(application))
    second_response = api_client.get(confirm_url(application))

    assert first_response.status_code == 302
    assert second_response.status_code == 302
    assert second_response["Location"] == first_response["Location"]

    application.refresh_from_db()
    assert application.subscription.status == ApplicationSubscriptionStatus.DRAFT


@freeze_time("2024-01-01T12:00:00+02:00")
def test_confirm_application__draft_subscription_without_checkout_url_gets_new_order(api_client: APIClient) -> None:
    application = create_application()
    old_subscription = ApplicationSubscriptionFactory.create(application=application, checkout_url="")

    api_client.force_login(application.user)
    response = api_client.get(confirm_url(application))

    assert response.status_code == 302
    match = re.fullmatch(mock_checkout_url_pattern(path=r"paymentmethod\?lang=fi"), response["Location"])
    assert match is not None

    subscription = ApplicationSubscription.objects.get(application=application)
    assert subscription.pk == old_subscription.pk
    assert str(subscription.remote_id) == match["order_uuid"]
    assert subscription.remote_id != old_subscription.remote_id
    assert re.fullmatch(mock_checkout_url_pattern(), subscription.checkout_url)
    assert subscription.expires_at == CONFIRMATION_DEADLINE
    assert subscription.status == ApplicationSubscriptionStatus.DRAFT


@freeze_time("2024-01-01T12:00:00+02:00")
def test_confirm_application__draft_subscription_for_moved_deadline_gets_new_order(api_client: APIClient) -> None:
    application = create_application()
    old_subscription = ApplicationSubscriptionFactory.create(
        application=application,
        checkout_url="https://fake.varaamo.hel.fi/checkout",
        expires_at=local_datetime(2024, 1, 10, 23, 59),
    )

    api_client.force_login(application.user)
    response = api_client.get(confirm_url(application))

    assert response.status_code == 302
    match = re.fullmatch(mock_checkout_url_pattern(path=r"paymentmethod\?lang=fi"), response["Location"])
    assert match is not None

    subscription = ApplicationSubscription.objects.get(application=application)
    assert subscription.pk == old_subscription.pk
    assert str(subscription.remote_id) == match["order_uuid"]
    assert subscription.remote_id != old_subscription.remote_id
    assert re.fullmatch(mock_checkout_url_pattern(), subscription.checkout_url)
    assert subscription.expires_at == CONFIRMATION_DEADLINE
    assert subscription.status == ApplicationSubscriptionStatus.DRAFT


@freeze_time("2024-01-01T12:00:00+02:00")
def test_confirm_application__application_not_found(api_client: APIClient) -> None:
    url = reverse("verkkokauppa_confirm_application", kwargs={"pk": 0})
    url = update_query_params(url, redirect_on_error="https://fake.varaamo.hel.fi")

    api_client.force_login(UserFactory.create())
    response = api_client.get(url)

    assert response.status_code == 302
    assert get_query_params(response["Location"]) == {
        "error_message": "Application not found",
        "error_code": "APPLICATION_NOT_FOUND",
    }


@freeze_time("2024-01-01T12:00:00+02:00")
def test_confirm_application__application_not_owned_by_user(api_client: APIClient) -> None:
    application = create_application()

    api_client.force_login(UserFactory.create())
    response = api_client.get(confirm_url(application))

    assert response.status_code == 302
    assert get_query_params(response["Location"]) == {
        "error_message": "Application is not owned by the requesting user",
        "error_code": "APPLICATION_NOT_OWNED_BY_USER",
    }

    application.refresh_from_db()
    assert not hasattr(application, "subscription")


@freeze_time("2024-01-01T12:00:00+02:00")
def test_confirm_application__anonymous_user(api_client: APIClient) -> None:
    application = create_application()

    response = api_client.get(confirm_url(application))

    assert response.status_code == 302
    assert get_query_params(response["Location"]) == {
        "error_message": "Application is not owned by the requesting user",
        "error_code": "APPLICATION_NOT_OWNED_BY_USER",
    }

    application.refresh_from_db()
    assert not hasattr(application, "subscription")


@freeze_time("2024-01-01T12:00:00+02:00")
def test_confirm_application__results_not_sent(api_client: APIClient) -> None:
    application = create_application(round_results_sent=False)

    api_client.force_login(application.user)
    response = api_client.get(confirm_url(application))

    assert response.status_code == 302
    assert get_query_params(response["Location"]) == {
        "error_message": "The results of the application have not been sent",
        "error_code": "APPLICATION_RESULTS_NOT_SENT",
    }


@freeze_time("2024-01-01T12:00:00+02:00")
def test_confirm_application__application_does_not_require_confirmation(api_client: APIClient) -> None:
    application = create_application(amount=Decimal(0))

    api_client.force_login(application.user)
    response = api_client.get(confirm_url(application))

    assert response.status_code == 302
    assert get_query_params(response["Location"]) == {
        "error_message": "Application does not require confirmation",
        "error_code": "APPLICATION_DOES_NOT_REQUIRE_CONFIRMATION",
    }


@freeze_time("2024-01-01T12:00:00+02:00")
def test_confirm_application__application_already_confirmed(api_client: APIClient) -> None:
    application = create_application()
    ApplicationSubscriptionFactory.create(
        application=application,
        status=ApplicationSubscriptionStatus.CONFIRMED,
        subscription_id="a3fbd5b0-9e5a-4bb7-a6ed-07e1e0b6d4f2",
        confirmed_at=local_datetime(),
        checkout_url="https://fake.varaamo.hel.fi/checkout",
    )

    api_client.force_login(application.user)
    response = api_client.get(confirm_url(application))

    assert response.status_code == 302
    assert get_query_params(response["Location"]) == {
        "error_message": "Application has already been confirmed",
        "error_code": "APPLICATION_ALREADY_CONFIRMED",
    }


@freeze_time("2024-01-01T12:00:00+02:00")
def test_confirm_application__application_subscription_cancelled(api_client: APIClient) -> None:
    application = create_application()
    ApplicationSubscriptionFactory.create(
        application=application,
        status=ApplicationSubscriptionStatus.CANCELLED,
        checkout_url="https://fake.varaamo.hel.fi/checkout",
    )

    api_client.force_login(application.user)
    response = api_client.get(confirm_url(application))

    assert response.status_code == 302
    assert get_query_params(response["Location"]) == {
        "error_message": "The confirmation of the application has been cancelled",
        "error_code": "APPLICATION_SUBSCRIPTION_CANCELLED",
    }


@freeze_time("2024-01-01T12:00:00+02:00")
def test_confirm_application__application_round_has_no_confirmation_deadline(api_client: APIClient) -> None:
    application = create_application(confirmation_deadline=None)

    api_client.force_login(application.user)
    response = api_client.get(confirm_url(application))

    assert response.status_code == 302
    assert get_query_params(response["Location"]) == {
        "error_message": "Application round has no confirmation deadline",
        "error_code": "APPLICATION_ROUND_CONFIRMATION_DEADLINE_MISSING",
    }


@freeze_time("2024-01-15T23:59:00+02:00")
def test_confirm_application__confirmation_deadline_passed(api_client: APIClient) -> None:
    application = create_application(confirmation_deadline=local_datetime(2024, 1, 15, 23, 59))

    api_client.force_login(application.user)
    response = api_client.get(confirm_url(application))

    assert response.status_code == 302
    assert get_query_params(response["Location"]) == {
        "error_message": "Application can no longer be confirmed since its confirmation deadline has passed",
        "error_code": "APPLICATION_CONFIRMATION_DEADLINE_PASSED",
    }


@freeze_time("2024-01-15T23:59:00+02:00")
def test_confirm_application__confirmation_deadline_passed__existing_subscription(api_client: APIClient) -> None:
    application = create_application(confirmation_deadline=local_datetime(2024, 1, 15, 23, 59))
    ApplicationSubscriptionFactory.create(application=application, checkout_url="https://fake.varaamo.hel.fi/checkout")

    api_client.force_login(application.user)
    response = api_client.get(confirm_url(application))

    assert response.status_code == 302
    assert get_query_params(response["Location"]) == {
        "error_message": "Application can no longer be confirmed since its confirmation deadline has passed",
        "error_code": "APPLICATION_CONFIRMATION_DEADLINE_PASSED",
    }


@freeze_time("2024-01-15T23:58:59+02:00")
def test_confirm_application__confirmation_deadline_not_yet_passed(api_client: APIClient) -> None:
    application = create_application(confirmation_deadline=local_datetime(2024, 1, 15, 23, 59))

    api_client.force_login(application.user)
    response = api_client.get(confirm_url(application))

    assert response.status_code == 302
    assert re.fullmatch(mock_checkout_url_pattern(path=r"paymentmethod\?lang=fi"), response["Location"])


# ── Real webshop ──


@freeze_time("2024-01-01T12:00:00+02:00")
@patch_method(VerkkokauppaAPIClient.request)
def test_confirm_application__subscription_orders_not_enabled(api_client: APIClient, settings: Settings) -> None:
    settings.MOCK_VERKKOKAUPPA_API_ENABLED = False
    settings.VERKKOKAUPPA_SUBSCRIPTION_ORDERS_ENABLED = False
    application = create_application()

    api_client.force_login(application.user)
    response = api_client.get(confirm_url(application))

    assert response.status_code == 302
    assert get_query_params(response["Location"]) == {
        "error_message": "Subscription for application could not be created in verkkokauppa",
        "error_code": "APPLICATION_SUBSCRIPTION_CREATION_FAILED",
    }

    application.refresh_from_db()
    assert not hasattr(application, "subscription")

    assert as_mock(VerkkokauppaAPIClient.request).call_count == 0


@freeze_time("2024-01-01T12:00:00+02:00")
@patch_method(VerkkokauppaAPIClient.request)
def test_confirm_application__draft_subscription_for_moved_deadline__old_order_valid(
    api_client: APIClient,
    settings: Settings,
) -> None:
    settings.MOCK_VERKKOKAUPPA_API_ENABLED = False
    settings.VERKKOKAUPPA_SUBSCRIPTION_ORDERS_ENABLED = True
    application = create_application()
    old_subscription = ApplicationSubscriptionFactory.create(
        application=application,
        checkout_url="https://fake.varaamo.hel.fi/checkout",
        expires_at=local_datetime(2024, 1, 10, 23, 59),
    )

    api_client.force_login(application.user)
    response = api_client.get(confirm_url(application))

    assert response.status_code == 302
    assert response["Location"].startswith("https://fake.varaamo.hel.fi/checkout/paymentmethod")

    subscription = ApplicationSubscription.objects.get(application=application)
    assert subscription.remote_id == old_subscription.remote_id
    assert subscription.checkout_url == "https://fake.varaamo.hel.fi/checkout"
    assert subscription.expires_at == local_datetime(2024, 1, 10, 23, 59)

    assert as_mock(VerkkokauppaAPIClient.request).call_count == 0


@freeze_time("2024-01-11T12:00:00+02:00")
@patch_method(VerkkokauppaAPIClient.request)
def test_confirm_application__draft_subscription_for_moved_deadline__old_order_expired(
    api_client: APIClient,
    settings: Settings,
) -> None:
    settings.MOCK_VERKKOKAUPPA_API_ENABLED = False
    settings.VERKKOKAUPPA_SUBSCRIPTION_ORDERS_ENABLED = True
    application = create_application()
    old_subscription = ApplicationSubscriptionFactory.create(
        application=application,
        checkout_url="https://fake.varaamo.hel.fi/checkout",
        expires_at=local_datetime(2024, 1, 10, 23, 59),
    )

    api_client.force_login(application.user)
    response = api_client.get(confirm_url(application))

    assert response.status_code == 302
    assert get_query_params(response["Location"]) == {
        "error_message": "The earlier subscription order of the application cannot be replaced",
        "error_code": "APPLICATION_SUBSCRIPTION_CREATION_FAILED",
    }

    subscription = ApplicationSubscription.objects.get(application=application)
    assert subscription.remote_id == old_subscription.remote_id
    assert subscription.checkout_url == "https://fake.varaamo.hel.fi/checkout"
    assert subscription.expires_at == local_datetime(2024, 1, 10, 23, 59)

    assert as_mock(VerkkokauppaAPIClient.request).call_count == 0


@freeze_time("2024-01-01T12:00:00+02:00")
@patch_method(
    VerkkokauppaAPIClient.request,
    return_value=ResponseMock(status_code=400, json_data=create_order_validation_error_response),
)
@patch_method(SentryLogger.log_exception)
def test_confirm_application__subscription_creation_failed(api_client: APIClient, settings: Settings) -> None:
    settings.MOCK_VERKKOKAUPPA_API_ENABLED = False
    settings.VERKKOKAUPPA_SUBSCRIPTION_ORDERS_ENABLED = True
    application = create_application()

    api_client.force_login(application.user)
    response = api_client.get(confirm_url(application))

    assert response.status_code == 302
    assert get_query_params(response["Location"]) == {
        "error_message": "Subscription for application could not be created in verkkokauppa",
        "error_code": "APPLICATION_SUBSCRIPTION_CREATION_FAILED",
    }

    application.refresh_from_db()
    assert not hasattr(application, "subscription")

    assert as_mock(SentryLogger.log_exception).call_count == 1


@freeze_time("2024-01-01T12:00:00+02:00")
@patch_method(
    VerkkokauppaAPIClient.request,
    return_value=ResponseMock(status_code=201, json_data=create_subscription_order_response),
)
def test_confirm_application__creates_subscription_order_in_webshop(api_client: APIClient, settings: Settings) -> None:
    settings.MOCK_VERKKOKAUPPA_API_ENABLED = False
    settings.VERKKOKAUPPA_SUBSCRIPTION_ORDERS_ENABLED = True
    settings.VERKKOKAUPPA_NEW_LOGIN = True
    settings.VERKKOKAUPPA_NAMESPACE = "tilanvaraus"
    application = create_application_with_reservations(
        states_by_begins_at={local_datetime(2024, 2, 5, 18, 0): ReservationStateChoice.CONFIRMED},
    )

    application.user.uuid = uuid.UUID("736a63a0-9644-4d47-8ae3-cdf0535e45ec")
    application.user.first_name = "Testi"
    application.user.last_name = "Testaaja"
    application.user.email = "testi.testaaja@example.com"
    application.user.preferred_language = Language.SV
    application.user.save(update_fields=["uuid", "first_name", "last_name", "email", "preferred_language"])

    # The deadline is on 2024-01-15 in UTC, but on 2024-01-16 in local time.
    application.application_round.confirmation_deadline = utc_datetime(2024, 1, 15, 22, 30)
    application.application_round.save(update_fields=["confirmation_deadline"])

    api_client.force_login(application.user)
    response = api_client.get(confirm_url(application))

    assert response.status_code == 302
    assert response["Location"] == (
        "https://checkout-test.test.hel.ninja/profile/57869a32-4243-3c78-8289-3427d7cf3abb/paymentmethod?lang=fi"
    )

    request_json = as_mock(VerkkokauppaAPIClient.request).call_args.kwargs["json"]
    assert request_json == {
        "namespace": "tilanvaraus",
        "user": "736a63a0-9644-4d47-8ae3-cdf0535e45ec",
        "language": "sv",
        "type": "subscription",
        "invoicingDate": "2024-02-29",
        "lastValidPurchaseDateTime": "2024-01-16T00:30:00",
        "items": [],
        "customer": {
            "firstName": "Testi",
            "lastName": "Testaaja",
            "email": "testi.testaaja@example.com",
            "phone": "",
        },
    }

    subscription = ApplicationSubscription.objects.get(application=application)
    assert subscription.remote_id == uuid.UUID("57869a32-4243-3c78-8289-3427d7cf3abb")
    assert subscription.checkout_url == (
        "https://checkout-test.test.hel.ninja/profile/57869a32-4243-3c78-8289-3427d7cf3abb"
    )
    assert subscription.expires_at == application.application_round.confirmation_deadline
    assert subscription.status == ApplicationSubscriptionStatus.DRAFT


@freeze_time("2024-01-01T12:00:00+02:00")
@patch_method(
    VerkkokauppaAPIClient.request,
    return_value=ResponseMock(status_code=201, json_data=create_subscription_order_response),
)
def test_confirm_application__invoicing_date_is_last_day_of_first_month(
    api_client: APIClient,
    settings: Settings,
) -> None:
    settings.MOCK_VERKKOKAUPPA_API_ENABLED = False
    settings.VERKKOKAUPPA_SUBSCRIPTION_ORDERS_ENABLED = True
    application = create_application_with_reservations(
        states_by_begins_at={
            local_datetime(2024, 1, 29, 18, 0): ReservationStateChoice.CANCELLED,
            # 2024-01-31 22:30 in UTC, which is February in local time.
            local_datetime(2024, 2, 1, 0, 30): ReservationStateChoice.CONFIRMED,
            local_datetime(2024, 3, 4, 18, 0): ReservationStateChoice.CONFIRMED,
        },
    )

    api_client.force_login(application.user)
    response = api_client.get(confirm_url(application))

    assert response.status_code == 302

    request_json = as_mock(VerkkokauppaAPIClient.request).call_args.kwargs["json"]
    assert request_json["invoicingDate"] == "2024-02-29"
