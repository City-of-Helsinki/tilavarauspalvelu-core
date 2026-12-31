import dataclasses
import datetime
from typing import TYPE_CHECKING, Literal

from django.conf import settings
from django.db import transaction
from django.utils.translation import pgettext
from icalendar import Calendar, Event, Timezone, TimezoneDaylight, TimezoneStandard
from whenever import Instant

from tilavarauspalvelu.enums import (
    CalendarProperty,
    EventProperty,
    OrderStatus,
    PaymentType,
    ReservationFormType,
    ReservationStateChoice,
    ReserveeType,
    TimezoneProperty,
    TimezoneRuleProperty,
)
from tilavarauspalvelu.exceptions import (
    InvalidPaymentTypeError,
    MissingValueError,
    ReservationOrderCreationError,
    UnhandledChoiceError,
)
from tilavarauspalvelu.integrations.sentry import SentryLogger
from tilavarauspalvelu.integrations.verkkokauppa.helpers import (
    create_mock_verkkokauppa_order,
    get_verkkokauppa_order_params,
)
from tilavarauspalvelu.integrations.verkkokauppa.order.exceptions import CreateOrderError
from tilavarauspalvelu.integrations.verkkokauppa.verkkokauppa_api_client import VerkkokauppaAPIClient
from tilavarauspalvelu.models import ApplicationSection, PaymentOrder, Reservation
from tilavarauspalvelu.services.pricing.price_lines import set_price_line_taxes
from tilavarauspalvelu.translation import get_attr_by_language, get_translated
from utils.date_utils import DEFAULT_TIMEZONE, local_date, local_date_of, local_datetime

if TYPE_CHECKING:
    from tilavarauspalvelu.integrations.verkkokauppa.order.types import Order
    from tilavarauspalvelu.models import (
        PaymentProduct,
        ReservationPriceLine,
        ReservationUnit,
        ReservationUnitAccessType,
        Unit,
    )
    from tilavarauspalvelu.models.reservation.queryset import ReservationQuerySet
    from tilavarauspalvelu.typing import Lang

__all__ = [
    "ReservationActions",
]


