import dataclasses
from annotationlib import Format, get_annotations
from typing import TYPE_CHECKING, Any, ClassVar, Self, TypedDict

from django.utils.functional import classproperty
from django.utils.translation import pgettext_lazy

from tilavarauspalvelu.exceptions import EmailTypeNotFoundError
from utils.date_utils import DEFAULT_TIMEZONE, local_datetime

from .rendering import render_html, render_text
from .template_context import (
    get_context_for_reservation_access_code_changed,
    get_context_for_reservation_access_type_changed,
    get_context_for_reservation_cancelled,
    get_context_for_reservation_confirmed,
    get_context_for_reservation_created,
    get_context_for_reservation_created_staff_notification,
    get_context_for_reservation_denied,
    get_context_for_reservation_requires_handling,
    get_context_for_reservation_requires_handling_staff_notification,
    get_context_for_reservation_requires_payment,
    get_context_for_reservation_rescheduled,
    get_context_for_seasonal_booking_access_code_changed,
    get_context_for_seasonal_booking_access_type_changed,
    get_context_for_seasonal_booking_application_confirmed,
    get_context_for_seasonal_booking_application_not_confirmed,
    get_context_for_seasonal_booking_application_received,
    get_context_for_seasonal_booking_application_round_handled,
    get_context_for_seasonal_booking_application_round_handled_paid,
    get_context_for_seasonal_booking_application_round_in_allocation,
    get_context_for_seasonal_booking_cancelled_all,
    get_context_for_seasonal_booking_cancelled_all_staff_notification,
    get_context_for_seasonal_booking_cancelled_single,
    get_context_for_seasonal_booking_denied_series,
    get_context_for_seasonal_booking_denied_single,
    get_context_for_seasonal_booking_rescheduled_series,
    get_context_for_seasonal_booking_rescheduled_single,
    get_context_for_user_anonymization,
    get_context_for_user_permissions_deactivation,
)

if TYPE_CHECKING:
    import datetime
    from collections.abc import Callable, Iterable
    from decimal import Decimal

    from django.utils.functional import Promise

    from tilavarauspalvelu.enums import AccessType
    from tilavarauspalvelu.typing import EmailAttachment, EmailContext

__all__ = [
    "EmailData",
    "EmailTemplateType",
    "EmailType",
    "ReservationAccessCodeChangedContext",
    "ReservationAccessTypeChangedContext",
    "ReservationCancelledContext",
    "ReservationConfirmedContext",
    "ReservationCreatedContext",
    "ReservationCreatedStaffNotificationContext",
    "ReservationDeniedContext",
    "ReservationRequiresHandlingContext",
    "ReservationRequiresHandlingStaffNotificationContext",
    "ReservationRequiresPaymentContext",
    "ReservationRescheduledContext",
    "SeasonalBookingAccessCodeChangedContext",
    "SeasonalBookingAccessTypeChangedContext",
    "SeasonalBookingApplicationRoundHandledPaidContext",
    "SeasonalBookingCancelledAllContext",
    "SeasonalBookingCancelledAllStaffNotificationContext",
    "SeasonalBookingCancelledSingleContext",
    "SeasonalBookingDeniedSeriesContext",
    "SeasonalBookingDeniedSingleContext",
    "SeasonalBookingRescheduledSeriesContext",
    "SeasonalBookingRescheduledSingleContext",
]


@dataclasses.dataclass
class EmailData:
    recipients: Iterable[str]
    subject: str
    text_content: str
    html_content: str
    valid_until: datetime.datetime
    attachments: list[EmailAttachment] = dataclasses.field(default_factory=list)
    created_at: datetime.datetime = dataclasses.field(default_factory=local_datetime)

    @classmethod
    def build(
        cls,
        *,
        recipients: Iterable[str],
        context: EmailContext,
        email_type: EmailTemplateType,
        valid_until: datetime.datetime,
        attachment: EmailAttachment | None = None,
    ) -> Self:
        """Helper method to build an EmailData object with the given context and email type."""
        return cls(
            recipients=list(recipients),
            subject=str(context["title"]),
            text_content=render_text(email_type=email_type, context=context),
            html_content=render_html(email_type=email_type, context=context),
            valid_until=valid_until.astimezone(DEFAULT_TIMEZONE),
            attachments=[attachment] if attachment else [],
        )

    def __json__(self) -> dict[str, Any]:
        """Make the object JSON serializable to be used in Celery tasks."""
        return dataclasses.asdict(self)


