import datetime
import uuid
from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
from django.urls import reverse

from tilavarauspalvelu.enums import OrderStatus, PaymentType, ReservationStateChoice, ReservationTypeChoice
from tilavarauspalvelu.integrations.verkkokauppa.order.exceptions import CreateOrderError
from tilavarauspalvelu.integrations.verkkokauppa.verkkokauppa_api_client import VerkkokauppaAPIClient
from utils.date_utils import local_date, local_datetime, next_hour, utc_datetime
from utils.utils import get_query_params, update_query_params

from tests.factories import OrderFactory, PaymentMerchantFactory, ReservationFactory, ReservationUnitFactory
from tests.helpers import as_mock, freeze_time, patch_method

if TYPE_CHECKING:
    from pytest_django import Settings
    from rest_framework.test import APIClient

pytestmark = [
    pytest.mark.django_db,
]


@patch_method(VerkkokauppaAPIClient.create_order)
def test_redirect_to_verkkokauppa__success(api_client: APIClient, settings: Settings) -> None:
    settings.CORS_ALLOWED_ORIGINS = ["https://fake.varaamo.hel.fi"]

    order = OrderFactory.create()
    as_mock(VerkkokauppaAPIClient.create_order).return_value = order

    reservation = ReservationFactory.create_with_pending_payment()

    url = reverse("verkkokauppa_pending_reservation", kwargs={"pk": reservation.pk})
    url = update_query_params(url, redirect_on_error="https://fake.varaamo.hel.fi", lang="en")

    api_client.force_login(reservation.user)
    response = api_client.get(url)

    assert response.status_code == 302
    assert response["Location"] == "https://checkout.url/paymentmethod?lang=en"


@patch_method(VerkkokauppaAPIClient.create_order)
def test_redirect_to_verkkokauppa__uses_tax_rate_of_payment_date(api_client: APIClient, settings: Settings) -> None:
    settings.CORS_ALLOWED_ORIGINS = ["https://fake.varaamo.hel.fi"]

    order = OrderFactory.create()
    as_mock(VerkkokauppaAPIClient.create_order).return_value = order

    reservation = ReservationFactory.create_with_pending_payment(price_lines__tax_percentage=Decimal(24))

    url = reverse("verkkokauppa_pending_reservation", kwargs={"pk": reservation.pk})
    url = update_query_params(url, redirect_on_error="https://fake.varaamo.hel.fi", lang="en")

    api_client.force_login(reservation.user)
    response = api_client.get(url)

    assert response.status_code == 302

    reservation.refresh_from_db()
    assert reservation.price_lines.get().tax_percentage == Decimal("25.5")

    payment_order = reservation.payment_order
    assert payment_order.price_net == Decimal("9.88")
    assert payment_order.price_vat == Decimal("2.52")
    assert payment_order.price_total == Decimal("12.4")


def test_redirect_to_verkkokauppa__no_redirect_on_error(api_client: APIClient, settings: Settings) -> None:
    settings.CORS_ALLOWED_ORIGINS = ["https://fake.varaamo.hel.fi"]

    reservation = ReservationFactory.create_with_pending_payment()

    url = reverse("verkkokauppa_pending_reservation", kwargs={"pk": reservation.pk})

    api_client.force_login(reservation.user)
    response = api_client.get(url)

    assert response.status_code == 400
    assert response.json() == {
        "detail": "Request should include a 'redirect_on_error' parameter for error handling.",
        "code": "REDIRECT_ON_ERROR_MISSING",
    }


def test_redirect_to_verkkokauppa__not_allowed_redirect_on_error(api_client: APIClient, settings: Settings) -> None:
    settings.CORS_ALLOWED_ORIGINS = ["https://real.varaamo.hel.fi"]

    reservation = ReservationFactory.create_with_pending_payment()

    url = reverse("verkkokauppa_pending_reservation", kwargs={"pk": reservation.pk})
    url = update_query_params(url, redirect_on_error="https://fake.varaamo.hel.fi", lang="en")

    api_client.force_login(reservation.user)
    response = api_client.get(url)

    assert response.status_code == 400
    assert response.json() == {
        "detail": "The 'redirect_on_error' parameter points to an origin that is not allowed.",
        "code": "REDIRECT_ON_ERROR_ORIGIN_NOT_ALLOWED",
    }