@dataclasses.dataclass(slots=True, frozen=True)
class ReservationActions:
    reservation: Reservation

    def to_ical(self) -> bytes:
        language = self.reservation.user.get_preferred_language()

        cal = Calendar()
        cal.add(CalendarProperty.VERSION, "2.0")
        cal.add(CalendarProperty.PRODID, "-//Helsinki City//NONSGML Varaamo//FI")

        cal.add_component(self._get_ical_timezone())
        cal.add_component(self._get_ical_event(language=language))

        return cal.to_ical()

    def _get_ical_timezone(self) -> Timezone:
        """Adds timezone information to the ical calendar event."""
        # Note: This assumes that the ical Event is created in 'Europe/Helsinki' timezone.
        timezone = Timezone()
        timezone.add(TimezoneProperty.TZID, settings.TIME_ZONE)

        # Taken from outlook generated 'ical' files.
        # These assumptions are valid for timezone which observe European Summer Time
        # as currently defined (EU directive 2000/84/EC).
        standard_start = datetime.datetime(1601, 10, 28, 4, 0, 0)  # noqa: DTZ001
        daylight_start = datetime.datetime(1601, 3, 25, 3, 0, 0)  # noqa: DTZ001

        standard = TimezoneStandard()
        standard.add(name=TimezoneRuleProperty.DTSTART, value=standard_start)
        standard.add(
            name=TimezoneRuleProperty.RRULE,
            value={"FREQ": "YEARLY", "BYDAY": "-1SU", "BYMONTH": 10},
        )
        standard.add(name=TimezoneRuleProperty.TZOFFSETFROM, value=datetime.timedelta(hours=3))
        standard.add(name=TimezoneRuleProperty.TZOFFSETTO, value=datetime.timedelta(hours=2))

        daylight = TimezoneDaylight()
        daylight.add(name=TimezoneRuleProperty.DTSTART, value=daylight_start)
        daylight.add(
            name=TimezoneRuleProperty.RRULE,
            value={"FREQ": "YEARLY", "BYDAY": "-1SU", "BYMONTH": 3},
        )
        daylight.add(name=TimezoneRuleProperty.TZOFFSETFROM, value=datetime.timedelta(hours=2))
        daylight.add(name=TimezoneRuleProperty.TZOFFSETTO, value=datetime.timedelta(hours=3))

        timezone.add_component(standard)
        timezone.add_component(daylight)
        return timezone

    def _get_ical_event(self, *, language: Lang) -> Event:
        """Adds the actual event information to the ical file."""
        ical_event = Event()

        unit: Unit = self.reservation.reservation_unit.unit

        site_name = str(settings.EMAIL_VARAAMO_EXT_LINK).removesuffix("/")
        # This should be unique such that if another iCal file is created
        # for the same reservation, it will be the same as the previous one.
        uid = f"varaamo.reservation.{self.reservation.pk}@{site_name}"
        summary = self.get_ical_summary(language=language)
        description = self.get_ical_description(site_name=site_name, language=language)

        ical_event.add(name=EventProperty.UID, value=uid)
        ical_event.add(name=EventProperty.DTSTAMP, value=local_datetime())
        ical_event.add(name=EventProperty.DTSTART, value=self.reservation.begins_at.astimezone(DEFAULT_TIMEZONE))
        ical_event.add(name=EventProperty.DTEND, value=self.reservation.ends_at.astimezone(DEFAULT_TIMEZONE))

        ical_event.add(name=EventProperty.SUMMARY, value=summary)
        ical_event.add(name=EventProperty.DESCRIPTION, value=description, parameters={"FMTTYPE": "text/html"})
        ical_event.add(name=EventProperty.X_ALT_DESC, value=description, parameters={"FMTTYPE": "text/html"})

        ical_event.add(name=EventProperty.LOCATION, value=unit.address)
        if unit.coordinates is not None:
            ical_event.add(name=EventProperty.GEO, value=(unit.lat, unit.lon))

        return ical_event

    @get_translated
    def get_ical_summary(self, *, language: Lang = "fi") -> str:
        unit: Unit = self.reservation.reservation_unit.unit
        unit_name = get_attr_by_language(unit, "name", language)
        return pgettext("ICAL", "Reservation for %(name)s") % {"name": unit_name}

    @get_translated
    def get_ical_description(self, *, site_name: str, language: Lang = "fi") -> str:
        reservation_unit: ReservationUnit = self.reservation.reservation_unit
        unit: Unit = reservation_unit.unit
        begin = self.reservation.begins_at.astimezone(DEFAULT_TIMEZONE)
        end = self.reservation.ends_at.astimezone(DEFAULT_TIMEZONE)

        title = pgettext("ICAL", "Booking details")
        reservation_unit_name = get_attr_by_language(reservation_unit, "name", language)
        unit_name = get_attr_by_language(unit, "name", language)
        address = unit.address
        start_date = local_date_of(begin).strftime("%d.%m.%Y")
        start_time = begin.time().strftime("%H:%M")
        end_date = local_date_of(end).strftime("%d.%m.%Y")
        end_time = end.time().strftime("%H:%M")
        time_delimiter = pgettext("ICAL", "at")

        if language == "sv":
            site_name += "/sv"
        elif language == "en":
            site_name += "/en"

        from_ = pgettext("ICAL", "From")
        to_ = pgettext("ICAL", "To")

        text = pgettext("ICAL", "My bookings")
        text = f"{text!r}"
        link = f"<a href='{site_name}/reservations'>" + text + "</a>"

        footer = pgettext(
            "ICAL",
            # NOTE: Must format like this (not in braces '()' for example) so that translations pick it up.
            "Manage your booking at Varaamo. You can check the details of your booking and Varaamo's "
            "terms of contract and cancellation on the %(my_bookings)s page.",
        ) % {
            "my_bookings": link,
        }

        return (
            f"<!DOCTYPE html>"
            f"<html lang='{language}'>"
            f"<body>"
            f"<h3>{title}</h3>"
            f"<p>{reservation_unit_name}, {unit_name}, {address}</p>"
            f"<p>{from_}: {start_date} {time_delimiter} {start_time}</p>"
            f"<p>{to_}: {end_date} {time_delimiter} {end_time}</p>"
            f"<p>{footer}</p>"
            f"</body>"
            f"</html>"
        )

    def get_email_reservee_name(self) -> str:
        # Note: Different from 'reservation.reservee_name' (simpler, mainly)
        if self.reservation.reservee_type in {ReserveeType.INDIVIDUAL.value, None}:
            return f"{self.reservation.reservee_first_name} {self.reservation.reservee_last_name}".strip()
        return self.reservation.reservee_organisation_name

    def get_instructions(self, *, kind: Literal["confirmed", "pending", "cancelled"], language: Lang) -> str:
        return get_attr_by_language(self.reservation.reservation_unit, f"reservation_{kind}_instructions", language)

    def can_apply_for_discount(self) -> bool:
        """The customer can apply for a discount, if a price line of the reservation allows it."""
        return self.reservation.price_lines.filter(can_apply_for_discount=True).exists()

    def get_application_section(self) -> ApplicationSection | None:
        return ApplicationSection.objects.filter(
            reservation_unit_options__allocated_time_slots__reservation_series__reservations=self.reservation
        ).first()

    def get_state_on_reservation_confirmed(self, payment_type: PaymentType | None) -> ReservationStateChoice:
        if self.reservation.requires_handling:
            return ReservationStateChoice.REQUIRES_HANDLING

        if self.reservation.total_price_net > 0 and payment_type != PaymentType.ON_SITE:
            return ReservationStateChoice.WAITING_FOR_PAYMENT

        return ReservationStateChoice.CONFIRMED

    def get_required_fields(
        self,
        *,
        reservee_type: ReserveeType | None = None,
    ) -> list[str]:
        reservation_form = self.reservation.reservation_unit.reservation_form

        required_fields = [
            "reservee_first_name",
            "reservee_last_name",
            "reservee_email",
            "reservee_phone",
        ]
        if reservation_form == ReservationFormType.CONTACT_INFO_FORM:
            return required_fields

        if reservee_type is None:
            reservee_type = self.reservation.reservee_type

        if reservee_type == ReserveeType.NONPROFIT:
            required_fields += [
                "reservee_organisation_name",
            ]
        elif reservee_type == ReserveeType.COMPANY:
            required_fields += [
                "reservee_organisation_name",
                "reservee_identifier",
            ]

        required_fields += [
            "description",
            "reservee_type",
        ]
        if reservation_form == ReservationFormType.RESERVEE_INFO_FORM:
            return required_fields

        required_fields += [
            "purpose",
            "num_persons",
            "municipality",
        ]
        if reservation_form == ReservationFormType.PURPOSE_FORM:
            return required_fields

        required_fields += [
            "age_group",
        ]
        if reservation_form == ReservationFormType.AGE_GROUP_FORM:
            return required_fields

        msg = f"Unknown reservation form type: {reservation_form}"
        raise UnhandledChoiceError(msg)

    def create_payment_order_paid_immediately(self, payment_type: PaymentType) -> PaymentOrder:
        if payment_type == PaymentType.ON_SITE:
            return self.create_payment_order_paid_on_site()
        return self.create_payment_order_paid_online(payment_type)

    def create_payment_order_paid_after_handling(
        self,
        payment_type: PaymentType,
        handled_payment_due_by: datetime.datetime,
    ) -> PaymentOrder:
        if payment_type == PaymentType.ON_SITE:
            return self.create_payment_order_paid_on_site()

        return self.create_payment_order_pending_after_handling(
            payment_type=payment_type,
            handled_payment_due_by=handled_payment_due_by,
        )

    def create_payment_order_paid_online(self, payment_type: PaymentType) -> PaymentOrder:
        if payment_type not in PaymentType.requires_verkkokauppa:
            msg = f"Payment type {payment_type!r} cannot be paid online"
            raise InvalidPaymentTypeError(msg)

        verkkokauppa_order = self.create_order_in_verkkokauppa()

        # The order creation fails if Verkkokauppa returns no checkout URL.
        if verkkokauppa_order.checkout_url is None:
            msg = "A created order has a checkout URL."
            raise MissingValueError(msg)

        return PaymentOrder.objects.create(
            payment_type=payment_type,
            status=OrderStatus.DRAFT,
            language=self.reservation.user.get_preferred_language(),
            price_net=self.reservation.total_price_net,
            price_vat=self.reservation.total_vat_amount,
            price_total=self.reservation.total_price,
            reservation=self.reservation,
            reservation_user_uuid=self.reservation.user.uuid,
            remote_id=verkkokauppa_order.order_id,
            checkout_url=verkkokauppa_order.checkout_url,
            receipt_url=verkkokauppa_order.receipt_url or "",
        )

    def create_payment_order_paid_on_site(self) -> PaymentOrder:
        return PaymentOrder.objects.create(
            payment_type=PaymentType.ON_SITE,
            status=OrderStatus.PAID_MANUALLY,
            language=self.reservation.user.get_preferred_language(),
            price_net=self.reservation.total_price_net,
            price_vat=self.reservation.total_vat_amount,
            price_total=self.reservation.total_price,
            reservation=self.reservation,
        )

    def create_payment_order_pending_after_handling(
        self,
        payment_type: PaymentType,
        handled_payment_due_by: datetime.datetime,
    ) -> PaymentOrder:
        if payment_type not in PaymentType.types_that_can_be_pending:
            msg = f"Payment type {payment_type!r} cannot have a pending payment order"
            raise InvalidPaymentTypeError(msg)

        return PaymentOrder.objects.create(
            payment_type=payment_type,
            status=OrderStatus.PENDING,
            language=self.reservation.user.get_preferred_language(),
            price_net=self.reservation.total_price_net,
            price_vat=self.reservation.total_vat_amount,
            price_total=self.reservation.total_price,
            reservation=self.reservation,
            reservation_user_uuid=self.reservation.user.uuid,
            handled_payment_due_by=handled_payment_due_by,
        )

    def set_taxes_of_sale(self, *, on_date: datetime.date) -> None:
        """
        Set the tax percentages of the price lines from the rates on the date of sale,
        and the tax amounts of the payment order from them.

        :raises TaxLevelHasNoRateError: If a tax level of a price line has no rate on the date.
        """
        payment_order = self.reservation.payment_order

        with transaction.atomic():
            set_price_line_taxes(reservation=self.reservation, on_date=on_date)

            payment_order.price_net = self.reservation.total_price_net
            payment_order.price_vat = self.reservation.total_vat_amount
            payment_order.save(update_fields=["price_net", "price_vat"])

    def create_order_in_verkkokauppa(self) -> Order:
        """
        Create the webshop order with which the user pays this reservation.

        :raises ReservationOrderCreationError: If the webshop did not create the order.
        :raises TaxLevelHasNoRateError: If a tax level of a price line has no rate today.
        """
        # The tax of the sale is the rate on the order date.
        set_price_line_taxes(reservation=self.reservation, on_date=local_date())

        if settings.MOCK_VERKKOKAUPPA_API_ENABLED:
            return create_mock_verkkokauppa_order(self.reservation)

        self.set_price_line_payment_products()

        invoicing_date: datetime.date | None = None
        if self.should_offer_invoicing():
            invoicing_date = local_date_of(self.reservation.begins_at)

        order_params = get_verkkokauppa_order_params(self.reservation, invoicing_date=invoicing_date)

        try:
            return VerkkokauppaAPIClient.create_order(order_params=order_params)
        except CreateOrderError as error:
            sentry_msg = "Creating order in Verkkokauppa failed"
            SentryLogger.log_exception(error, details=sentry_msg, reservation_id=self.reservation.pk)
            msg = "Upstream service call failed. Unable to confirm the reservation."
            raise ReservationOrderCreationError(msg) from error

    def set_price_line_payment_products(self) -> None:
        """
        Give each price line with a positive final amount the verkkokauppa product
        of its reservation unit and sales item, for the current merchant.
        """
        reservation_unit: ReservationUnit = self.reservation.reservation_unit
        merchant = reservation_unit.actions.get_merchant()

        # A price line without a sales item finds no product.
        products_by_sales_item_pk: dict[int | None, PaymentProduct] = {}
        if merchant is not None:
            products = reservation_unit.payment_products.filter(merchant=merchant, sales_item__isnull=False)
            products_by_sales_item_pk = {product.sales_item_id: product for product in products}

        price_lines: list[ReservationPriceLine] = list(self.reservation.price_lines.all())
        paid_lines = [
            line for line in price_lines if (line.amount if line.override_amount is None else line.override_amount) > 0
        ]

        for line in paid_lines:
            product = products_by_sales_item_pk.get(line.sales_item_id)
            # Callers validate that the price lines have their payment products.
            if product is None:
                msg = "A paid price line of an order has a payment product."
                raise MissingValueError(msg)

            line.payment_product = product

        # Save each line, so that the audit log gets an entry. Bulk writes make none.
        with transaction.atomic():
            for line in paid_lines:
                line.save(update_fields=["payment_product"])

    def overlapping_reservations(self) -> ReservationQuerySet:
        """Find all reservations that overlap with this reservation."""
        reservation_unit = self.reservation.reservation_unit
        return (
            Reservation.objects
            .all()
            .overlapping_reservations(
                reservation_unit=reservation_unit,
                begin=Instant(self.reservation.begins_at),
                end=Instant(self.reservation.ends_at),
                buffer_time_before=self.reservation.buffer_time_before,
                buffer_time_after=self.reservation.buffer_time_after,
            )
            .exclude(id=self.reservation.id)
        )

    def should_offer_invoicing(self) -> bool:
        if self.reservation.reservee_type is None:
            return False

        reservee_type = ReserveeType(self.reservation.reservee_type)
        if reservee_type not in ReserveeType.organisation_types:
            return False

        if reservee_type == ReserveeType.NONPROFIT and not self.reservation.reservee_identifier:
            return False

        reservation_unit: ReservationUnit = self.reservation.reservation_unit
        if reservation_unit.payment_type != PaymentType.ONLINE_OR_INVOICE:
            return False

        accounting = reservation_unit.actions.get_accounting()
        if accounting is None:
            return False

        if not accounting.actions.supports_invoicing():
            return False

        # An invoice needs a material in the product accounting, and the material comes from the sales item.
        paid_lines = [
            line
            for line in self.reservation.price_lines.select_related("sales_item")
            if (line.amount if line.override_amount is None else line.override_amount) > 0
        ]
        return all(line.sales_item is not None and line.sales_item.material for line in paid_lines)

    def get_applying_reservation_unit_access_type(self) -> ReservationUnitAccessType | None:
        """Get the reservation unit access type that is currently being applied to the reservation."""
        return (
            self.reservation.reservation_unit.access_types
            .all()
            .filter(begin_date__lte=local_date_of(self.reservation.begins_at))
            .order_by("-begin_date")
            .first()
        )