# Contexts


class ReservationAccessTypeChangedContext(TypedDict, total=False):
    email_recipient_name: str
    reservation_unit_name: str
    unit_name: str
    unit_location: str
    begin_datetime: datetime.datetime
    end_datetime: datetime.datetime
    price: Decimal
    tax_percentage: Decimal
    reservation_id: int
    instructions_confirmed: str
    access_code_is_used: bool
    access_code: str
    access_code_validity_period: str
    access_type: AccessType
    change_date: datetime.date


class ReservationAccessCodeChangedContext(TypedDict, total=False):
    email_recipient_name: str
    reservation_unit_name: str
    unit_name: str
    unit_location: str
    begin_datetime: datetime.datetime
    end_datetime: datetime.datetime
    price: Decimal
    tax_percentage: Decimal
    reservation_id: int
    instructions_confirmed: str
    access_code_is_used: bool
    access_code: str
    access_code_validity_period: str


class ReservationCancelledContext(TypedDict, total=False):
    email_recipient_name: str
    cancel_reason: str
    reservation_unit_name: str
    unit_name: str
    unit_location: str
    begin_datetime: datetime.datetime
    end_datetime: datetime.datetime
    price: Decimal
    tax_percentage: Decimal
    reservation_id: int
    instructions_cancelled: str
    handled_payment_due_by: datetime.datetime | None


class ReservationConfirmedContext(TypedDict, total=False):
    email_recipient_name: str
    reservation_unit_name: str
    unit_name: str
    unit_location: str
    begin_datetime: datetime.datetime
    end_datetime: datetime.datetime
    price: Decimal
    non_subsidised_price: Decimal
    tax_percentage: Decimal
    reservation_id: int
    instructions_confirmed: str
    access_code_is_used: bool
    access_code: str
    access_code_validity_period: str


class ReservationCreatedContext(TypedDict, total=False):
    email_recipient_name: str
    reservation_unit_name: str
    unit_name: str
    unit_location: str
    begin_datetime: datetime.datetime
    end_datetime: datetime.datetime
    price: Decimal
    tax_percentage: Decimal
    reservation_id: int
    instructions_confirmed: str
    access_code_is_used: bool
    access_code: str
    access_code_validity_period: str


class ReservationCreatedStaffNotificationContext(TypedDict, total=False):
    reservee_name: str
    reservation_name: str
    reservation_unit_name: str
    unit_name: str
    unit_location: str
    begin_datetime: datetime.datetime
    end_datetime: datetime.datetime
    reservation_id: int


class ReservationDeniedContext(TypedDict, total=False):
    email_recipient_name: str
    reservation_unit_name: str
    unit_name: str
    unit_location: str
    begin_datetime: datetime.datetime
    end_datetime: datetime.datetime
    rejection_reason: str
    reservation_id: int
    instructions_cancelled: str


class ReservationRequiresHandlingContext(TypedDict, total=False):
    email_recipient_name: str
    reservation_unit_name: str
    unit_name: str
    unit_location: str
    begin_datetime: datetime.datetime
    end_datetime: datetime.datetime
    price: Decimal
    subsidised_price: Decimal
    applying_for_free_of_charge: bool
    tax_percentage: Decimal
    reservation_id: int
    instructions_pending: str


class ReservationRequiresHandlingStaffNotificationContext(TypedDict, total=False):
    reservee_name: str
    reservation_name: str
    reservation_unit_name: str
    unit_name: str
    unit_location: str
    begin_datetime: datetime.datetime
    end_datetime: datetime.datetime
    reservation_id: int