def test_redirect_to_verkkokauppa__redirect_on_error_not_url(api_client: APIClient, settings: Settings) -> None:
    settings.CORS_ALLOWED_ORIGINS = ["https://fake.varaamo.hel.fi"]

    reservation = ReservationFactory.create_with_pending_payment()

    url = reverse("verkkokauppa_pending_reservation", kwargs={"pk": reservation.pk})
    url = update_query_params(url, redirect_on_error="foo")

    api_client.force_login(reservation.user)
    response = api_client.get(url)

    assert response.status_code == 400
    assert response.json() == {
        "detail": "The 'redirect_on_error' parameter should be a valid URL.",
        "code": "REDIRECT_ON_ERROR_INVALID",
    }


@patch_method(VerkkokauppaAPIClient.create_order)
def test_redirect_to_verkkokauppa__redirect_on_error_from_referer(api_client: APIClient, settings: Settings) -> None:
    settings.CORS_ALLOWED_ORIGINS = ["https://fake.varaamo.hel.fi"]

    order = OrderFactory.create()
    as_mock(VerkkokauppaAPIClient.create_order).return_value = order

    reservation = ReservationFactory.create_with_pending_payment()

    url = reverse("verkkokauppa_pending_reservation", kwargs={"pk": reservation.pk})

    api_client.force_login(reservation.user)
    response = api_client.get(url, headers={"Referer": "https://fake.varaamo.hel.fi"})

    assert response.status_code == 302
    assert response["Location"] == "https://checkout.url/paymentmethod"


def test_redirect_to_verkkokauppa__reservation_not_found(api_client: APIClient, settings: Settings) -> None:
    settings.CORS_ALLOWED_ORIGINS = ["https://fake.varaamo.hel.fi"]

    url = reverse("verkkokauppa_pending_reservation", kwargs={"pk": 0})
    url = update_query_params(url, redirect_on_error="https://fake.varaamo.hel.fi")

    response = api_client.get(url)

    query_params = get_query_params(response["Location"])

    assert response.status_code == 302
    assert query_params == {
        "error_message": "Reservation not found",
        "error_code": "RESERVATION_NOT_FOUND",
    }


def test_redirect_to_verkkokauppa__reservation_user_not_request_user(api_client: APIClient, settings: Settings) -> None:
    settings.CORS_ALLOWED_ORIGINS = ["https://fake.varaamo.hel.fi"]

    reservation = ReservationFactory.create_with_pending_payment()

    url = reverse("verkkokauppa_pending_reservation", kwargs={"pk": reservation.pk})
    url = update_query_params(url, redirect_on_error="https://fake.varaamo.hel.fi")

    response = api_client.get(url)

    query_params = get_query_params(response["Location"])

    assert response.status_code == 302
    assert query_params == {
        "error_message": "Reservation is not owned by the requesting user",
        "error_code": "RESERVATION_NOT_OWNED_BY_USER",
    }


def test_redirect_to_verkkokauppa__reservation_not_confirmed(api_client: APIClient, settings: Settings) -> None:
    settings.CORS_ALLOWED_ORIGINS = ["https://fake.varaamo.hel.fi"]

    reservation = ReservationFactory.create_with_pending_payment(
        state=ReservationStateChoice.REQUIRES_HANDLING,
    )

    url = reverse("verkkokauppa_pending_reservation", kwargs={"pk": reservation.pk})
    url = update_query_params(url, redirect_on_error="https://fake.varaamo.hel.fi")

    api_client.force_login(reservation.user)
    response = api_client.get(url)

    query_params = get_query_params(response["Location"])

    assert response.status_code == 302
    assert query_params == {
        "error_message": "Reservation is not confirmed",
        "error_code": "RESERVATION_NOT_CONFIRMED",
    }


