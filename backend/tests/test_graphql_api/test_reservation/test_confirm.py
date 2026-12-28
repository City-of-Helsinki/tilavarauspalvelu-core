import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
from freezegun import freeze_time
from graphene_django_extensions.testing import build_mutation

from tilavarauspalvelu.enums import (
    AccessType,
    OrderStatus,
    PaymentType,
    ReservationFormType,
    ReservationNotification,
    ReservationStateChoice,
    ReserveeType,
)
from tilavarauspalvelu.integrations.keyless_entry import PindoraClient, PindoraService
from tilavarauspalvelu.integrations.keyless_entry.exceptions import PindoraAPIError, PindoraNotFoundError
from tilavarauspalvelu.integrations.sentry import SentryLogger
from tilavarauspalvelu.integrations.verkkokauppa.order.exceptions import CreateOrderError
from tilavarauspalvelu.integrations.verkkokauppa.verkkokauppa_api_client import VerkkokauppaAPIClient
from tilavarauspalvelu.models import PaymentOrder
from tilavarauspalvelu.typing import error_codes
from utils.date_utils import local_date, local_datetime

from tests.factories import (
    OrderFactory,
    PaymentMerchantFactory,
    PaymentOrderFactory,
    PaymentProductFactory,
    ReservationFactory,
    ReservationPriceLineFactory,
    SalesItemFactory,
    TaxLevelFactory,
    TaxLevelRateFactory,
    UserFactory,
)
from tests.helpers import as_mock, patch_method

from .helpers import CONFIRM_MUTATION, get_confirm_data

if TYPE_CHECKING:
    from django.core.mail import EmailMultiAlternatives
    from pytest_django import Settings

    from tilavarauspalvelu.integrations.verkkokauppa.order.types import CreateOrderParams

    from tests.helpers import GraphQLClient

pytestmark = [
    pytest.mark.django_db,
]


