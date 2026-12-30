import uuid
from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
from auditlog.models import LogEntry
from auditlog.registry import auditlog
from rest_framework.status import HTTP_204_NO_CONTENT

from tilavarauspalvelu.enums import AccessType, OrderStatus, PaymentType, ReservationStateChoice
from tilavarauspalvelu.integrations.email.main import EmailService
from tilavarauspalvelu.integrations.keyless_entry import PindoraClient, PindoraService
from tilavarauspalvelu.integrations.keyless_entry.exceptions import PindoraAPIError
from tilavarauspalvelu.integrations.sentry import SentryLogger
from tilavarauspalvelu.models import PaymentOrder, Reservation, ReservationPriceLine
from tilavarauspalvelu.typing import error_codes
from utils.date_utils import DEFAULT_TIMEZONE, local_date, local_datetime

from tests.factories import (
    PaymentOrderFactory,
    ReservationFactory,
    ReservationPriceLineFactory,
    ReservationSeriesFactory,
    ReservationUnitFactory,
    TaxLevelFactory,
    TaxLevelRateFactory,
)
from tests.helpers import ResponseMock, as_mock, freeze_time, patch_method

from .helpers import APPROVE_MUTATION, get_approve_data

if TYPE_CHECKING:
    from collections.abc import Generator

    from pytest_django import Settings

    from tests.helpers import GraphQLClient

pytestmark = [
    pytest.mark.django_db,
]


@pytest.fixture
def price_line_audit_logging(settings: Settings) -> Generator[None]:
    """Register price lines for audit logging, and unregister them after the test."""
    settings.AUDIT_LOGGING_ENABLED = True
    auditlog.register(ReservationPriceLine)
    try:
        yield
    finally:
        auditlog.unregister(ReservationPriceLine)