class ReservationRequiresPaymentContext(TypedDict, total=False):
    email_recipient_name: str
    reservation_unit_name: str
    unit_name: str
    unit_location: str
    begin_datetime: datetime.datetime
    end_datetime: datetime.datetime
    price: Decimal
    tax_percentage: Decimal
    handled_payment_due_by: datetime.datetime
    reservation_id: int
    instructions_confirmed: str


class ReservationRescheduledContext(TypedDict, total=False):
    email_recipient_name: str
    reservation_unit_name: str
    unit_name: str
    unit_location: str
    begin_datetime: datetime.datetime
    end_datetime: datetime.datetime
    price: Decimal
    tax_percentage: Decimal
    reservation_id: int
    instructions_confirmed: str
    access_code_is_used: bool
    access_code: str
    access_code_validity_period: str


class SeasonalBookingAccessTypeChangedContext(TypedDict, total=False):
    email_recipient_name: str
    application_section_name: str
    application_round_name: str
    application_id: int | None
    application_section_id: int | None
    access_code_is_used: bool
    access_code: str
    reservation_units: list[dict[str, Any]]


class SeasonalBookingAccessCodeChangedContext(TypedDict, total=False):
    email_recipient_name: str
    application_section_name: str
    application_round_name: str
    application_id: int | None
    application_section_id: int | None
    access_code_is_used: bool
    access_code: str
    allocations: list[dict[str, Any]]


class SeasonalBookingApplicationRoundHandledPaidContext(TypedDict, total=False):
    application_id: int
    confirmation_deadline: datetime.datetime


class SeasonalBookingCancelledAllContext(TypedDict, total=False):
    cancel_reason: str
    email_recipient_name: str
    application_section_name: str
    application_round_name: str
    application_id: int | None
    application_section_id: int | None


class SeasonalBookingCancelledAllStaffNotificationContext(TypedDict, total=False):
    cancel_reason: str
    application_section_name: str
    application_round_name: str
    allocations: list[dict[str, Any]]


class SeasonalBookingCancelledSingleContext(TypedDict, total=False):
    email_recipient_name: str
    cancel_reason: str
    reservation_unit_name: str
    unit_name: str
    unit_location: str
    begin_datetime: datetime.datetime
    end_datetime: datetime.datetime
    application_id: int | None
    application_section_id: int | None


class SeasonalBookingDeniedSeriesContext(TypedDict, total=False):
    rejection_reason: str
    email_recipient_name: str
    application_section_name: str
    application_round_name: str
    application_id: int | None
    application_section_id: int | None
    reservation_unit_name: str
    unit_name: str
    unit_location: str
    weekday_value: str
    time_value: str


class SeasonalBookingDeniedSingleContext(TypedDict, total=False):
    email_recipient_name: str
    reservation_unit_name: str
    unit_name: str
    unit_location: str
    begin_datetime: datetime.datetime
    end_datetime: datetime.datetime
    rejection_reason: str
    application_id: int | None
    application_section_id: int | None


class SeasonalBookingRescheduledSeriesContext(TypedDict, total=False):
    email_recipient_name: str
    application_section_name: str
    application_round_name: str
    application_id: int | None
    application_section_id: int | None
    access_code_is_used: bool
    access_code: str
    access_code_validity_period: str
    reservation_unit_name: str
    unit_name: str
    unit_location: str
    weekday_value: str
    time_value: str


class SeasonalBookingRescheduledSingleContext(TypedDict, total=False):
    email_recipient_name: str
    reservation_unit_name: str
    unit_name: str
    unit_location: str
    begin_datetime: datetime.datetime
    end_datetime: datetime.datetime
    application_id: int | None
    application_section_id: int | None


# Shared context parameters


class BaseInfoParams(TypedDict):
    reservation_unit_name: str
    unit_name: str
    unit_location: str
    begin_datetime: datetime.datetime
    end_datetime: datetime.datetime