def test_redirect_to_verkkokauppa__reservation_no_payment_order(api_client: APIClient, settings: Settings) -> None:
    settings.CORS_ALLOWED_ORIGINS = ["https://fake.varaamo.hel.fi"]

    begin = next_hour(plus_hours=1)

    reservation_unit = ReservationUnitFactory.create()
    reservation = ReservationFactory.create(
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.NORMAL,
        begins_at=begin,
        ends_at=begin + datetime.timedelta(hours=1),
        reservation_unit=reservation_unit,
        payment_order=None,
    )

    url = reverse("verkkokauppa_pending_reservation", kwargs={"pk": reservation.pk})
    url = update_query_params(url, redirect_on_error="https://fake.varaamo.hel.fi")

    api_client.force_login(reservation.user)
    response = api_client.get(url)

    query_params = get_query_params(response["Location"])

    assert response.status_code == 302
    assert query_params == {
        "error_message": "Reservation does not have a payment order",
        "error_code": "RESERVATION_NO_PAYMENT_ORDER",
    }


def test_redirect_to_verkkokauppa__reservation_payment_not_in_verkkokauppa(
    api_client: APIClient, settings: Settings
) -> None:
    settings.CORS_ALLOWED_ORIGINS = ["https://fake.varaamo.hel.fi"]

    reservation = ReservationFactory.create_with_pending_payment(
        payment_order__payment_type=PaymentType.ON_SITE,
    )

    url = reverse("verkkokauppa_pending_reservation", kwargs={"pk": reservation.pk})
    url = update_query_params(url, redirect_on_error="https://fake.varaamo.hel.fi")

    api_client.force_login(reservation.user)
    response = api_client.get(url)

    query_params = get_query_params(response["Location"])

    assert response.status_code == 302
    assert query_params == {
        "error_message": "Reservation does not require verkkokauppa payment",
        "error_code": "RESERVATION_NO_VERKKOKAUPPA_PAYMENT",
    }


def test_redirect_to_verkkokauppa__reservation_payment_not_pending(api_client: APIClient, settings: Settings) -> None:
    settings.CORS_ALLOWED_ORIGINS = ["https://fake.varaamo.hel.fi"]

    reservation = ReservationFactory.create_with_pending_payment(
        payment_order__status=OrderStatus.PAID,
    )

    url = reverse("verkkokauppa_pending_reservation", kwargs={"pk": reservation.pk})
    url = update_query_params(url, redirect_on_error="https://fake.varaamo.hel.fi")

    api_client.force_login(reservation.user)
    response = api_client.get(url)

    query_params = get_query_params(response["Location"])

    assert response.status_code == 302
    assert query_params == {
        "error_message": "Payment for reservation is not in status 'PENDING'",
        "error_code": "RESERVATION_PAYMENT_ORDER_NOT_PENDING",
    }


def test_redirect_to_verkkokauppa__reservation_handled_payment_due_by_in_past(
    api_client: APIClient, settings: Settings
) -> None:
    settings.CORS_ALLOWED_ORIGINS = ["https://fake.varaamo.hel.fi"]

    reservation = ReservationFactory.create_with_pending_payment(
        payment_order__handled_payment_due_by=next_hour(plus_hours=-2),
    )

    url = reverse("verkkokauppa_pending_reservation", kwargs={"pk": reservation.pk})
    url = update_query_params(url, redirect_on_error="https://fake.varaamo.hel.fi")

    api_client.force_login(reservation.user)
    response = api_client.get(url)

    query_params = get_query_params(response["Location"])

    assert response.status_code == 302
    assert query_params == {
        "error_message": "Reservation can no longer be paid since its due by date has passed",
        "error_code": "RESERVATION_PAYMENT_ORDER_PAST_DUE_BY",
    }