@patch_method(EmailService.send_reservation_confirmed_email)
@patch_method(EmailService.send_reservation_created_staff_notification_email)
def test_reservation__approve__free(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_free()

    reservation = ReservationFactory.create(
        price_lines__tax_percentage=Decimal("24.0"),
        state=ReservationStateChoice.REQUIRES_HANDLING,
        reservation_unit=reservation_unit,
    )

    graphql.login_with_superuser()
    data = get_approve_data(reservation)
    response = graphql(APPROVE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation.refresh_from_db()
    assert reservation.state == ReservationStateChoice.CONFIRMED

    assert as_mock(EmailService.send_reservation_confirmed_email).called is True
    assert as_mock(EmailService.send_reservation_created_staff_notification_email).called is True


@patch_method(EmailService.send_reservation_confirmed_email)
@patch_method(EmailService.send_reservation_created_staff_notification_email)
def test_reservation__approve__paid__on_site(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_paid_on_site()

    reservation = ReservationFactory.create(
        price_lines__tax_percentage=Decimal("24.0"),
        state=ReservationStateChoice.REQUIRES_HANDLING,
        reservation_unit=reservation_unit,
    )

    graphql.login_with_superuser()
    data = get_approve_data(reservation, price="10.59")
    response = graphql(APPROVE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation.refresh_from_db()
    assert reservation.state == ReservationStateChoice.CONFIRMED
    assert reservation.price_lines.get().tax_percentage == Decimal("24.0")

    assert as_mock(EmailService.send_reservation_confirmed_email).called is True
    assert as_mock(EmailService.send_reservation_created_staff_notification_email).called is True


@patch_method(EmailService.send_reservation_requires_payment_email)
@patch_method(EmailService.send_reservation_created_staff_notification_email)
@freeze_time(local_datetime(2024, 1, 1, 12))
def test_reservation__approve__paid__in_webshop(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_paid_in_webshop()

    reservation = ReservationFactory.create(
        state=ReservationStateChoice.REQUIRES_HANDLING,
        reservation_unit=reservation_unit,
        begins_at=local_datetime(2024, 1, 10, 12),
        ends_at=local_datetime(2024, 1, 10, 13),
        price_lines__tax_level__rates__percentage=Decimal("25.5"),
        price_lines__sales_item=reservation_unit.payment_products.get().sales_item,
    )

    graphql.login_with_superuser()
    data = get_approve_data(reservation, price="10.59")
    response = graphql(APPROVE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    assert as_mock(EmailService.send_reservation_requires_payment_email).called is True
    assert as_mock(EmailService.send_reservation_created_staff_notification_email).called is True

    reservation.refresh_from_db()

    # Reservation is confirmed, even though payment is not completed
    assert reservation.state == ReservationStateChoice.CONFIRMED

    assert hasattr(reservation, "payment_order")

    payment_order = reservation.payment_order

    # Verkkokauppa order has not been created yet
    assert payment_order.remote_id is None
    assert payment_order.checkout_url == ""
    assert payment_order.receipt_url == ""

    # Order is pending
    assert payment_order.payment_type == PaymentType.ONLINE
    assert payment_order.status == OrderStatus.PENDING

    # Pricing is correct
    assert payment_order.price_net == Decimal("8.44")
    assert payment_order.price_vat == Decimal("2.15")
    assert payment_order.price_total == Decimal("10.59")

    # Handled payment due by is set 3 days from now
    assert payment_order.handled_payment_due_by is not None
    handled_payment_due_by = payment_order.handled_payment_due_by.astimezone(DEFAULT_TIMEZONE)
    assert handled_payment_due_by == local_datetime(2024, 1, 4, 12)


@patch_method(EmailService.send_reservation_requires_payment_email)
@patch_method(EmailService.send_reservation_created_staff_notification_email)
@freeze_time(local_datetime(2024, 1, 1, 12))
def test_reservation__approve__paid__in_webshop__uses_tax_rate_of_approval_date(graphql: GraphQLClient) -> None:
    tax_level = TaxLevelFactory.create(rates__percentage=Decimal("25.5"))
    TaxLevelRateFactory.create(tax_level=tax_level, begins=local_date(2024, 1, 10), percentage=Decimal(27))
    reservation_unit = ReservationUnitFactory.create_paid_in_webshop(own_price__tax_level=tax_level)

    reservation = ReservationFactory.create(
        state=ReservationStateChoice.REQUIRES_HANDLING,
        reservation_unit=reservation_unit,
        begins_at=local_datetime(2024, 1, 10, 12),
        ends_at=local_datetime(2024, 1, 10, 13),
        price_lines__tax_level=tax_level,
        price_lines__sales_item=reservation_unit.payment_products.get().sales_item,
    )

    graphql.login_with_superuser()
    data = get_approve_data(reservation, price="10.59")
    response = graphql(APPROVE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation.refresh_from_db()
    assert reservation.price_lines.get().tax_percentage == Decimal("25.5")

    payment_order = reservation.payment_order
    assert payment_order.price_net == Decimal("8.44")
    assert payment_order.price_vat == Decimal("2.15")


@freeze_time(local_datetime(2024, 1, 1, 12))
def test_reservation__approve__paid__in_webshop__tax_level_has_no_rate_today(graphql: GraphQLClient) -> None:
    tax_level = TaxLevelFactory.create(name="Yleinen", rates__percentage=Decimal("25.5"))
    reservation_unit = ReservationUnitFactory.create_paid_in_webshop(own_price__tax_level=tax_level)

    reservation = ReservationFactory.create(
        state=ReservationStateChoice.REQUIRES_HANDLING,
        reservation_unit=reservation_unit,
        begins_at=local_datetime(2024, 1, 10, 12),
        ends_at=local_datetime(2024, 1, 10, 13),
        price_lines__tax_level=tax_level,
        price_lines__sales_item=reservation_unit.payment_products.get().sales_item,
    )
    tax_level.rates.update(begins=local_date(2024, 1, 2))

    graphql.login_with_superuser()
    data = get_approve_data(reservation, price="10.59")
    response = graphql(APPROVE_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == ["Tax level 'Yleinen' has no rate on 2024-01-01"]
    assert response.field_error_codes() == [error_codes.TAX_LEVEL_HAS_NO_RATE]

    reservation.refresh_from_db()
    assert reservation.state == ReservationStateChoice.REQUIRES_HANDLING
    assert reservation.price_lines.get().override_amount is None
    assert PaymentOrder.objects.exists() is False


@freeze_time(local_datetime(2024, 1, 1, 12))
def test_reservation__approve__paid__in_webshop__close_to_begin_date(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_paid_in_webshop()

    reservation = ReservationFactory.create(
        state=ReservationStateChoice.REQUIRES_HANDLING,
        reservation_unit=reservation_unit,
        begins_at=local_datetime(2024, 1, 2, 12),
        ends_at=local_datetime(2024, 1, 2, 13),
        price_lines__tax_level__rates__percentage=Decimal("25.5"),
        price_lines__sales_item=reservation_unit.payment_products.get().sales_item,
    )

    graphql.login_with_superuser()
    data = get_approve_data(reservation, price="10.59")
    response = graphql(APPROVE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation.refresh_from_db()
    assert reservation.state == ReservationStateChoice.CONFIRMED

    assert hasattr(reservation, "payment_order")

    payment_order = reservation.payment_order

    # Handled payment due by is set 1 hour before reservation begins
    assert payment_order.handled_payment_due_by is not None
    handled_payment_due_by = payment_order.handled_payment_due_by.astimezone(DEFAULT_TIMEZONE)
    assert handled_payment_due_by == local_datetime(2024, 1, 2, 11)


@freeze_time(local_datetime(2026, 3, 28, 12))
def test_reservation__approve__paid__in_webshop__close_to_begin_date__over_daylight_saving_time_change(
    graphql: GraphQLClient,
) -> None:
    reservation_unit = ReservationUnitFactory.create_paid_in_webshop()

    # The clocks move from 03:00 to 04:00 on this night.
    reservation = ReservationFactory.create(
        state=ReservationStateChoice.REQUIRES_HANDLING,
        reservation_unit=reservation_unit,
        begins_at=local_datetime(2026, 3, 29, 4),
        ends_at=local_datetime(2026, 3, 29, 5),
        price_lines__tax_level__rates__percentage=Decimal("25.5"),
        price_lines__sales_item=reservation_unit.payment_products.get().sales_item,
    )

    graphql.login_with_superuser()
    data = get_approve_data(reservation, price="10.59")
    response = graphql(APPROVE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation.refresh_from_db()
    payment_order = reservation.payment_order
    assert payment_order.handled_payment_due_by is not None
    handled_payment_due_by = payment_order.handled_payment_due_by.astimezone(DEFAULT_TIMEZONE)
    assert handled_payment_due_by == local_datetime(2026, 3, 29, 2)


@freeze_time(local_datetime(2026, 3, 27, 12))
def test_reservation__approve__paid__in_webshop__due_in_three_calendar_days__over_daylight_saving_time_change(
    graphql: GraphQLClient,
) -> None:
    reservation_unit = ReservationUnitFactory.create_paid_in_webshop()

    reservation = ReservationFactory.create(
        state=ReservationStateChoice.REQUIRES_HANDLING,
        reservation_unit=reservation_unit,
        begins_at=local_datetime(2026, 4, 10, 12),
        ends_at=local_datetime(2026, 4, 10, 13),
        price_lines__tax_level__rates__percentage=Decimal("25.5"),
        price_lines__sales_item=reservation_unit.payment_products.get().sales_item,
    )

    graphql.login_with_superuser()
    data = get_approve_data(reservation, price="10.59")
    response = graphql(APPROVE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation.refresh_from_db()
    payment_order = reservation.payment_order
    assert payment_order.handled_payment_due_by is not None
    handled_payment_due_by = payment_order.handled_payment_due_by.astimezone(DEFAULT_TIMEZONE)
    assert handled_payment_due_by == local_datetime(2026, 3, 30, 12)


@patch_method(EmailService.send_reservation_confirmed_email)
@patch_method(EmailService.send_reservation_created_staff_notification_email)
@freeze_time(local_datetime(2024, 1, 1, 12))
def test_reservation__approve__paid__in_webshop__paid_on_site_since_begin_too_close(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_paid_in_webshop()

    reservation = ReservationFactory.create(
        state=ReservationStateChoice.REQUIRES_HANDLING,
        reservation_unit=reservation_unit,
        begins_at=local_datetime(2024, 1, 1, 13),
        ends_at=local_datetime(2024, 1, 1, 14),
        price_lines__tax_percentage=Decimal("24.0"),
        price_lines__tax_level__rates__percentage=Decimal("25.5"),
        price_lines__sales_item=reservation_unit.payment_products.get().sales_item,
    )

    graphql.login_with_superuser()
    data = get_approve_data(reservation, price="10.59")
    response = graphql(APPROVE_MUTATION, input_data=data)

    assert as_mock(EmailService.send_reservation_confirmed_email).called is True
    assert as_mock(EmailService.send_reservation_created_staff_notification_email).called is True

    assert response.has_errors is False, response.errors

    reservation.refresh_from_db()
    assert reservation.state == ReservationStateChoice.CONFIRMED

    assert hasattr(reservation, "payment_order")

    payment_order = reservation.payment_order

    assert reservation.price_lines.get().tax_percentage == Decimal("24.0")

    assert payment_order.payment_type == PaymentType.ON_SITE
    assert payment_order.status == OrderStatus.PAID_MANUALLY
    assert payment_order.price_net == Decimal("8.54")
    assert payment_order.price_vat == Decimal("2.05")


@patch_method(EmailService.send_reservation_confirmed_email)
@patch_method(EmailService.send_reservation_requires_payment_email)
@freeze_time(local_datetime(2024, 1, 1, 12))
def test_reservation__approve__paid__in_webshop__has_payment__paid_online__with_same_price(
    graphql: GraphQLClient,
) -> None:
    reservation_unit = ReservationUnitFactory.create_paid_in_webshop()

    reservation = ReservationFactory.create(
        state=ReservationStateChoice.REQUIRES_HANDLING,
        reservation_unit=reservation_unit,
        begins_at=local_datetime(2024, 1, 2, 12),
        ends_at=local_datetime(2024, 1, 2, 13),
        price_lines__tax_percentage=Decimal("24.0"),
        price_lines__tax_level__rates__percentage=Decimal("25.5"),
        price_lines__sales_item=reservation_unit.payment_products.get().sales_item,
    )

    payment_order = PaymentOrderFactory.create(
        reservation=reservation,
        payment_type=PaymentType.ONLINE,
        status=OrderStatus.PAID,
        price_net=Decimal("8.44"),
        price_vat=Decimal("2.15"),
        price_total=Decimal("10.59"),
        handled_payment_due_by=local_datetime(2023, 12, 30, 12),
    )

    graphql.login_with_superuser()
    data = get_approve_data(reservation, price="10.59")
    response = graphql(APPROVE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation.refresh_from_db()
    assert reservation.state == ReservationStateChoice.CONFIRMED
    # Tax percentage is not changed, since we reuse the existing payment order
    assert reservation.price_lines.get().tax_percentage == Decimal("24.0")

    # Same payment order should be reused
    assert hasattr(reservation, "payment_order")
    assert reservation.payment_order == payment_order

    assert as_mock(EmailService.send_reservation_confirmed_email).call_count == 1
    assert as_mock(EmailService.send_reservation_requires_payment_email).call_count == 0


@freeze_time(local_datetime(2024, 1, 1, 12))
def test_reservation__approve__paid__in_webshop__has_payment__paid_online__refund_in_progress(
    graphql: GraphQLClient,
) -> None:
    reservation_unit = ReservationUnitFactory.create_paid_in_webshop()

    reservation = ReservationFactory.create(
        state=ReservationStateChoice.REQUIRES_HANDLING,
        reservation_unit=reservation_unit,
        begins_at=local_datetime(2024, 1, 2, 12),
        ends_at=local_datetime(2024, 1, 2, 13),
        price_lines__tax_level__rates__percentage=Decimal("25.5"),
        price_lines__sales_item=reservation_unit.payment_products.get().sales_item,
    )

    PaymentOrderFactory.create(
        reservation=reservation,
        payment_type=PaymentType.ONLINE,
        status=OrderStatus.PAID,
        refund_id=uuid.uuid4(),
        price_net=Decimal("8.44"),
        price_vat=Decimal("2.15"),
        price_total=Decimal("10.59"),
    )

    graphql.login_with_superuser()
    data = get_approve_data(reservation, price="10.59")
    response = graphql(APPROVE_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == ["Reservation has a payment order with a refund in progress."]

    reservation = Reservation.objects.get(pk=reservation.pk)
    assert reservation.state == ReservationStateChoice.REQUIRES_HANDLING


@freeze_time(local_datetime(2024, 1, 1, 12))
@pytest.mark.parametrize("price", ["10.59", "0"])
def test_reservation__approve__paid__in_webshop__has_payment__paid_online__different_price(
    graphql: GraphQLClient, price: str
) -> None:
    reservation_unit = ReservationUnitFactory.create_paid_in_webshop()

    reservation = ReservationFactory.create(
        state=ReservationStateChoice.REQUIRES_HANDLING,
        reservation_unit=reservation_unit,
        begins_at=local_datetime(2024, 1, 2, 12),
        ends_at=local_datetime(2024, 1, 2, 13),
        price_lines__tax_level__rates__percentage=Decimal("25.5"),
        price_lines__sales_item=reservation_unit.payment_products.get().sales_item,
    )

    PaymentOrderFactory.create(
        reservation=reservation,
        payment_type=PaymentType.ONLINE,
        status=OrderStatus.PAID,
        price_net=Decimal("10.0"),
        price_vat=Decimal("2.0"),
        price_total=Decimal("12.0"),
    )

    graphql.login_with_superuser()
    data = get_approve_data(reservation, price=price)
    response = graphql(APPROVE_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == ["Reservation already has a paid payment order with a different price."]


@freeze_time(local_datetime(2024, 1, 1, 12))
@pytest.mark.parametrize("status", [OrderStatus.PAID_MANUALLY, OrderStatus.REFUNDED, OrderStatus.CANCELLED])
def test_reservation__approve__paid__in_webshop__has_payment__not_paid_online(
    graphql: GraphQLClient, status: OrderStatus
) -> None:
    reservation_unit = ReservationUnitFactory.create_paid_in_webshop()

    reservation = ReservationFactory.create(
        state=ReservationStateChoice.REQUIRES_HANDLING,
        reservation_unit=reservation_unit,
        begins_at=local_datetime(2024, 1, 2, 12),
        ends_at=local_datetime(2024, 1, 2, 13),
        price_lines__tax_level__rates__percentage=Decimal("25.5"),
        price_lines__sales_item=reservation_unit.payment_products.get().sales_item,
    )

    old_payment_order = PaymentOrderFactory.create(
        reservation=reservation,
        payment_type=PaymentType.ONLINE,
        status=status,
        price_net=Decimal("10.0"),
        price_vat=Decimal("2.0"),
        price_total=Decimal("12.0"),
    )

    graphql.login_with_superuser()
    data = get_approve_data(reservation, price="10.59")
    response = graphql(APPROVE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation.refresh_from_db()
    assert reservation.state == ReservationStateChoice.CONFIRMED

    # Payment order should be replaced
    assert hasattr(reservation, "payment_order")
    new_payment_order = reservation.payment_order
    assert new_payment_order != old_payment_order

    # Order is pending
    assert new_payment_order.payment_type == PaymentType.ONLINE
    assert new_payment_order.status == OrderStatus.PENDING

    # Pricing is correct
    assert new_payment_order.price_net == Decimal("8.44")
    assert new_payment_order.price_vat == Decimal("2.15")
    assert new_payment_order.price_total == Decimal("10.59")


@freeze_time(local_datetime(2024, 1, 1, 12))
@pytest.mark.parametrize("status", [OrderStatus.CANCELLED, OrderStatus.EXPIRED])
def test_reservation__approve__paid__in_webshop__has_payment__not_paid_online__price_zero__order_removed__not_cancelled(
    graphql: GraphQLClient,
    status: OrderStatus,
) -> None:
    reservation_unit = ReservationUnitFactory.create_paid_in_webshop()

    reservation = ReservationFactory.create(
        state=ReservationStateChoice.REQUIRES_HANDLING,
        reservation_unit=reservation_unit,
        begins_at=local_datetime(2024, 1, 5, 12),
        ends_at=local_datetime(2024, 1, 5, 13),
        price_lines__tax_level__rates__percentage=Decimal("25.5"),
        price_lines__sales_item=reservation_unit.payment_products.get().sales_item,
    )

    PaymentOrderFactory.create(
        reservation=reservation,
        payment_type=PaymentType.ONLINE,
        status=status,
        price_net=Decimal("10.0"),
        price_vat=Decimal("2.0"),
        price_total=Decimal("12.0"),
        handled_payment_due_by=local_datetime(2024, 1, 2, 12),
    )

    graphql.login_with_superuser()
    data = get_approve_data(reservation, price="0")
    response = graphql(APPROVE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    assert PaymentOrder.objects.filter(reservation=reservation).exists() is False

    with freeze_time(local_datetime(2024, 1, 3, 12)):
        Reservation.objects.cancel_handled_with_payment_overdue()

    reservation = Reservation.objects.get(pk=reservation.pk)
    assert reservation.state == ReservationStateChoice.CONFIRMED
    assert reservation.total_price == Decimal(0)


@patch_method(PindoraService.activate_access_code)
@patch_method(PindoraService.create_access_code)
def test_reservation__approve__pindora_api__call_succeeds(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_free(
        access_types__access_type=AccessType.ACCESS_CODE,
    )

    reservation = ReservationFactory.create(
        price_lines__tax_percentage=Decimal("24.0"),
        reservation_unit=reservation_unit,
        state=ReservationStateChoice.REQUIRES_HANDLING,
        begins_at=local_datetime(2024, 1, 10, 12),
        ends_at=local_datetime(2024, 1, 10, 13),
        access_type=AccessType.ACCESS_CODE,
        access_code_is_active=False,
        access_code_generated_at=local_datetime(),
    )

    graphql.login_with_superuser()
    data = get_approve_data(reservation)
    response = graphql(APPROVE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation.refresh_from_db()
    assert reservation.state == ReservationStateChoice.CONFIRMED

    assert as_mock(PindoraService.activate_access_code).called is True
    assert as_mock(PindoraService.create_access_code).called is False


@patch_method(PindoraService.activate_access_code, side_effect=PindoraAPIError("Error"))
@patch_method(PindoraService.create_access_code)
@patch_method(SentryLogger.log_exception)
def test_reservation__approve__pindora_api__call_fails(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_free(
        access_types__access_type=AccessType.ACCESS_CODE,
    )

    reservation = ReservationFactory.create(
        price_lines__tax_percentage=Decimal("24.0"),
        reservation_unit=reservation_unit,
        state=ReservationStateChoice.REQUIRES_HANDLING,
        begins_at=local_datetime(2024, 1, 10, 12),
        ends_at=local_datetime(2024, 1, 10, 13),
        access_type=AccessType.ACCESS_CODE,
        access_code_is_active=False,
        access_code_generated_at=local_datetime(),
    )

    graphql.login_with_superuser()
    data = get_approve_data(reservation)
    response = graphql(APPROVE_MUTATION, input_data=data)

    # Request is still successful, even if Pindora API call fails
    assert response.has_errors is False, response.errors

    reservation.refresh_from_db()
    assert reservation.state == ReservationStateChoice.CONFIRMED
    assert reservation.access_code_is_active is False

    assert as_mock(PindoraService.activate_access_code).called is True
    assert as_mock(PindoraService.create_access_code).called is False

    assert as_mock(SentryLogger.log_exception).called is True


@patch_method(EmailService.send_reservation_confirmed_email)
@patch_method(EmailService.send_reservation_created_staff_notification_email)
def test_reservation__approve__pindora_api__series__access_code_not_generated(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_free(
        access_types__access_type=AccessType.ACCESS_CODE,
    )
    series = ReservationSeriesFactory.create(reservation_unit=reservation_unit)

    reservation = ReservationFactory.create(
        price_lines__tax_percentage=Decimal("24.0"),
        reservation_unit=reservation_unit,
        reservation_series=series,
        state=ReservationStateChoice.REQUIRES_HANDLING,
        access_type=AccessType.ACCESS_CODE,
        access_code_is_active=False,
        access_code_generated_at=None,
    )

    graphql.login_with_superuser()
    data = get_approve_data(reservation)

    with patch_method(PindoraClient.request, return_value=ResponseMock(status_code=HTTP_204_NO_CONTENT)):
        response = graphql(APPROVE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation = Reservation.objects.get(pk=reservation.pk)
    assert reservation.state == ReservationStateChoice.CONFIRMED
    assert reservation.access_code_is_active is False

    assert as_mock(EmailService.send_reservation_confirmed_email).called is True
    assert as_mock(EmailService.send_reservation_created_staff_notification_email).called is True


@freeze_time(local_datetime(2024, 1, 1, 12))
def test_reservation__approve__no_payment_type(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create(payment_type=None)

    reservation = ReservationFactory.create(
        price_lines__tax_percentage=Decimal("24.0"),
        state=ReservationStateChoice.REQUIRES_HANDLING,
        reservation_unit=reservation_unit,
        begins_at=local_datetime(2024, 1, 10, 12),
        ends_at=local_datetime(2024, 1, 10, 13),
    )

    graphql.login_with_superuser()
    data = get_approve_data(reservation, price="10.59")
    response = graphql(APPROVE_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == ["Reservation unit has no payment type."]


@freeze_time(local_datetime(2024, 1, 1, 12))
def test_reservation__approve__no_payment_product_if_paid_online(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create(
        own_price__amount=Decimal("20.00"),
        own_price__tax_level__rates__percentage=Decimal("25.50"),
        payment_type=PaymentType.ONLINE,
    )

    reservation = ReservationFactory.create(
        price_lines__tax_percentage=Decimal("24.0"),
        state=ReservationStateChoice.REQUIRES_HANDLING,
        reservation_unit=reservation_unit,
        begins_at=local_datetime(2024, 1, 10, 12),
        ends_at=local_datetime(2024, 1, 10, 13),
    )

    graphql.login_with_superuser()
    data = get_approve_data(reservation, price="10.59")
    response = graphql(APPROVE_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == ["Reservation unit is missing payment product"]


def test_reservation__approve__status_not_requires_handling(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_free()

    reservation = ReservationFactory.create(
        state=ReservationStateChoice.CREATED,
        reservation_unit=reservation_unit,
    )

    graphql.login_with_superuser()
    data = get_approve_data(reservation)
    response = graphql(APPROVE_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == ["Reservation cannot be approved based on its state"]

    reservation.refresh_from_db()
    assert reservation.state == ReservationStateChoice.CREATED


def test_reservation__approve__price_lines_missing(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_free()

    reservation = ReservationFactory.create(
        price_lines__tax_percentage=Decimal("24.0"),
        state=ReservationStateChoice.REQUIRES_HANDLING,
        reservation_unit=reservation_unit,
    )

    graphql.login_with_superuser()
    input_data = get_approve_data(reservation)
    input_data.pop("priceLines")
    response = graphql(APPROVE_MUTATION, input_data=input_data)

    assert response.error_message() == (
        f"Variable '$input' got invalid value {input_data}; "
        f"Field 'priceLines' of required type '[ReservationPriceLineOverrideSerializerInput]!' was not provided."
    )

    reservation.refresh_from_db()
    assert reservation.state == ReservationStateChoice.REQUIRES_HANDLING


def test_reservation__approve__handling_details_missing(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_free()

    reservation = ReservationFactory.create(
        price_lines__tax_percentage=Decimal("24.0"),
        state=ReservationStateChoice.REQUIRES_HANDLING,
        reservation_unit=reservation_unit,
    )

    graphql.login_with_superuser()
    input_data = get_approve_data(reservation)
    input_data.pop("handlingDetails")
    response = graphql(APPROVE_MUTATION, input_data=input_data)

    assert response.has_schema_errors is True, response

    reservation.refresh_from_db()
    assert reservation.state == ReservationStateChoice.REQUIRES_HANDLING


def test_reservation__approve__empty_handling_details(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_free()

    reservation = ReservationFactory.create(
        price_lines__tax_percentage=Decimal("24.0"),
        state=ReservationStateChoice.REQUIRES_HANDLING,
        reservation_unit=reservation_unit,
    )

    graphql.login_with_superuser()
    data = get_approve_data(reservation)
    data["handlingDetails"] = ""
    response = graphql(APPROVE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation.refresh_from_db()
    assert reservation.state == ReservationStateChoice.CONFIRMED


# ── Price lines ──────────────────────────────────────────────────────────────


@patch_method(EmailService.send_reservation_confirmed_email)
@patch_method(EmailService.send_reservation_created_staff_notification_email)
def test_reservation__approve__price_lines__one_line_free_and_one_paid(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_paid_on_site()

    reservation = ReservationFactory.create(
        state=ReservationStateChoice.REQUIRES_HANDLING,
        reservation_unit=reservation_unit,
    )
    first_line = ReservationPriceLineFactory.create(reservation=reservation, amount=Decimal(10))
    second_line = ReservationPriceLineFactory.create(reservation=reservation, amount=Decimal(20))

    graphql.login_with_superuser()
    data = get_approve_data(reservation)
    data["priceLines"] = [
        {"pk": first_line.pk, "overrideAmount": "0"},
        {"pk": second_line.pk, "overrideAmount": None},
    ]
    response = graphql(APPROVE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation.refresh_from_db()
    assert reservation.state == ReservationStateChoice.CONFIRMED
    assert reservation.total_price == Decimal(20)
    assert reservation.total_price_without_overrides == Decimal(30)

    first_line.refresh_from_db()
    assert first_line.override_amount == Decimal(0)

    second_line.refresh_from_db()
    assert second_line.override_amount is None


@patch_method(EmailService.send_reservation_confirmed_email)
@patch_method(EmailService.send_reservation_created_staff_notification_email)
def test_reservation__approve__price_lines__amounts_corrected_up_and_down(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_paid_on_site()

    reservation = ReservationFactory.create(
        state=ReservationStateChoice.REQUIRES_HANDLING,
        reservation_unit=reservation_unit,
    )
    first_line = ReservationPriceLineFactory.create(reservation=reservation, amount=Decimal(10))
    second_line = ReservationPriceLineFactory.create(reservation=reservation, amount=Decimal(20))

    graphql.login_with_superuser()
    data = get_approve_data(reservation)
    data["priceLines"] = [
        {"pk": first_line.pk, "overrideAmount": "12.50"},
        {"pk": second_line.pk, "overrideAmount": "15.25"},
    ]
    response = graphql(APPROVE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation.refresh_from_db()
    assert reservation.total_price == Decimal("27.75")
    assert reservation.total_price_without_overrides == Decimal(30)

    first_line.refresh_from_db()
    assert first_line.override_amount == Decimal("12.50")

    second_line.refresh_from_db()
    assert second_line.override_amount == Decimal("15.25")


@pytest.mark.usefixtures("price_line_audit_logging")
@patch_method(EmailService.send_reservation_confirmed_email)
@patch_method(EmailService.send_reservation_created_staff_notification_email)
def test_reservation__approve__price_lines__writes_audit_log(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_paid_on_site()

    reservation = ReservationFactory.create(
        state=ReservationStateChoice.REQUIRES_HANDLING,
        reservation_unit=reservation_unit,
    )
    line = ReservationPriceLineFactory.create(reservation=reservation, amount=Decimal(10))

    user = graphql.login_with_superuser()
    data = get_approve_data(reservation)
    data["priceLines"] = [{"pk": line.pk, "overrideAmount": "0"}]
    response = graphql(APPROVE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    entries = LogEntry.objects.get_for_object(line).filter(action=LogEntry.Action.UPDATE)
    assert list(entries.values_list("changes", "actor")) == [({"override_amount": ["None", "0.00"]}, user.pk)]


@patch_method(EmailService.send_reservation_confirmed_email)
@patch_method(EmailService.send_reservation_created_staff_notification_email)
def test_reservation__approve__price_lines__null_override_clears_existing_override(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_paid_on_site()

    reservation = ReservationFactory.create(
        state=ReservationStateChoice.REQUIRES_HANDLING,
        reservation_unit=reservation_unit,
    )
    line = ReservationPriceLineFactory.create(
        reservation=reservation,
        amount=Decimal(10),
        override_amount=Decimal(5),
    )

    graphql.login_with_superuser()
    data = get_approve_data(reservation)
    data["priceLines"] = [{"pk": line.pk, "overrideAmount": None}]
    response = graphql(APPROVE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation.refresh_from_db()
    assert reservation.total_price == Decimal(10)

    line.refresh_from_db()
    assert line.override_amount is None


@patch_method(EmailService.send_reservation_confirmed_email)
@patch_method(EmailService.send_reservation_created_staff_notification_email)
@freeze_time(local_datetime(2024, 1, 1, 12))
def test_reservation__approve__price_lines__all_lines_free(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_paid_in_webshop()

    reservation = ReservationFactory.create(
        state=ReservationStateChoice.REQUIRES_HANDLING,
        reservation_unit=reservation_unit,
        begins_at=local_datetime(2024, 1, 10, 12),
        ends_at=local_datetime(2024, 1, 10, 13),
    )
    sales_item = reservation_unit.payment_products.get().sales_item
    first_line = ReservationPriceLineFactory.create(reservation=reservation, amount=Decimal(10), sales_item=sales_item)
    second_line = ReservationPriceLineFactory.create(reservation=reservation, amount=Decimal(20), sales_item=sales_item)

    graphql.login_with_superuser()
    data = get_approve_data(reservation)
    data["priceLines"] = [
        {"pk": first_line.pk, "overrideAmount": "0"},
        {"pk": second_line.pk, "overrideAmount": "0"},
    ]
    response = graphql(APPROVE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    assert as_mock(EmailService.send_reservation_confirmed_email).called is True

    reservation = Reservation.objects.get(pk=reservation.pk)
    assert reservation.state == ReservationStateChoice.CONFIRMED
    assert reservation.total_price == Decimal(0)
    assert reservation.total_price_without_overrides == Decimal(30)
    assert hasattr(reservation, "payment_order") is False


@patch_method(EmailService.send_reservation_requires_payment_email)
@patch_method(EmailService.send_reservation_created_staff_notification_email)
@freeze_time(local_datetime(2024, 1, 1, 12))
def test_reservation__approve__price_lines__paid__in_webshop(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_paid_in_webshop()

    reservation = ReservationFactory.create(
        state=ReservationStateChoice.REQUIRES_HANDLING,
        reservation_unit=reservation_unit,
        begins_at=local_datetime(2024, 1, 10, 12),
        ends_at=local_datetime(2024, 1, 10, 13),
    )
    sales_item = reservation_unit.payment_products.get().sales_item
    first_line = ReservationPriceLineFactory.create(reservation=reservation, amount=Decimal(10), sales_item=sales_item)
    second_line = ReservationPriceLineFactory.create(reservation=reservation, amount=Decimal(20), sales_item=sales_item)

    graphql.login_with_superuser()
    data = get_approve_data(reservation)
    data["priceLines"] = [
        {"pk": first_line.pk, "overrideAmount": "0"},
        {"pk": second_line.pk, "overrideAmount": None},
    ]
    response = graphql(APPROVE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    assert as_mock(EmailService.send_reservation_requires_payment_email).called is True

    reservation = Reservation.objects.get(pk=reservation.pk)
    assert reservation.total_price == Decimal(20)
    assert set(reservation.price_lines.values_list("tax_percentage", flat=True)) == {Decimal("25.5")}

    payment_order = reservation.payment_order
    assert payment_order.status == OrderStatus.PENDING
    assert payment_order.price_net == Decimal("15.94")
    assert payment_order.price_vat == Decimal("4.06")
    assert payment_order.price_total == Decimal(20)


@freeze_time(local_datetime(2024, 1, 1, 12))
def test_reservation__approve__price_lines__paid__in_webshop__line_without_product_overridden_to_zero(
    graphql: GraphQLClient,
) -> None:
    reservation_unit = ReservationUnitFactory.create_paid_in_webshop()

    reservation = ReservationFactory.create(
        state=ReservationStateChoice.REQUIRES_HANDLING,
        reservation_unit=reservation_unit,
        begins_at=local_datetime(2024, 1, 10, 12),
        ends_at=local_datetime(2024, 1, 10, 13),
    )
    sales_item = reservation_unit.payment_products.get().sales_item
    paid_line = ReservationPriceLineFactory.create(reservation=reservation, amount=Decimal(20), sales_item=sales_item)
    line_without_product = ReservationPriceLineFactory.create(
        reservation=reservation,
        amount=Decimal(10),
        sales_item=None,
    )

    graphql.login_with_superuser()
    data = get_approve_data(reservation)
    data["priceLines"] = [
        {"pk": paid_line.pk, "overrideAmount": None},
        {"pk": line_without_product.pk, "overrideAmount": "0"},
    ]
    response = graphql(APPROVE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation = Reservation.objects.get(pk=reservation.pk)
    assert reservation.total_price == Decimal(20)
    assert reservation.payment_order.payment_type == PaymentType.ONLINE
    assert reservation.payment_order.price_total == Decimal(20)


@freeze_time(local_datetime(2024, 1, 1, 12))
def test_reservation__approve__price_lines__paid__in_webshop__line_without_product(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_paid_in_webshop()

    reservation = ReservationFactory.create(
        state=ReservationStateChoice.REQUIRES_HANDLING,
        reservation_unit=reservation_unit,
        begins_at=local_datetime(2024, 1, 10, 12),
        ends_at=local_datetime(2024, 1, 10, 13),
    )
    sales_item = reservation_unit.payment_products.get().sales_item
    paid_line = ReservationPriceLineFactory.create(reservation=reservation, amount=Decimal(20), sales_item=sales_item)
    line_without_product = ReservationPriceLineFactory.create(
        reservation=reservation,
        amount=Decimal(10),
        sales_item=None,
    )

    graphql.login_with_superuser()
    data = get_approve_data(reservation)
    data["priceLines"] = [
        {"pk": paid_line.pk, "overrideAmount": None},
        {"pk": line_without_product.pk, "overrideAmount": None},
    ]
    response = graphql(APPROVE_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == ["Reservation unit is missing payment product"]

    reservation.refresh_from_db()
    assert reservation.state == ReservationStateChoice.REQUIRES_HANDLING


@pytest.mark.parametrize("case", ["other_reservation", "missing_line", "duplicate_line"])
def test_reservation__approve__price_lines__lines_do_not_match(graphql: GraphQLClient, case: str) -> None:
    reservation_unit = ReservationUnitFactory.create_paid_on_site()

    reservation = ReservationFactory.create(
        state=ReservationStateChoice.REQUIRES_HANDLING,
        reservation_unit=reservation_unit,
    )
    first_line = ReservationPriceLineFactory.create(reservation=reservation, amount=Decimal(10))
    second_line = ReservationPriceLineFactory.create(reservation=reservation, amount=Decimal(10))
    other_line = ReservationPriceLineFactory.create(amount=Decimal(10))

    match case:
        case "other_reservation":
            line_pks = [first_line.pk, other_line.pk]
        case "missing_line":
            line_pks = [first_line.pk]
        case "duplicate_line":
            line_pks = [first_line.pk, first_line.pk, second_line.pk]

    graphql.login_with_superuser()
    data = get_approve_data(reservation)
    data["priceLines"] = [{"pk": line_pk, "overrideAmount": "0"} for line_pk in line_pks]
    response = graphql(APPROVE_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_codes() == [error_codes.RESERVATION_PRICE_LINES_MISMATCH]

    reservation.refresh_from_db()
    assert reservation.state == ReservationStateChoice.REQUIRES_HANDLING
    assert reservation.total_price == Decimal(20)

    overrides = list(ReservationPriceLine.objects.values_list("override_amount", flat=True))
    assert overrides == [None, None, None]


def test_reservation__approve__price_lines__reservation_has_no_lines(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_paid_on_site()

    reservation = ReservationFactory.create(
        state=ReservationStateChoice.REQUIRES_HANDLING,
        reservation_unit=reservation_unit,
    )

    graphql.login_with_superuser()
    data = get_approve_data(reservation)
    data["priceLines"] = []
    response = graphql(APPROVE_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_codes() == [error_codes.RESERVATION_PRICE_LINES_MISMATCH]

    reservation.refresh_from_db()
    assert reservation.state == ReservationStateChoice.REQUIRES_HANDLING


def test_reservation__approve__price_lines__negative_override_amount(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_paid_on_site()

    reservation = ReservationFactory.create(
        state=ReservationStateChoice.REQUIRES_HANDLING,
        reservation_unit=reservation_unit,
    )
    line = ReservationPriceLineFactory.create(reservation=reservation, amount=Decimal(10))

    graphql.login_with_superuser()
    data = get_approve_data(reservation)
    data["priceLines"] = [{"pk": line.pk, "overrideAmount": "-1"}]
    response = graphql(APPROVE_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages("priceLines.0.overrideAmount") == [
        "Ensure this value is greater than or equal to 0."
    ]

    reservation.refresh_from_db()
    assert reservation.state == ReservationStateChoice.REQUIRES_HANDLING

    line.refresh_from_db()
    assert line.override_amount is None