class PriceInfoParams(TypedDict):
    price: Decimal
    tax_percentage: Decimal
    reservation_id: int


class PriceRangeInfoParams(TypedDict):
    price: Decimal
    subsidised_price: Decimal
    applying_for_free_of_charge: bool
    tax_percentage: Decimal
    reservation_id: int


class AccessCodeParams(TypedDict):
    access_code: str
    access_code_is_used: bool
    access_code_validity_period: str


class AccessCodeSectionParams(TypedDict):
    access_code: str
    access_code_is_used: bool
    allocations: list[dict[str, Any]]


class AccessCodeSectionPlainParams(TypedDict):
    access_code: str
    access_code_is_used: bool


class AccessTypeChangeSectionParams(TypedDict):
    reservation_units: list[dict[str, Any]]


# Email template types


@dataclasses.dataclass
class EmailTemplateType:
    label: str | Promise
    value: str = dataclasses.field(init=False)
    get_email_context: Callable
    context_variables: list[str]

    def __set_name__(self, owner: Any, name: str) -> None:
        self.value = name.lower()

    @property
    def html_path(self) -> str:
        return f"email/html/{self.value}.jinja"

    @property
    def text_path(self) -> str:
        return f"email/text/{self.value}.jinja"


class _EmailTypeOptions:
    options: ClassVar[list[EmailTemplateType]]

    def __init_subclass__(cls, **kwargs: Any) -> None:
        """Collect all defined EmailTemplateType attributes in the subclass to options."""
        cls.options = [option for option in cls.__dict__.values() if isinstance(option, EmailTemplateType)]