@patch_method(PindoraService.activate_access_code)
def test_reservation__confirm__changes_state__confirmed(
    settings: Settings, graphql: GraphQLClient, outbox: list[EmailMultiAlternatives]
) -> None:
    settings.SEND_EMAILS = True
    reservation = ReservationFactory.create_for_confirmation()

    # Unit admin will get an email
    unit = reservation.reservation_unit.unit
    UserFactory.create_with_unit_role(
        units=[unit],
        reservation_notification=ReservationNotification.ALL,
    )

    graphql.login_with_superuser()
    data = get_confirm_data(reservation)
    response = graphql(CONFIRM_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation.refresh_from_db()
    assert reservation.state == ReservationStateChoice.CONFIRMED

    assert len(outbox) == 2
    assert outbox[0].subject == "Thank you for your booking at Varaamo"
    unit_name = reservation.reservation_unit.unit.name
    assert outbox[1].subject == f"New booking {reservation.id} has been made for {unit_name}"

    assert as_mock(PindoraService.activate_access_code).call_count == 0


def test_reservation__confirm__changes_state__requires_handling(
    settings: Settings, graphql: GraphQLClient, outbox: list[EmailMultiAlternatives]
) -> None:
    settings.SEND_EMAILS = True
    reservation = ReservationFactory.create_for_confirmation(reservation_unit__require_reservation_handling=True)

    # Unit admin will get an email
    unit = reservation.reservation_unit.unit
    UserFactory.create_with_unit_role(
        units=[unit],
        reservation_notification=ReservationNotification.ALL,
    )

    graphql.login_with_superuser()
    input_data = get_confirm_data(reservation)
    response = graphql(CONFIRM_MUTATION, input_data=input_data)

    assert response.has_errors is False, response.errors

    reservation.refresh_from_db()
    assert reservation.state == ReservationStateChoice.REQUIRES_HANDLING

    assert len(outbox) == 2
    assert outbox[0].subject == "Your booking is waiting for processing"
    unit_name = reservation.reservation_unit.unit.name
    assert outbox[1].subject == f"New booking {reservation.id} requires handling at unit {unit_name}"


def test_reservation__confirm__changes_state_to_requires_handling_on_subsidy_request(
    settings: Settings, graphql: GraphQLClient, outbox: list[EmailMultiAlternatives]
) -> None:
    settings.SEND_EMAILS = True
    reservation = ReservationFactory.create_for_confirmation(
        price_lines__can_apply_for_discount=True,
        applying_for_free_of_charge=True,
        free_of_charge_reason="foo",
    )

    # Unit admin will get an email
    unit = reservation.reservation_unit.unit
    UserFactory.create_with_unit_role(
        units=[unit],
        reservation_notification=ReservationNotification.ALL,
    )

    graphql.login_with_superuser()

    data = get_confirm_data(reservation)
    response = graphql(CONFIRM_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation.refresh_from_db()
    assert reservation.state == ReservationStateChoice.REQUIRES_HANDLING

    assert len(outbox) == 2
    assert outbox[0].subject == "Your booking is waiting for processing"
    unit_name = reservation.reservation_unit.unit.name
    assert outbox[1].subject == f"New booking {reservation.id} requires handling at unit {unit_name}"


def test_reservation__confirm__applying_for_free_of_charge_not_allowed_by_price(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_confirmation(
        price_lines__price_component__can_apply_for_discount=False,
        applying_for_free_of_charge=True,
        free_of_charge_reason="foo",
    )

    graphql.login_with_superuser()
    data = get_confirm_data(reservation)
    response = graphql(CONFIRM_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == [
        "The price of the reservation does not allow applying for free of charge."
    ]

    reservation.refresh_from_db()
    assert reservation.state == ReservationStateChoice.CREATED


def test_reservation__confirm__fails_if_state_is_not_created(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_confirmation(state=ReservationStateChoice.DENIED)

    graphql.login_with_superuser()
    data = get_confirm_data(reservation)
    response = graphql(CONFIRM_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == ["Reservation cannot be changed anymore."]

    reservation.refresh_from_db()
    assert reservation.state == ReservationStateChoice.DENIED


def test_reservation__confirm__reservation_owner_can_confirm(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_confirmation()

    graphql.force_login(reservation.user)
    data = get_confirm_data(reservation)
    response = graphql(CONFIRM_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation.refresh_from_db()
    assert reservation.state == ReservationStateChoice.CONFIRMED


def test_reservation__confirm__regular_user_cannot_confirm(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_confirmation()

    graphql.login_with_regular_user()
    data = get_confirm_data(reservation)
    response = graphql(CONFIRM_MUTATION, input_data=data)

    assert response.error_message() == "No permission to update."

    reservation.refresh_from_db()
    assert reservation.state == ReservationStateChoice.CREATED


def test_reservation__confirm__updates_confirmed_at(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_confirmation(confirmed_at=None)

    graphql.login_with_superuser()
    data = get_confirm_data(reservation)
    response = graphql(CONFIRM_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation.refresh_from_db()
    assert reservation.confirmed_at is not None


def test_reservation__confirm__succeeds_if_reservation_has_all_required_fields(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_confirmation(
        reservation_unit__reservation_form=ReservationFormType.CONTACT_INFO_FORM.value,
        reservee_first_name="John",
        reservee_last_name="Doe",
        reservee_email="foo@email.com",
        reservee_phone="12345890",
    )

    graphql.login_with_superuser()
    data = get_confirm_data(reservation)
    response = graphql(CONFIRM_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation.refresh_from_db()
    assert reservation.state == ReservationStateChoice.CONFIRMED


def test_reservation__confirm__fails_if_any_required_field_are_missing(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_confirmation(
        reservation_unit__reservation_form=ReservationFormType.CONTACT_INFO_FORM.value,
        reservee_first_name="John",
        reservee_last_name="Doe",
        reservee_email=None,
        reservee_phone="12345890",
    )

    graphql.login_with_superuser()
    data = get_confirm_data(reservation)
    response = graphql(CONFIRM_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == ["Value for required field 'reservee_email' is missing."]

    reservation.refresh_from_db()
    assert reservation.state == ReservationStateChoice.CREATED


def test_reservation__confirm__fails_if_reservee_type_is_missing(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_confirmation(
        reservation_unit__reservation_form=ReservationFormType.RESERVEE_INFO_FORM.value,
        reservee_first_name="John",
        reservee_last_name="Doe",
        reservee_email="foo@email.com",
        reservee_phone="12345890",
        description="Description",
        reservee_type=None,
    )

    graphql.login_with_superuser()
    data = get_confirm_data(reservation)
    response = graphql(CONFIRM_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == ["Value for required field 'reservee_type' is missing."]

    reservation.refresh_from_db()
    assert reservation.state == ReservationStateChoice.CREATED


@patch_method(VerkkokauppaAPIClient.create_order)
def test_reservation__confirm__does_not_create_order_when_handling_is_required(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_confirmation(
        reservation_unit__payment_type=PaymentType.ONLINE,
        reservation_unit__require_reservation_handling=True,
    )

    graphql.login_with_superuser()
    data = get_confirm_data(reservation)
    response = graphql(CONFIRM_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation.refresh_from_db()
    assert reservation.state == ReservationStateChoice.REQUIRES_HANDLING

    assert PaymentOrder.objects.count() == 0
    assert as_mock(VerkkokauppaAPIClient.create_order).called is False


@patch_method(VerkkokauppaAPIClient.create_order)
def test_reservation__confirm__creates_local_order_when_payment_type_is_on_site(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_confirmation(
        reservation_unit__payment_type=PaymentType.ON_SITE,
        user__preferred_language="fi",
    )

    graphql.login_with_superuser()
    data = get_confirm_data(reservation)
    response = graphql(CONFIRM_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation.refresh_from_db()
    assert reservation.state == ReservationStateChoice.CONFIRMED

    orders = list(PaymentOrder.objects.all())
    assert len(orders) == 1
    assert orders[0].payment_type == PaymentType.ON_SITE
    assert orders[0].status == OrderStatus.PAID_MANUALLY
    assert orders[0].language == reservation.user.preferred_language
    assert orders[0].reservation == reservation

    assert as_mock(VerkkokauppaAPIClient.create_order).called is False


@patch_method(VerkkokauppaAPIClient.create_order)
def test_reservation__confirm__calls_verkkokauppa_api_when_payment_type_is_not_on_site(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_confirmation(
        reservation_unit__payment_type=PaymentType.ONLINE,
        user__preferred_language="fi",
    )

    order = OrderFactory.create()
    as_mock(VerkkokauppaAPIClient.create_order).return_value = order

    graphql.login_with_superuser()
    data = get_confirm_data(reservation)
    response = graphql(CONFIRM_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation.refresh_from_db()
    assert reservation.state == ReservationStateChoice.WAITING_FOR_PAYMENT

    orders = list(PaymentOrder.objects.all())
    assert len(orders) == 1
    assert orders[0].payment_type == PaymentType.ONLINE
    assert orders[0].status == OrderStatus.DRAFT
    assert orders[0].language == reservation.user.preferred_language
    assert orders[0].reservation == reservation
    assert orders[0].remote_id == order.order_id
    assert orders[0].checkout_url == order.checkout_url
    assert orders[0].receipt_url == order.receipt_url

    assert as_mock(VerkkokauppaAPIClient.create_order).called is True


@freeze_time(local_datetime(2024, 1, 1, 0, 5))
@patch_method(VerkkokauppaAPIClient.create_order)
def test_reservation__confirm__paid_in_webshop__uses_tax_rate_of_confirmation_date(graphql: GraphQLClient) -> None:
    tax_level = TaxLevelFactory.create(rates__begins=local_date(2024, 1, 1), rates__percentage=Decimal("25.5"))
    TaxLevelRateFactory.create(tax_level=tax_level, begins=local_date(2000, 1, 1), percentage=Decimal(24))

    reservation = ReservationFactory.create_for_confirmation(
        created_at=local_datetime(2023, 12, 31, 23, 55),
        reservation_unit__payment_type=PaymentType.ONLINE,
        price_lines__tax_level=tax_level,
        price_lines__tax_percentage=Decimal(24),
    )

    as_mock(VerkkokauppaAPIClient.create_order).return_value = OrderFactory.create()

    graphql.login_with_superuser()
    data = get_confirm_data(reservation)
    response = graphql(CONFIRM_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation.refresh_from_db()
    assert reservation.price_lines.get().tax_percentage == Decimal("25.5")

    payment_order = reservation.payment_order
    assert payment_order.price_net == Decimal("9.88")
    assert payment_order.price_vat == Decimal("2.52")
    assert payment_order.price_total == Decimal("12.4")

    order_params: CreateOrderParams = as_mock(VerkkokauppaAPIClient.create_order).call_args.kwargs["order_params"]
    assert order_params.items[0].vat_percentage == Decimal("25.5")
    assert order_params.items[0].price_net == Decimal("9.88")
    assert order_params.items[0].price_vat == Decimal("2.52")


@patch_method(VerkkokauppaAPIClient.create_order, side_effect=CreateOrderError("Test exception"))
@patch_method(SentryLogger.log_exception)
def test_reservation__confirm__does_not_save_when_api_call_fails(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_confirmation(
        reservation_unit__payment_type=PaymentType.ONLINE,
        user__preferred_language="fi",
    )

    graphql.login_with_superuser()
    data = get_confirm_data(reservation)
    response = graphql(CONFIRM_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == ["Upstream service call failed. Unable to confirm the reservation."]
    assert response.field_error_codes() == [error_codes.UPSTREAM_CALL_FAILED]

    reservation.refresh_from_db()
    assert reservation.state == ReservationStateChoice.CREATED
    assert PaymentOrder.objects.count() == 0


@freeze_time(local_datetime(2024, 1, 1, 12))
@patch_method(VerkkokauppaAPIClient.create_order)
def test_reservation__confirm__paid_in_webshop__tax_level_has_no_rate_today(graphql: GraphQLClient) -> None:
    tax_level = TaxLevelFactory.create(name="Yleinen", rates__percentage=Decimal("25.5"))
    reservation = ReservationFactory.create_for_confirmation(
        reservation_unit__payment_type=PaymentType.ONLINE,
        price_lines__tax_level=tax_level,
    )
    tax_level.rates.update(begins=local_date(2024, 1, 2))

    graphql.login_with_superuser()
    data = get_confirm_data(reservation)
    response = graphql(CONFIRM_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == ["Tax level 'Yleinen' has no rate on 2024-01-01"]
    assert response.field_error_codes() == [error_codes.TAX_LEVEL_HAS_NO_RATE]

    reservation.refresh_from_db()
    assert reservation.state == ReservationStateChoice.CREATED
    assert PaymentOrder.objects.exists() is False
    assert as_mock(VerkkokauppaAPIClient.create_order).called is False


@patch_method(VerkkokauppaAPIClient.create_order)
def test_reservation__confirm__saves_empty_receipt_url_when_order_has_none(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_confirmation(
        reservation_unit__payment_type=PaymentType.ONLINE,
        user__preferred_language="fi",
    )

    order = OrderFactory.create(receipt_url=None)
    as_mock(VerkkokauppaAPIClient.create_order).return_value = order

    graphql.login_with_superuser()
    data = get_confirm_data(reservation)
    response = graphql(CONFIRM_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    payment_order = PaymentOrder.objects.get()
    assert payment_order.checkout_url == order.checkout_url
    assert payment_order.receipt_url == ""


def test_reservation__confirm__default_payment_type__on_site(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_confirmation(
        reservation_unit__payment_type=PaymentType.ON_SITE,
    )

    graphql.login_with_superuser()
    data = get_confirm_data(reservation)
    response = graphql(CONFIRM_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    orders = list(PaymentOrder.objects.all())
    assert len(orders) == 1
    assert orders[0].payment_type == PaymentType.ON_SITE


@patch_method(VerkkokauppaAPIClient.create_order)
def test_reservation__confirm__default_payment_type__online(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_confirmation(
        reservation_unit__payment_type=PaymentType.ONLINE,
    )

    as_mock(VerkkokauppaAPIClient.create_order).return_value = OrderFactory.create()

    graphql.login_with_superuser()
    data = get_confirm_data(reservation)
    response = graphql(CONFIRM_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    orders = list(PaymentOrder.objects.all())
    assert len(orders) == 1
    assert orders[0].payment_type == PaymentType.ONLINE

    assert as_mock(VerkkokauppaAPIClient.create_order).called is True


@patch_method(VerkkokauppaAPIClient.create_order)
def test_reservation__confirm__order_row_for_each_price_line_with_its_product(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_confirmation(reservation_unit__payment_type=PaymentType.ONLINE)
    reservation_unit = reservation.reservation_unit
    first_product = reservation_unit.payment_products.get()
    second_sales_item = SalesItemFactory.create()
    second_product = PaymentProductFactory.create(
        reservation_unit=reservation_unit,
        sales_item=second_sales_item,
        merchant=first_product.merchant,
    )
    first_line = reservation.price_lines.get()
    second_line = ReservationPriceLineFactory.create(
        reservation=reservation,
        amount=Decimal(10),
        sales_item=second_sales_item,
        tax_level=second_sales_item.tax_level,
    )

    as_mock(VerkkokauppaAPIClient.create_order).return_value = OrderFactory.create()

    graphql.login_with_superuser()
    data = get_confirm_data(reservation)
    response = graphql(CONFIRM_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    order_params: CreateOrderParams = as_mock(VerkkokauppaAPIClient.create_order).call_args.kwargs["order_params"]
    assert [item.product_id for item in order_params.items] == [first_product.pk, second_product.pk]

    first_line.refresh_from_db()
    second_line.refresh_from_db()
    assert first_line.payment_product == first_product
    assert second_line.payment_product == second_product


@patch_method(VerkkokauppaAPIClient.create_order)
def test_reservation__confirm__price_line_sales_item_has_no_product(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_confirmation(reservation_unit__payment_type=PaymentType.ONLINE)
    sales_item = SalesItemFactory.create()
    ReservationPriceLineFactory.create(
        reservation=reservation,
        amount=Decimal(10),
        sales_item=sales_item,
        tax_level=sales_item.tax_level,
    )

    graphql.login_with_superuser()
    data = get_confirm_data(reservation)
    response = graphql(CONFIRM_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == ["Reservation unit is missing payment product"]

    assert as_mock(VerkkokauppaAPIClient.create_order).called is False
    assert PaymentOrder.objects.exists() is False


@patch_method(VerkkokauppaAPIClient.create_order)
def test_reservation__confirm__paid_price_line_has_no_sales_item(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_confirmation(reservation_unit__payment_type=PaymentType.ONLINE)
    ReservationPriceLineFactory.create(reservation=reservation, amount=Decimal(10), sales_item=None)

    graphql.login_with_superuser()
    data = get_confirm_data(reservation)
    response = graphql(CONFIRM_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == ["Reservation unit is missing payment product"]

    assert as_mock(VerkkokauppaAPIClient.create_order).called is False


@patch_method(VerkkokauppaAPIClient.create_order)
def test_reservation__confirm__product_of_other_merchant_is_not_used(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_confirmation(reservation_unit__payment_type=PaymentType.ONLINE)
    reservation_unit = reservation.reservation_unit
    reservation_unit.payment_merchant = PaymentMerchantFactory.create()
    reservation_unit.save()

    graphql.login_with_superuser()
    data = get_confirm_data(reservation)
    response = graphql(CONFIRM_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == ["Reservation unit is missing payment product"]

    assert as_mock(VerkkokauppaAPIClient.create_order).called is False


@patch_method(VerkkokauppaAPIClient.create_order)
def test_reservation__confirm__default_payment_type__online_or_invoice(graphql: GraphQLClient) -> None:
    sales_item = SalesItemFactory.create(material="12345678")
    reservation = ReservationFactory.create_for_confirmation(
        # Required params for invoicing to work
        reservee_type=ReserveeType.COMPANY,
        reservation_unit__payment_type=PaymentType.ONLINE_OR_INVOICE,
        reservation_unit__own_price__tax_level=sales_item.tax_level,
        reservation_unit__own_price__sales_item=sales_item,
        reservation_unit__payment_accounting__product_invoicing_sales_org="2900",
        reservation_unit__payment_accounting__product_invoicing_sales_office="2911",
        reservation_unit__payment_accounting__product_invoicing_material="12345678",
        reservation_unit__payment_accounting__product_invoicing_order_type="ZTY1",
    )

    as_mock(VerkkokauppaAPIClient.create_order).return_value = OrderFactory.create()

    graphql.login_with_superuser()
    data = get_confirm_data(reservation)
    response = graphql(CONFIRM_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    orders = list(PaymentOrder.objects.all())
    assert len(orders) == 1
    assert orders[0].payment_type == PaymentType.ONLINE_OR_INVOICE

    assert as_mock(VerkkokauppaAPIClient.create_order).called is True

    # 'invoicing_date' parameter is given so that invoicing is show in Verkkokauppa UI
    order_params: CreateOrderParams = as_mock(VerkkokauppaAPIClient.create_order).call_args.kwargs["order_params"]
    assert order_params.items[0].invoicing_date is not None


@freeze_time(local_datetime(2030, 1, 1, 12))
@patch_method(VerkkokauppaAPIClient.create_order)
def test_reservation__confirm__invoicing_date_is_local_begin_date(graphql: GraphQLClient) -> None:
    sales_item = SalesItemFactory.create(material="12345678")
    reservation = ReservationFactory.create_for_confirmation(
        begins_at=local_datetime(2030, 1, 10, 1),
        ends_at=local_datetime(2030, 1, 10, 2),
        reservee_type=ReserveeType.COMPANY,
        reservation_unit__payment_type=PaymentType.ONLINE_OR_INVOICE,
        reservation_unit__own_price__tax_level=sales_item.tax_level,
        reservation_unit__own_price__sales_item=sales_item,
        reservation_unit__payment_accounting__product_invoicing_sales_org="2900",
        reservation_unit__payment_accounting__product_invoicing_sales_office="2911",
        reservation_unit__payment_accounting__product_invoicing_material="12345678",
        reservation_unit__payment_accounting__product_invoicing_order_type="ZTY1",
    )

    as_mock(VerkkokauppaAPIClient.create_order).return_value = OrderFactory.create()

    graphql.login_with_superuser()
    data = get_confirm_data(reservation)
    response = graphql(CONFIRM_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    order_params: CreateOrderParams = as_mock(VerkkokauppaAPIClient.create_order).call_args.kwargs["order_params"]
    assert order_params.items[0].invoicing_date == datetime.date(2030, 1, 10)


@patch_method(VerkkokauppaAPIClient.create_order)
def test_reservation__confirm__no_invoicing__reservee_type_missing(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_confirmation(
        reservee_type=None,
        reservation_unit__payment_type=PaymentType.ONLINE_OR_INVOICE,
        reservation_unit__payment_accounting__product_invoicing_sales_org="2900",
        reservation_unit__payment_accounting__product_invoicing_sales_office="2911",
        reservation_unit__payment_accounting__product_invoicing_material="12345678",
        reservation_unit__payment_accounting__product_invoicing_order_type="ZTY1",
    )

    as_mock(VerkkokauppaAPIClient.create_order).return_value = OrderFactory.create()

    graphql.login_with_superuser()
    data = get_confirm_data(reservation)
    response = graphql(CONFIRM_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    order_params: CreateOrderParams = as_mock(VerkkokauppaAPIClient.create_order).call_args.kwargs["order_params"]
    assert order_params.items[0].invoicing_date is None


@patch_method(VerkkokauppaAPIClient.create_order)
def test_reservation__confirm__no_invoicing__nonprofit_without_identifier(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_confirmation(
        reservee_type=ReserveeType.NONPROFIT,
        reservee_identifier="",
        reservation_unit__payment_type=PaymentType.ONLINE_OR_INVOICE,
        reservation_unit__payment_accounting__product_invoicing_sales_org="2900",
        reservation_unit__payment_accounting__product_invoicing_sales_office="2911",
        reservation_unit__payment_accounting__product_invoicing_material="12345678",
        reservation_unit__payment_accounting__product_invoicing_order_type="ZTY1",
    )

    as_mock(VerkkokauppaAPIClient.create_order).return_value = OrderFactory.create()

    graphql.login_with_superuser()
    data = get_confirm_data(reservation)
    response = graphql(CONFIRM_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    order_params: CreateOrderParams = as_mock(VerkkokauppaAPIClient.create_order).call_args.kwargs["order_params"]
    assert order_params.items[0].invoicing_date is None


@patch_method(VerkkokauppaAPIClient.create_order)
def test_reservation__confirm__no_invoicing__payment_type_online(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_confirmation(
        reservee_type=ReserveeType.COMPANY,
        reservation_unit__payment_type=PaymentType.ONLINE,
        reservation_unit__payment_accounting__product_invoicing_sales_org="2900",
        reservation_unit__payment_accounting__product_invoicing_sales_office="2911",
        reservation_unit__payment_accounting__product_invoicing_material="12345678",
        reservation_unit__payment_accounting__product_invoicing_order_type="ZTY1",
    )

    as_mock(VerkkokauppaAPIClient.create_order).return_value = OrderFactory.create()

    graphql.login_with_superuser()
    data = get_confirm_data(reservation)
    response = graphql(CONFIRM_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    order_params: CreateOrderParams = as_mock(VerkkokauppaAPIClient.create_order).call_args.kwargs["order_params"]
    assert order_params.items[0].invoicing_date is None


@patch_method(VerkkokauppaAPIClient.create_order)
def test_reservation__confirm__no_invoicing__sales_item_without_material(graphql: GraphQLClient) -> None:
    sales_item = SalesItemFactory.create(material="")
    reservation = ReservationFactory.create_for_confirmation(
        reservee_type=ReserveeType.COMPANY,
        reservation_unit__payment_type=PaymentType.ONLINE_OR_INVOICE,
        reservation_unit__own_price__tax_level=sales_item.tax_level,
        reservation_unit__own_price__sales_item=sales_item,
        reservation_unit__payment_accounting__product_invoicing_sales_org="2900",
        reservation_unit__payment_accounting__product_invoicing_sales_office="2911",
        reservation_unit__payment_accounting__product_invoicing_material="12345678",
        reservation_unit__payment_accounting__product_invoicing_order_type="ZTY1",
    )

    as_mock(VerkkokauppaAPIClient.create_order).return_value = OrderFactory.create()

    graphql.login_with_superuser()
    data = get_confirm_data(reservation)
    response = graphql(CONFIRM_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    order_params: CreateOrderParams = as_mock(VerkkokauppaAPIClient.create_order).call_args.kwargs["order_params"]
    assert order_params.items[0].invoicing_date is None


@patch_method(VerkkokauppaAPIClient.create_order)
def test_reservation__confirm__no_invoicing__one_sales_item_without_material(graphql: GraphQLClient) -> None:
    sales_item = SalesItemFactory.create(material="12345678")
    reservation = ReservationFactory.create_for_confirmation(
        reservee_type=ReserveeType.COMPANY,
        reservation_unit__payment_type=PaymentType.ONLINE_OR_INVOICE,
        reservation_unit__own_price__tax_level=sales_item.tax_level,
        reservation_unit__own_price__sales_item=sales_item,
        reservation_unit__payment_accounting__product_invoicing_sales_org="2900",
        reservation_unit__payment_accounting__product_invoicing_sales_office="2911",
        reservation_unit__payment_accounting__product_invoicing_material="12345678",
        reservation_unit__payment_accounting__product_invoicing_order_type="ZTY1",
    )
    sales_item_without_material = SalesItemFactory.create(material="")
    PaymentProductFactory.create(
        reservation_unit=reservation.reservation_unit,
        sales_item=sales_item_without_material,
        merchant=reservation.reservation_unit.actions.get_merchant(),
    )
    ReservationPriceLineFactory.create(
        reservation=reservation,
        amount=Decimal(10),
        sales_item=sales_item_without_material,
        tax_level=sales_item_without_material.tax_level,
    )

    as_mock(VerkkokauppaAPIClient.create_order).return_value = OrderFactory.create()

    graphql.login_with_superuser()
    data = get_confirm_data(reservation)
    response = graphql(CONFIRM_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    order_params: CreateOrderParams = as_mock(VerkkokauppaAPIClient.create_order).call_args.kwargs["order_params"]
    assert [item.invoicing_date for item in order_params.items] == [None, None]


@patch_method(VerkkokauppaAPIClient.create_order)
def test_reservation__confirm__no_invoicing__no_payment_accounting(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_confirmation(
        reservee_type=ReserveeType.COMPANY,
        reservation_unit__payment_type=PaymentType.ONLINE_OR_INVOICE,
        reservation_unit__payment_accounting=None,
    )

    as_mock(VerkkokauppaAPIClient.create_order).return_value = OrderFactory.create()

    graphql.login_with_superuser()
    data = get_confirm_data(reservation)
    response = graphql(CONFIRM_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    order_params: CreateOrderParams = as_mock(VerkkokauppaAPIClient.create_order).call_args.kwargs["order_params"]
    assert order_params.items[0].invoicing_date is None


def test_reservation__confirm__cannot_confirm_if_order_exists(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_confirmation()
    PaymentOrderFactory.create(reservation=reservation)

    graphql.login_with_superuser()
    data = get_confirm_data(reservation)
    response = graphql(CONFIRM_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == [
        "Reservation cannot be changed anymore because it is attached to a payment order"
    ]


def test_reservation__confirm__order_not_created_when_price_is_zero(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_confirmation(price_lines__amount=Decimal(0))

    graphql.login_with_superuser()
    data = get_confirm_data(reservation)
    response = graphql(CONFIRM_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors
    assert PaymentOrder.objects.count() == 0


@patch_method(VerkkokauppaAPIClient.create_order)
def test_reservation__confirm__return_order_data(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_confirmation(
        reservation_unit__payment_type=PaymentType.ONLINE,
    )

    as_mock(VerkkokauppaAPIClient.create_order).return_value = OrderFactory.create()

    fields = "state order { paymentType checkoutUrl }"
    query = build_mutation("confirmReservation", "ReservationConfirmMutation", fields=fields)

    graphql.login_with_superuser()
    data = get_confirm_data(reservation)
    response = graphql(query, input_data=data)

    assert response.has_errors is False, response.errors

    assert as_mock(VerkkokauppaAPIClient.create_order).called is True

    reservation.refresh_from_db()

    assert response.first_query_object == {
        "state": reservation.state.upper(),
        "order": {
            "checkoutUrl": "https://checkout.url",
            "paymentType": reservation.payment_order.payment_type,
        },
    }


def test_reservation__confirm__payment_type_online_requires_payment_product(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_confirmation(
        reservation_unit__payment_product=None,
        reservation_unit__payment_type=PaymentType.ONLINE,
    )

    graphql.login_with_superuser()
    data = get_confirm_data(reservation)
    response = graphql(CONFIRM_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == ["Reservation unit is missing payment product"]


def test_reservation__confirm__payment_type_onsite_doesnt_require_payment_product(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_confirmation(
        reservation_unit__payment_product=None,
        reservation_unit__payment_type=PaymentType.ON_SITE,
    )

    graphql.login_with_superuser()
    data = get_confirm_data(reservation)
    response = graphql(CONFIRM_MUTATION, input_data=data)

    assert response.has_errors is False, response


def test_reservation__confirm__without_price_and_with_free_pricing_does_not_require_payment_product(
    graphql: GraphQLClient,
) -> None:
    reservation = ReservationFactory.create_for_confirmation(
        reservation_unit__payment_product=None,
        reservation_unit__own_price__amount=0,
        price_lines__amount=Decimal(0),
    )

    graphql.login_with_superuser()
    data = get_confirm_data(reservation)
    response = graphql(CONFIRM_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation.refresh_from_db()
    assert reservation.state == ReservationStateChoice.CONFIRMED

    assert PaymentOrder.objects.count() == 0


@patch_method(PindoraClient.get_reservation, side_effect=PindoraNotFoundError("Not found"))  # Called by email sending
@patch_method(PindoraService.activate_access_code)
def test_reservation__confirm__pindora_api__call_succeeds(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_confirmation(
        access_type=AccessType.ACCESS_CODE,
        access_code_is_active=False,
    )

    graphql.login_with_superuser()
    data = get_confirm_data(reservation)
    response = graphql(CONFIRM_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation.refresh_from_db()
    assert reservation.state == ReservationStateChoice.CONFIRMED

    assert as_mock(PindoraService.activate_access_code).call_count == 1


@patch_method(PindoraClient.get_reservation, side_effect=PindoraNotFoundError("Not found"))  # Called by email sending
@patch_method(PindoraService.activate_access_code, side_effect=PindoraAPIError("Error"))
@patch_method(SentryLogger.log_exception)
def test_reservation__confirm__pindora_api__call_fails(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_confirmation(
        access_type=AccessType.ACCESS_CODE,
        access_code_is_active=False,
    )

    graphql.login_with_superuser()
    data = get_confirm_data(reservation)
    response = graphql(CONFIRM_MUTATION, input_data=data)

    # Request is still successful, even if Pindora API call fails
    assert response.has_errors is False, response.errors

    reservation.refresh_from_db()
    assert reservation.state == ReservationStateChoice.CONFIRMED
    assert reservation.access_code_is_active is False

    assert as_mock(PindoraService.activate_access_code).call_count == 1

    assert as_mock(SentryLogger.log_exception).called is True
