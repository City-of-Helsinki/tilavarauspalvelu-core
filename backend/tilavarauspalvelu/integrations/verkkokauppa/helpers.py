import datetime
import uuid
from decimal import Decimal
from typing import TYPE_CHECKING, overload

from django.conf import settings
from django.urls import reverse

from tilavarauspalvelu.exceptions import MissingValueError
from tilavarauspalvelu.integrations.verkkokauppa.exceptions import UnsupportedMetaKeyError
from tilavarauspalvelu.integrations.verkkokauppa.order.types import (
    CreateOrderParams,
    CreateSubscriptionOrderParams,
    Order,
    OrderCustomer,
    OrderItemMetaParams,
    OrderItemParams,
    WebShopOrderStatus,
)
from tilavarauspalvelu.translation import get_attr_by_language
from utils.date_utils import DEFAULT_TIMEZONE, from_iso_format, local_datetime, localized_short_weekday, utc_datetime
from utils.decimal_utils import round_decimal

if TYPE_CHECKING:
    from tilavarauspalvelu.models import Application, Reservation, ReservationPriceLine, ReservationUnit


@overload
def parse_datetime(string: str) -> datetime.datetime: ...


@overload
def parse_datetime(string: None) -> None: ...


def parse_datetime(string: str | None) -> datetime.datetime | None:
    if string is None:
        return None

    return from_iso_format(string, timezone=settings.VERKKOKAUPPA_TIMEZONE)


def get_formatted_reservation_time(reservation: Reservation) -> str:
    """
    Weekday is localized based on user's preferred language, but rest
    of the format is always the same: ww dd.mm.yyyy hh:mm-hh:mm
    """
    begin = reservation.begins_at.astimezone(DEFAULT_TIMEZONE)
    end = reservation.ends_at.astimezone(DEFAULT_TIMEZONE)

    preferred_language = reservation.user.get_preferred_language()
    weekday = localized_short_weekday(begin.weekday(), preferred_language)
    date = f"{begin.day}.{begin.month}.{begin.year}"
    start_time = begin.strftime("%H:%M")
    end_time = end.strftime("%H:%M")

    return begin.strftime(f"{weekday} {date} {start_time}-{end_time}")


def get_meta_label(key: str, reservation: Reservation) -> str:
    labels = {
        "reservationPeriod": {
            "fi": "Varausaika",
            "en": "Booking time",
            "sv": "Bokningstiden",
        },
        "reservationNumber": {
            "fi": "Varausnumero",
            "en": "Booking number",
            "sv": "Bokningsnummer",
        },
    }
    if key not in labels:
        msg = f"Invalid meta label key '{key}'"
        raise UnsupportedMetaKeyError(msg)

    preferred_language = reservation.user.get_preferred_language()
    return labels[key][preferred_language]


def get_verkkokauppa_order_params(
    reservation: Reservation,
    *,
    invoicing_date: datetime.date | None = None,
) -> CreateOrderParams:
    """
    One order row for each price line with a positive final amount.
    The price lines must have their payment products.
    """
    reservation_unit: ReservationUnit = reservation.reservation_unit
    preferred_language = reservation.user.get_preferred_language()
    reservation_unit_name = getattr(reservation_unit, f"name_{preferred_language}", reservation_unit.name)
    unit_name = getattr(reservation_unit.unit, f"name_{preferred_language}", reservation_unit.unit.name)

    order_expiration = datetime.timedelta(minutes=settings.VERKKOKAUPPA_ORDER_EXPIRATION_MINUTES)
    last_valid_purchase_datetime = (utc_datetime() + order_expiration).astimezone(DEFAULT_TIMEZONE)

    price_lines: list[ReservationPriceLine] = list(reservation.price_lines.order_by("pk"))

    items: list[OrderItemParams] = []
    for line in price_lines:
        final_amount = line.amount if line.override_amount is None else line.override_amount
        if final_amount <= 0:
            continue

        # Callers validate that the price lines have their payment products.
        if line.payment_product_id is None:
            msg = "A paid price line of an order has a payment product."
            raise MissingValueError(msg)

        net_amount = round_decimal(final_amount / (1 + line.tax_percentage / Decimal(100)), 2)
        vat_amount = final_amount - net_amount

        product_name = f"{reservation_unit_name}, {unit_name}"
        description = get_attr_by_language(line, "description", preferred_language)
        if description:
            product_name = f"{product_name}, {description}"

        item = OrderItemParams(
            product_id=line.payment_product_id,
            product_name=product_name,
            quantity=1,
            unit="pcs",
            row_price_net=net_amount,
            row_price_vat=vat_amount,
            row_price_total=final_amount,
            price_net=net_amount,
            price_vat=vat_amount,
            price_gross=final_amount,
            vat_percentage=line.tax_percentage,
            invoicing_date=invoicing_date,
            meta=[
                OrderItemMetaParams(
                    key="namespaceProductId",
                    value=str(reservation_unit.ext_uuid),
                    label=None,
                    visible_in_checkout=False,
                    ordinal="0",
                ),
                OrderItemMetaParams(
                    key="reservationPeriod",
                    value=get_formatted_reservation_time(reservation),
                    label=get_meta_label("reservationPeriod", reservation),
                    visible_in_checkout=True,
                    ordinal="1",
                ),
                OrderItemMetaParams(
                    key="reservationNumber",
                    value=str(reservation.pk),
                    label=get_meta_label("reservationNumber", reservation),
                    visible_in_checkout=True,
                    ordinal="2",
                ),
            ],
        )
        items.append(item)

    return CreateOrderParams(
        namespace=settings.VERKKOKAUPPA_NAMESPACE,
        user=reservation.user.uuid,
        language=reservation.user.get_preferred_language(),
        items=items,
        price_net=Decimal(sum(item.row_price_net for item in items)),
        price_vat=Decimal(sum(item.row_price_vat for item in items)),
        price_total=Decimal(sum(item.row_price_total for item in items)),
        customer=OrderCustomer(
            first_name=reservation.user.first_name,
            last_name=reservation.user.last_name,
            email=reservation.user.email,
            phone="",
        ),
        last_valid_purchase_datetime=last_valid_purchase_datetime,
    )