# The clocks move from 04:00 back to 03:00 local time at 01:00 UTC on this night.
@freeze_time("2026-10-25T01:10:00Z")
def test_redirect_to_verkkokauppa__reservation_handled_payment_due_by_in_past__over_daylight_saving_time_change(
    api_client: APIClient, settings: Settings
) -> None:
    settings.CORS_ALLOWED_ORIGINS = ["https://fake.varaamo.hel.fi"]

    # The local time is 03:30, which is later on the clock than the current local time 03:10.
    reservation = ReservationFactory.create_with_pending_payment(
        payment_order__handled_payment_due_by=utc_datetime(2026, 10, 25, 0, 30),
    )

    url = reverse("verkkokauppa_pending_reservation", kwargs={"pk": reservation.pk})
    url = update_query_params(url, redirect_on_error="https://fake.varaamo.hel.fi")

    api_client.force_login(reservation.user)
    response = api_client.get(url)

    assert response.status_code == 302
    assert get_query_params(response["Location"]) == {
        "error_message": "Reservation can no longer be paid since its due by date has passed",
        "error_code": "RESERVATION_PAYMENT_ORDER_PAST_DUE_BY",
    }


def test_redirect_to_verkkokauppa__reservation_already_has_verkkokauppa_order(
    api_client: APIClient, settings: Settings
) -> None:
    settings.CORS_ALLOWED_ORIGINS = ["https://fake.varaamo.hel.fi"]

    reservation = ReservationFactory.create_with_pending_payment(
        payment_order__remote_id=uuid.uuid4(),
        payment_order__checkout_url="https://fake.varaamo.hel.fi/checkout",
        payment_order__receipt_url="https://fake.varaamo.hel.fi/receipt",
    )

    url = reverse("verkkokauppa_pending_reservation", kwargs={"pk": reservation.pk})
    url = update_query_params(url, redirect_on_error="https://fake.varaamo.hel.fi")

    api_client.force_login(reservation.user)
    response = api_client.get(url)

    assert response.status_code == 302
    assert response["Location"] == "https://fake.varaamo.hel.fi/checkout/paymentmethod"


@patch_method(VerkkokauppaAPIClient.create_order)
def test_redirect_to_verkkokauppa__reservation_already_has_verkkokauppa_order__expired(
    api_client: APIClient, settings: Settings
) -> None:
    settings.CORS_ALLOWED_ORIGINS = ["https://fake.varaamo.hel.fi"]

    order = OrderFactory.create()
    as_mock(VerkkokauppaAPIClient.create_order).return_value = order

    reservation = ReservationFactory.create_with_pending_payment(
        payment_order__remote_id=uuid.uuid4(),
        payment_order__checkout_url="https://fake.verkkokauppa.hel.fi/checkout",
        payment_order__receipt_url="https://fake.verkkokauppa.hel.fi/receipt",
    )

    reservation.payment_order.created_at = next_hour(plus_hours=-2)
    reservation.payment_order.save()

    url = reverse("verkkokauppa_pending_reservation", kwargs={"pk": reservation.pk})
    url = update_query_params(url, redirect_on_error="https://fake.varaamo.hel.fi")

    api_client.force_login(reservation.user)
    response = api_client.get(url)

    # Current order was not valid, so a new order was created
    assert response.status_code == 302
    assert response["Location"] == "https://checkout.url/paymentmethod"


def test_redirect_to_verkkokauppa__reservation_has_no_price_lines(api_client: APIClient, settings: Settings) -> None:
    settings.CORS_ALLOWED_ORIGINS = ["https://fake.varaamo.hel.fi"]

    reservation = ReservationFactory.create_with_pending_payment()
    reservation.price_lines.all().delete()

    url = reverse("verkkokauppa_pending_reservation", kwargs={"pk": reservation.pk})
    url = update_query_params(url, redirect_on_error="https://fake.varaamo.hel.fi")

    api_client.force_login(reservation.user)
    response = api_client.get(url)

    query_params = get_query_params(response["Location"])

    assert response.status_code == 302
    assert query_params == {
        "error_message": "Reservation has no price lines",
        "error_code": "RESERVATION_NO_PRICE_LINES",
    }