class EmailType(_EmailTypeOptions):
    """Defines all possible email types that can be sent from the system."""

    @classmethod
    def get(cls, value: str, /) -> EmailTemplateType:
        email_type_value = value.lower()
        for option in cls.options:
            if option.value == email_type_value:
                return option

        msg = f"Email type '{value}' does not exist."
        raise EmailTypeNotFoundError(msg)

    @classmethod
    def choices(cls) -> list:
        return [(option.value, option.label) for option in cls.options]

    # Context annotation names are used at runtime, but their values must stay unevaluated.
    # Reservation

    RESERVATION_ACCESS_CODE_CHANGED = EmailTemplateType(
        label=pgettext_lazy("EmailType", "Reservation door code changed"),
        get_email_context=get_context_for_reservation_access_code_changed,
        context_variables=list(get_annotations(ReservationAccessCodeChangedContext, format=Format.STRING)),
    )
    RESERVATION_ACCESS_TYPE_CHANGED = EmailTemplateType(
        label=pgettext_lazy("EmailType", "Reservation access type changed"),
        get_email_context=get_context_for_reservation_access_type_changed,
        context_variables=list(get_annotations(ReservationAccessTypeChangedContext, format=Format.STRING)),
    )
    RESERVATION_CANCELLED = EmailTemplateType(
        label=pgettext_lazy("EmailType", "Reservation cancelled"),
        get_email_context=get_context_for_reservation_cancelled,
        context_variables=list(get_annotations(ReservationCancelledContext, format=Format.STRING)),
    )
    RESERVATION_CONFIRMED = EmailTemplateType(
        label=pgettext_lazy("EmailType", "Reservation confirmed"),
        get_email_context=get_context_for_reservation_confirmed,
        context_variables=list(get_annotations(ReservationConfirmedContext, format=Format.STRING)),
    )
    RESERVATION_CREATED = EmailTemplateType(
        label=pgettext_lazy("EmailType", "Reservation created"),
        get_email_context=get_context_for_reservation_created,
        context_variables=list(get_annotations(ReservationCreatedContext, format=Format.STRING)),
    )
    RESERVATION_CREATED_STAFF_NOTIFICATION = EmailTemplateType(
        label=pgettext_lazy("EmailType", "Reservation created staff notification"),
        get_email_context=get_context_for_reservation_created_staff_notification,
        context_variables=list(get_annotations(ReservationCreatedStaffNotificationContext, format=Format.STRING)),
    )
    RESERVATION_DENIED = EmailTemplateType(
        label=pgettext_lazy("EmailType", "Reservation denied"),
        get_email_context=get_context_for_reservation_denied,
        context_variables=list(get_annotations(ReservationDeniedContext, format=Format.STRING)),
    )
    RESERVATION_REQUIRES_HANDLING = EmailTemplateType(
        label=pgettext_lazy("EmailType", "Reservation requires handling"),
        get_email_context=get_context_for_reservation_requires_handling,
        context_variables=list(get_annotations(ReservationRequiresHandlingContext, format=Format.STRING)),
    )
    RESERVATION_REQUIRES_HANDLING_STAFF_NOTIFICATION = EmailTemplateType(
        label=pgettext_lazy("EmailType", "Reservation requires handling staff notification"),
        get_email_context=get_context_for_reservation_requires_handling_staff_notification,
        context_variables=list(
            get_annotations(ReservationRequiresHandlingStaffNotificationContext, format=Format.STRING)
        ),
    )
    RESERVATION_REQUIRES_PAYMENT = EmailTemplateType(
        label=pgettext_lazy("EmailType", "Reservation requires payment"),
        get_email_context=get_context_for_reservation_requires_payment,
        context_variables=list(get_annotations(ReservationRequiresPaymentContext, format=Format.STRING)),
    )
    RESERVATION_RESCHEDULED = EmailTemplateType(
        label=pgettext_lazy("EmailType", "Reservation rescheduled"),
        get_email_context=get_context_for_reservation_rescheduled,
        context_variables=list(get_annotations(ReservationRescheduledContext, format=Format.STRING)),
    )

    # Seasonal booking

    SEASONAL_BOOKING_ACCESS_CODE_CHANGED = EmailTemplateType(
        label=pgettext_lazy("EmailType", "Seasonal Reservation door code changed"),
        get_email_context=get_context_for_seasonal_booking_access_code_changed,
        context_variables=list(get_annotations(SeasonalBookingAccessCodeChangedContext, format=Format.STRING)),
    )
    SEASONAL_BOOKING_ACCESS_TYPE_CHANGED = EmailTemplateType(
        label=pgettext_lazy("EmailType", "Seasonal reservation access type is changing"),
        get_email_context=get_context_for_seasonal_booking_access_type_changed,
        context_variables=list(get_annotations(SeasonalBookingAccessTypeChangedContext, format=Format.STRING)),
    )
    SEASONAL_BOOKING_APPLICATION_CONFIRMED = EmailTemplateType(
        label=pgettext_lazy("EmailType", "Seasonal booking application confirmed"),
        get_email_context=get_context_for_seasonal_booking_application_confirmed,
        context_variables=[],
    )
    SEASONAL_BOOKING_APPLICATION_NOT_CONFIRMED = EmailTemplateType(
        label=pgettext_lazy("EmailType", "Seasonal booking application not confirmed"),
        get_email_context=get_context_for_seasonal_booking_application_not_confirmed,
        context_variables=[],
    )
    SEASONAL_BOOKING_APPLICATION_RECEIVED = EmailTemplateType(
        label=pgettext_lazy("EmailType", "Seasonal booking application received"),
        get_email_context=get_context_for_seasonal_booking_application_received,
        context_variables=[],
    )
    SEASONAL_BOOKING_APPLICATION_ROUND_HANDLED = EmailTemplateType(
        label=pgettext_lazy("EmailType", "Seasonal booking application round handled"),
        get_email_context=get_context_for_seasonal_booking_application_round_handled,
        context_variables=[],
    )
    SEASONAL_BOOKING_APPLICATION_ROUND_HANDLED_PAID = EmailTemplateType(
        label=pgettext_lazy("EmailType", "Seasonal booking application round handled for a paid application"),
        get_email_context=get_context_for_seasonal_booking_application_round_handled_paid,
        context_variables=list(
            get_annotations(SeasonalBookingApplicationRoundHandledPaidContext, format=Format.STRING)
        ),
    )
    SEASONAL_BOOKING_APPLICATION_ROUND_IN_ALLOCATION = EmailTemplateType(
        label=pgettext_lazy("EmailType", "Seasonal booking application round in allocation"),
        get_email_context=get_context_for_seasonal_booking_application_round_in_allocation,
        context_variables=[],
    )
    SEASONAL_BOOKING_CANCELLED_ALL = EmailTemplateType(
        label=pgettext_lazy("EmailType", "Seasonal booking cancelled all"),
        get_email_context=get_context_for_seasonal_booking_cancelled_all,
        context_variables=list(get_annotations(SeasonalBookingCancelledAllContext, format=Format.STRING)),
    )
    SEASONAL_BOOKING_CANCELLED_ALL_STAFF_NOTIFICATION = EmailTemplateType(
        label=pgettext_lazy("EmailType", "Seasonal booking cancelled all staff notification"),
        get_email_context=get_context_for_seasonal_booking_cancelled_all_staff_notification,
        context_variables=list(
            get_annotations(SeasonalBookingCancelledAllStaffNotificationContext, format=Format.STRING)
        ),
    )
    SEASONAL_BOOKING_CANCELLED_SINGLE = EmailTemplateType(
        label=pgettext_lazy("EmailType", "Seasonal booking cancelled single"),
        get_email_context=get_context_for_seasonal_booking_cancelled_single,
        context_variables=list(get_annotations(SeasonalBookingCancelledSingleContext, format=Format.STRING)),
    )
    SEASONAL_BOOKING_DENIED_SERIES = EmailTemplateType(
        label=pgettext_lazy("EmailType", "Seasonal booking denied series"),
        get_email_context=get_context_for_seasonal_booking_denied_series,
        context_variables=list(get_annotations(SeasonalBookingDeniedSeriesContext, format=Format.STRING)),
    )
    SEASONAL_BOOKING_DENIED_SINGLE = EmailTemplateType(
        label=pgettext_lazy("EmailType", "Seasonal booking denied single"),
        get_email_context=get_context_for_seasonal_booking_denied_single,
        context_variables=list(get_annotations(SeasonalBookingDeniedSingleContext, format=Format.STRING)),
    )
    SEASONAL_BOOKING_RESCHEDULED_SERIES = EmailTemplateType(
        label=pgettext_lazy("EmailType", "Seasonal booking rescheduled series"),
        get_email_context=get_context_for_seasonal_booking_rescheduled_series,
        context_variables=list(get_annotations(SeasonalBookingRescheduledSeriesContext, format=Format.STRING)),
    )
    SEASONAL_BOOKING_RESCHEDULED_SINGLE = EmailTemplateType(
        label=pgettext_lazy("EmailType", "Seasonal booking rescheduled single"),
        get_email_context=get_context_for_seasonal_booking_rescheduled_single,
        context_variables=list(get_annotations(SeasonalBookingRescheduledSingleContext, format=Format.STRING)),
    )

    # User

    USER_PERMISSIONS_DEACTIVATION = EmailTemplateType(
        label=pgettext_lazy("EmailType", "User permissions deactivation"),
        get_email_context=get_context_for_user_permissions_deactivation,
        context_variables=[],
    )
    USER_ANONYMIZATION = EmailTemplateType(
        label=pgettext_lazy("EmailType", "User anonymization"),
        get_email_context=get_context_for_user_anonymization,
        context_variables=[],
    )

    @classproperty
    def access_code_always_used(cls) -> list[EmailTemplateType]:
        return [
            cls.RESERVATION_ACCESS_TYPE_CHANGED,
            cls.RESERVATION_ACCESS_CODE_CHANGED,
            cls.SEASONAL_BOOKING_ACCESS_CODE_CHANGED,
        ]