def create_mock_verkkokauppa_order(reservation: Reservation) -> Order:
    order_uuid = uuid.uuid4()

    # Assume that the first URL in CORS_ALLOWED_ORIGINS is the backend URL
    base_url = settings.MOCK_VERKKOKAUPPA_BACKEND_URL.strip("/")
    # Reservation URI in the django admin
    mock_verkkokauppa_checkout_url = reverse("mock_verkkokauppa:checkout", args=[order_uuid]).strip("/")
    admin_url = reverse("admin:tilavarauspalvelu_reservation_change", args=[reservation.id]).strip("/")

    return Order(
        order_id=order_uuid,
        namespace=settings.VERKKOKAUPPA_NAMESPACE,
        user="test-user",
        created_at=local_datetime(),
        items=[],
        price_net=reservation.total_price_net,
        price_vat=reservation.total_vat_amount,
        price_total=reservation.total_price,
        customer=OrderCustomer(
            first_name=reservation.user.first_name,
            last_name=reservation.user.last_name,
            email=reservation.user.email,
            phone="",
        ),
        status=WebShopOrderStatus.DRAFT,
        subscription_id=None,
        type="order",
        checkout_url=f"{base_url}/{mock_verkkokauppa_checkout_url}/",
        receipt_url=f"{base_url}/{admin_url}/?",
    )


def get_verkkokauppa_subscription_order_params(
    application: Application,
    *,
    invoicing_date: datetime.date,
) -> CreateSubscriptionOrderParams:
    """The order with which the applicant confirms the application before the confirmation deadline of its round."""
    confirmation_deadline = application.application_round.confirmation_deadline

    # Callers check that the round has a confirmation deadline.
    if confirmation_deadline is None:
        msg = "The application round of a subscription order has a confirmation deadline."
        raise MissingValueError(msg)

    return CreateSubscriptionOrderParams(
        namespace=settings.VERKKOKAUPPA_NAMESPACE,
        user=application.user.uuid,
        language=application.user.get_preferred_language(),
        customer=OrderCustomer(
            first_name=application.user.first_name,
            last_name=application.user.last_name,
            email=application.user.email,
            phone="",
        ),
        invoicing_date=invoicing_date,
        last_valid_purchase_datetime=confirmation_deadline.astimezone(DEFAULT_TIMEZONE),
    )


def create_mock_verkkokauppa_subscription_order(application: Application) -> Order:
    order_uuid = uuid.uuid4()

    base_url = settings.MOCK_VERKKOKAUPPA_BACKEND_URL.strip("/")
    mock_verkkokauppa_checkout_url = reverse("mock_verkkokauppa:checkout", args=[order_uuid]).strip("/")

    return Order(
        order_id=order_uuid,
        namespace=settings.VERKKOKAUPPA_NAMESPACE,
        user="test-user",
        created_at=local_datetime(),
        items=[],
        price_net=None,
        price_vat=None,
        price_total=None,
        customer=OrderCustomer(
            first_name=application.user.first_name,
            last_name=application.user.last_name,
            email=application.user.email,
            phone="",
        ),
        status=WebShopOrderStatus.DRAFT,
        subscription_id=None,
        type="subscription",
        checkout_url=f"{base_url}/{mock_verkkokauppa_checkout_url}/",
        receipt_url=None,
    )