@patch_method(VerkkokauppaAPIClient.create_order)
def test_redirect_to_verkkokauppa__reservation_unit_has_no_payment_product(
    api_client: APIClient, settings: Settings
) -> None:
    settings.CORS_ALLOWED_ORIGINS = ["https://fake.varaamo.hel.fi"]

    reservation = ReservationFactory.create_with_pending_payment()
    reservation.reservation_unit.payment_merchant = PaymentMerchantFactory.create()
    reservation.reservation_unit.save(update_fields=["payment_merchant"])

    url = reverse("verkkokauppa_pending_reservation", kwargs={"pk": reservation.pk})
    url = update_query_params(url, redirect_on_error="https://fake.varaamo.hel.fi")

    api_client.force_login(reservation.user)
    response = api_client.get(url)

    query_params = get_query_params(response["Location"])

    assert response.status_code == 302
    assert query_params == {
        "error_message": "Reservation unit has no payment product",
        "error_code": "RESERVATION_UNIT_MISSING_PAYMENT_PRODUCT",
    }

    assert as_mock(VerkkokauppaAPIClient.create_order).called is False


@freeze_time(local_datetime(2024, 1, 1, 12))
def test_redirect_to_verkkokauppa__tax_level_has_no_rate_today(api_client: APIClient, settings: Settings) -> None:
    settings.CORS_ALLOWED_ORIGINS = ["https://fake.varaamo.hel.fi"]

    reservation = ReservationFactory.create_with_pending_payment(price_lines__tax_percentage=Decimal("25.5"))

    tax_level = reservation.price_lines.get().tax_level
    tax_level.rates.update(begins=local_date(2024, 1, 2))

    url = reverse("verkkokauppa_pending_reservation", kwargs={"pk": reservation.pk})
    url = update_query_params(url, redirect_on_error="https://fake.varaamo.hel.fi")

    api_client.force_login(reservation.user)
    response = api_client.get(url)

    query_params = get_query_params(response["Location"])

    assert response.status_code == 302
    assert query_params == {
        "error_message": "The tax level of the reservation has no tax rate in effect today",
        "error_code": "TAX_LEVEL_HAS_NO_RATE",
    }

    reservation.refresh_from_db()
    assert reservation.price_lines.get().tax_percentage == Decimal("25.5")


@patch_method(VerkkokauppaAPIClient.create_order, side_effect=CreateOrderError("Error"))
def test_redirect_to_verkkokauppa__verkkokauppa_order_creation_failed(
    api_client: APIClient, settings: Settings
) -> None:
    settings.CORS_ALLOWED_ORIGINS = ["https://fake.varaamo.hel.fi"]

    reservation = ReservationFactory.create_with_pending_payment()

    url = reverse("verkkokauppa_pending_reservation", kwargs={"pk": reservation.pk})
    url = update_query_params(url, redirect_on_error="https://fake.varaamo.hel.fi")

    api_client.force_login(reservation.user)
    response = api_client.get(url)

    query_params = get_query_params(response["Location"])

    assert response.status_code == 302
    assert query_params == {
        "error_message": "Payment for reservation could not be created in verkkokauppa",
        "error_code": "RESERVATION_PAYMENT_CREATION_FAILED",
    }


@patch_method(VerkkokauppaAPIClient.create_order, side_effect=CreateOrderError("Error"))
def test_redirect_to_verkkokauppa__verkkokauppa_order_creation_failed__tax_amounts_match(
    api_client: APIClient, settings: Settings
) -> None:
    settings.CORS_ALLOWED_ORIGINS = ["https://fake.varaamo.hel.fi"]

    reservation = ReservationFactory.create_with_pending_payment(price_lines__tax_percentage=Decimal(24))

    url = reverse("verkkokauppa_pending_reservation", kwargs={"pk": reservation.pk})
    url = update_query_params(url, redirect_on_error="https://fake.varaamo.hel.fi")

    api_client.force_login(reservation.user)
    response = api_client.get(url)

    assert response.status_code == 302

    reservation.refresh_from_db()
    assert reservation.price_lines.get().tax_percentage == Decimal("25.5")

    payment_order = reservation.payment_order
    assert payment_order.price_net == Decimal("9.88")
    assert payment_order.price_vat == Decimal("2.52")
    assert payment_order.price_total == Decimal("12.4")
