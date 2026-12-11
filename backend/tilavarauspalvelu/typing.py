from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum, auto
from typing import TYPE_CHECKING, Any, Literal, NamedTuple, NotRequired, Protocol, TypedDict, overload

from django.db import models
from rest_framework.exceptions import ValidationError

if TYPE_CHECKING:
    import datetime

    from django.contrib.auth.models import AnonymousUser as DjangoAnonymousUser
    from django.contrib.sessions.backends.cache import SessionStore
    from query_optimizer.typing import GQLInfo as OptimizerGQLInfo  # noqa: TID251
    from query_optimizer.typing import UserHintedWSGIRequest

    from tilavarauspalvelu.enums import (
        AccessType,
        PaymentType,
        ReservationCancelReasonChoice,
        ReservationStateChoice,
        ReservationTypeChoice,
        ReservationTypeStaffChoice,
        ReserveeType,
        Weekday,
    )
    from tilavarauspalvelu.models import (
        AgeGroup,
        PriceOption,
        ReservationDenyReason,
        ReservationPurpose,
        ReservationUnit,
        User,
    )
    from tilavarauspalvelu.services.permission_resolver import PermissionResolver

    class AnonymousUser(DjangoAnonymousUser):
        # The user model module sets this attribute on the Django class at import time.
        permissions: PermissionResolver


__all__ = [
    "AffectedTimeSpan",
    "Allocation",
    "AnyUser",
    "EmailContext",
    "ErrorList",
    "HTTPMethod",
    "Lang",
    "M2MAction",
    "QueryInfo",
    "SessionMapping",
    "TimeSlot",
    "TimeSlotDB",
    "TimeSpan",
    "UserAnonymizationInfo",
    "error_codes",
    "permission",
]


if TYPE_CHECKING:
    # The type checker treats only 'classmethod' itself as a class method decorator, not its subclasses.
    permission = classmethod
else:

    class permission(classmethod): ...  # noqa: N801


type AnyUser = User | AnonymousUser
type Lang = Literal["fi", "sv", "en"]
type TextSearchLang = Literal["finnish", "english", "swedish"]
type HTTPMethod = Literal["GET", "POST", "PUT", "PATCH", "DELETE"]
type M2MAction = Literal["pre_add", "post_add", "pre_remove", "post_remove", "pre_clear", "post_clear"]
type EmailContext = dict[str, str | int | Decimal | EmailContext | list[EmailContext] | None]
type Action = Literal["pre_add", "post_add", "pre_remove", "post_remove", "pre_clear", "post_clear"]
type ErrorList = list[ValidationError]


class AffectedTimeSpan(TypedDict):
    start_datetime: str
    end_datetime: str
    buffer_time_before: str
    buffer_time_after: str
    is_blocking: bool


class TimeSpan(TypedDict):
    start_datetime: datetime.datetime
    end_datetime: datetime.datetime


class TimeSlot(TypedDict):
    begin: datetime.time
    end: datetime.time


class Allocation(TypedDict):
    reservation_unit: ReservationUnit
    day_of_the_week: Weekday
    begin_time: datetime.time
    end_time: datetime.time


class CeleryAutoCreateTaskSchedule(TypedDict):
    hour: str
    minute: str


class TimeSlotDB(TypedDict):
    """
    Timeslots must be stored as string in HSField,
    but we want to use `datetime.time` in the code.
    """

    begin: str  # datetime.time
    end: str  # datetime.time


if TYPE_CHECKING:
    # Importing the query optimizer at runtime needs configured Django settings.

    class WSGIRequest(UserHintedWSGIRequest[AnyUser]):
        session: SessionStore

    type GQLInfo = OptimizerGQLInfo[AnyUser]


class QueryInfo(TypedDict):
    sql: str
    duration_ns: int
    succeeded: bool
    stack_info: str


class SessionMapping(Protocol):
    def __setitem__(self, key: str, value: Any) -> None: ...

    # Overloads, so that both the Django session and a dict match this protocol.
    @overload
    def get(self, key: str) -> Any: ...

    @overload
    def get(self, key: str, default: Any) -> Any: ...


class EmailAttachment(TypedDict):
    filename: str
    content: str
    mimetype: str


@dataclass
class UserAnonymizationInfo:
    has_open_reservations: bool
    has_open_applications: bool
    has_open_payments: bool

    def __bool__(self) -> bool:
        return not (self.has_open_reservations or self.has_open_applications or self.has_open_payments)


class ExtraData(TypedDict):
    id: str
    """User's uuid: uuid"""
    id_token: str
    """IDToken as a JWT: str"""
    auth_time: int
    """When the user authenticated: unix epoch timestamp"""
    token_type: str
    """Token type: bearer"""
    access_token: str
    """Access token: str"""
    refresh_token: str
    """Refresh token: str"""


class ReservationCreateData(TypedDict):
    reservation_unit: NotRequired[ReservationUnit]  # Required but removed before mutation

    begins_at: datetime.datetime
    ends_at: datetime.datetime

    # Added automatically
    buffer_time_before: NotRequired[datetime.timedelta]
    buffer_time_after: NotRequired[datetime.timedelta]
    user: NotRequired[User]
    reservee_used_ad_login: NotRequired[bool]
    access_type: NotRequired[AccessType]

    # From prefill
    reservee_first_name: NotRequired[str | None]
    reservee_last_name: NotRequired[str | None]
    reservee_email: NotRequired[str | None]
    reservee_phone: NotRequired[str | None]
    reservee_address_zip: NotRequired[str | None]
    municipality: NotRequired[str | None]


class ReservationUpdateData(TypedDict):
    pk: int

    name: NotRequired[str]
    num_persons: NotRequired[int]
    description: NotRequired[str]
    municipality: NotRequired[str | None]

    applying_for_free_of_charge: NotRequired[bool]
    free_of_charge_reason: NotRequired[str | None]

    reservee_id: NotRequired[str]
    reservee_first_name: NotRequired[str]
    reservee_last_name: NotRequired[str]
    reservee_email: NotRequired[str | None]
    reservee_phone: NotRequired[str]
    reservee_organisation_name: NotRequired[str]
    reservee_address_zip: NotRequired[str]
    reservee_type: NotRequired[ReserveeType]

    purpose: NotRequired[ReservationPurpose | None]
    age_group: NotRequired[AgeGroup | None]

    state: NotRequired[ReservationStateChoice]


class ReservationConfirmData(TypedDict):
    pk: int

    confirmed_at: NotRequired[datetime.datetime]
    payment_type: NotRequired[PaymentType | None]
    state: NotRequired[ReservationStateChoice]


class ReservationAdjustTimeData(TypedDict):
    pk: NotRequired[int]
    begins_at: datetime.datetime
    ends_at: datetime.datetime

    state: NotRequired[ReservationStateChoice]
    buffer_time_before: NotRequired[datetime.timedelta]
    buffer_time_after: NotRequired[datetime.timedelta]
    access_type: NotRequired[AccessType]


class ReservationApproveData(TypedDict):
    pk: int
    price_lines: NotRequired[list[ReservationPriceLineOverrideData]]  # Required but removed in validation
    handling_details: str

    state: NotRequired[ReservationStateChoice]
    handled_at: NotRequired[datetime.datetime]
    access_code_generated_at: NotRequired[datetime.datetime | None]
    access_code_is_active: NotRequired[bool]
    payment_type: NotRequired[PaymentType]
    handled_payment_due_by: NotRequired[datetime.datetime]
    should_delete_previous_payment_order: NotRequired[bool]
    price_line_overrides: NotRequired[dict[int, Decimal | None]]
    new_total_price: NotRequired[Decimal]


class ReservationPriceLineOverrideData(TypedDict):
    pk: int
    override_amount: Decimal | None


class ReservationCancellationData(TypedDict):
    pk: int

    cancel_details: str
    cancel_reason: ReservationCancelReasonChoice

    state: NotRequired[ReservationStateChoice]
    access_code_generated_at: NotRequired[datetime.datetime | None]
    access_code_is_active: NotRequired[bool]


class ReservationDenyData(TypedDict):
    pk: int

    deny_reason: ReservationDenyReason
    handling_details: str

    state: NotRequired[ReservationStateChoice]
    handled_at: NotRequired[datetime.datetime]
    access_code_generated_at: NotRequired[datetime.datetime | None]
    access_code_is_active: NotRequired[bool]


class StaffCreateReservationData(TypedDict):
    reservation_unit: NotRequired[ReservationUnit]  # Required but removed before mutation

    name: NotRequired[str]
    description: NotRequired[str]
    num_persons: NotRequired[int]
    working_memo: NotRequired[str]
    type: NotRequired[ReservationTypeChoice]
    municipality: NotRequired[str | None]

    begins_at: NotRequired[datetime.datetime]
    ends_at: NotRequired[datetime.datetime]
    buffer_time_before: NotRequired[datetime.timedelta]
    buffer_time_after: NotRequired[datetime.timedelta]

    applying_for_free_of_charge: NotRequired[bool]
    free_of_charge_reason: NotRequired[str | None]

    reservee_id: NotRequired[str]
    reservee_first_name: NotRequired[str]
    reservee_last_name: NotRequired[str]
    reservee_email: NotRequired[str | None]
    reservee_phone: NotRequired[str]
    reservee_organisation_name: NotRequired[str]
    reservee_address_zip: NotRequired[str]
    reservee_type: NotRequired[ReserveeType]

    age_group: NotRequired[AgeGroup | None]
    purpose: NotRequired[ReservationPurpose | None]

    state: NotRequired[ReservationStateChoice]
    confirmed_at: NotRequired[datetime.datetime]
    handled_at: NotRequired[datetime.datetime]
    user: User
    reservee_used_ad_login: bool
    access_type: NotRequired[AccessType]
    access_code_is_active: NotRequired[bool]


class StaffReservationData(StaffCreateReservationData):
    pk: int


class StaffReservationAdjustTimeData(TypedDict):
    pk: NotRequired[int]
    begins_at: datetime.datetime
    ends_at: datetime.datetime

    buffer_time_before: NotRequired[datetime.timedelta]
    buffer_time_after: NotRequired[datetime.timedelta]
    access_type: NotRequired[AccessType]


class ReservationSeriesCreateData(TypedDict):
    pk: int
    user: User
    name: str
    description: str
    reservation_unit: int
    age_group: int
    recurrence_in_days: int
    weekdays: list[int]
    begin_time: datetime.time
    end_time: datetime.time
    begin_date: datetime.date
    end_date: datetime.date


class ReservationSeriesAddData(TypedDict):
    pk: int
    begins_at: datetime.datetime
    ends_at: datetime.datetime
    buffer_time_before: datetime.timedelta
    buffer_time_after: datetime.timedelta
    access_type: AccessType


class ReservationSeriesRescheduleData(TypedDict):
    pk: int
    begin_date: datetime.date
    begin_time: datetime.time
    end_date: datetime.date
    end_time: datetime.time
    weekdays: list[int]
    buffer_time_before: datetime.timedelta
    buffer_time_after: datetime.timedelta
    skip_dates: list[datetime.date]
    access_type: AccessType


class PindoraReservationInfoData(NamedTuple):
    access_code: str
    access_code_generated_at: datetime.datetime
    access_code_is_active: bool

    access_code_keypad_url: str
    access_code_phone_number: str
    access_code_sms_number: str
    access_code_sms_message: str

    access_code_begins_at: datetime.datetime
    access_code_ends_at: datetime.datetime


class PindoraValidityInfoData(NamedTuple):
    reservation_id: int
    reservation_series_id: int
    access_code_begins_at: datetime.datetime
    access_code_ends_at: datetime.datetime


class PindoraSeriesInfoData(NamedTuple):
    access_code: str
    access_code_generated_at: datetime.datetime
    access_code_is_active: bool

    access_code_keypad_url: str
    access_code_phone_number: str
    access_code_sms_number: str
    access_code_sms_message: str

    access_code_validity: list[PindoraValidityInfoData]


class PindoraSectionInfoData(NamedTuple):
    access_code: str
    access_code_generated_at: datetime.datetime
    access_code_is_active: bool

    access_code_keypad_url: str
    access_code_phone_number: str
    access_code_sms_number: str
    access_code_sms_message: str

    access_code_validity: list[PindoraValidityInfoData]


class ReservationPeriod(TypedDict):
    begin: datetime.datetime
    end: datetime.datetime


class ReservationDetails(TypedDict, total=False):
    name: str
    description: str
    num_persons: int | None
    state: ReservationStateChoice
    type: ReservationTypeChoice | ReservationTypeStaffChoice | None
    municipality: str | None  # MunicipalityChoice
    working_memo: str

    buffer_time_before: datetime.timedelta
    buffer_time_after: datetime.timedelta
    handled_at: datetime.datetime
    confirmed_at: datetime.datetime

    applying_for_free_of_charge: bool
    free_of_charge_reason: str | None

    reservee_identifier: str
    reservee_first_name: str
    reservee_last_name: str
    reservee_email: str | None
    reservee_phone: str
    reservee_organisation_name: str
    reservee_address_zip: str
    reservee_type: ReserveeType | None

    user: int | User | None
    purpose: int | ReservationPurpose | None
    age_group: int | AgeGroup | None
    price_option: int | PriceOption | None


class PreSaveKwargs[TModel: models.Model](TypedDict):
    instance: TModel
    raw: bool
    using: str | None
    update_fields: list[str] | None


class PostSaveKwargs[TModel: models.Model](TypedDict):
    instance: TModel
    created: bool
    raw: bool
    using: str | None
    update_fields: list[str] | None


class PostDeleteKwargs[TModel: models.Model](TypedDict):
    instance: TModel
    using: str | None
    origin: TModel | models.QuerySet[TModel] | None


class M2MChangedKwargs[TModel: models.Model](TypedDict):
    action: M2MAction
    instance: TModel
    reverse: bool
    model: type[TModel]
    pk_set: set[int] | None
    using: str | None


class error_codes(StrEnum):  # noqa: N801
    """Error codes raised in the API."""

    @staticmethod
    def _generate_next_value_(name: str, start: Any, count: int, last_values: list[Any]) -> Any:  # noqa: ARG004
        # Enum values are the same as names, not lowercased like default.
        return name

    ACCESS_TYPE_ACCESS_CODE_ON_CREATE = auto()
    ACCESS_TYPE_BEGIN_DATE_IN_PAST = auto()
    ACCESS_TYPE_CANNOT_BE_MOVED = auto()
    ACCESS_TYPE_CANNOT_DELETE_PAST_OR_ACTIVE = auto()
    ALLOCATION_APPLICATION_STATUS_NOT_ALLOWED = auto()
    ALLOCATION_BEGIN_TIME_AFTER_END_TIME = auto()
    ALLOCATION_APPLIED_RESERVATIONS_PER_WEEK_EXCEEDED = auto()
    ALLOCATION_DAY_OF_THE_WEEK_NOT_SUITABLE = auto()
    ALLOCATION_DURATION_TOO_LONG = auto()
    ALLOCATION_DURATION_TOO_SHORT = auto()
    ALLOCATION_NOT_IN_SUITABLE_TIME_RANGES = auto()
    ALLOCATION_OPTION_LOCKED = auto()
    ALLOCATION_OPTION_REJECTED = auto()
    ALLOCATION_OVERLAPPING_ALLOCATIONS = auto()
    ALLOCATION_SECTION_STATUS_NOT_ALLOWED = auto()
    ALLOCATION_TIME_DOES_NOT_MATCH_ALLOWED_INTERVAL = auto()
    ALLOCATION_TIME_NOT_A_MULTIPLE_OF_15_MINUTES = auto()
    APPLICATION_ADULT_RESERVEE_REQUIRED = auto()
    APPLICATION_ALREADY_CONFIRMED = auto()
    APPLICATION_APPLICANT_TYPE_MISSING = auto()
    APPLICATION_BILLING_ADDRESS_CITY_MISSING = auto()
    APPLICATION_BILLING_ADDRESS_POST_CODE_MISSING = auto()
    APPLICATION_BILLING_ADDRESS_STREET_ADDRESS_MISSING = auto()
    APPLICATION_CONFIRMATION_DEADLINE_PASSED = auto()
    APPLICATION_CONTACT_PERSON_EMAIL_MISSING = auto()
    APPLICATION_CONTACT_PERSON_FIRST_NAME_MISSING = auto()
    APPLICATION_CONTACT_PERSON_LAST_NAME_MISSING = auto()
    APPLICATION_CONTACT_PERSON_PHONE_NUMBER_MISSING = auto()
    APPLICATION_DOES_NOT_REQUIRE_CONFIRMATION = auto()
    APPLICATION_ORGANISATION_ADDRESS_CITY_MISSING = auto()
    APPLICATION_ORGANISATION_ADDRESS_POST_CODE_MISSING = auto()
    APPLICATION_ORGANISATION_ADDRESS_STREET_ADDRESS_MISSING = auto()
    APPLICATION_ORGANISATION_ACTIVE_MEMBERS_NOT_ALLOWED = auto()
    APPLICATION_ORGANISATION_CORE_BUSINESS_MISSING = auto()
    APPLICATION_ORGANISATION_IDENTIFIER_MISSING = auto()
    APPLICATION_ORGANISATION_MUNICIPALITY_MISSING = auto()
    APPLICATION_ORGANISATION_NAME_MISSING = auto()
    APPLICATION_RESULTS_NOT_SENT = auto()
    APPLICATION_ROUND_CONFIRMATION_DEADLINE_MISSING = auto()
    APPLICATION_ROUND_CONFIRMATION_DEADLINE_PASSED = auto()
    APPLICATION_ROUND_HAS_UNHANDLED_APPLICATIONS = auto()
    APPLICATION_ROUND_NO_CONFIRMATION_DEADLINE = auto()
    APPLICATION_ROUND_NOT_HANDLED = auto()
    APPLICATION_ROUND_NOT_IN_ALLOCATION = auto()
    APPLICATION_ROUND_NOT_IN_RESULTS_SENT_STATE = auto()
    APPLICATION_ROUND_PRICE_MISSING = auto()
    APPLICATION_ROUND_PRICE_OPTIONS_INCONSISTENT = auto()
    APPLICATION_ROUND_PRICE_OPTIONS_REMOVED = auto()
    APPLICATION_ROUND_PRICING_GROUPS_MIXED = auto()
    APPLICATION_SECTIONS_MAXIMUM_EXCEEDED = auto()
    APPLICATION_SECTIONS_MISSING = auto()
    APPLICATION_SECTION_AGE_GROUP_MISSING = auto()
    APPLICATION_SECTION_EMPTY_NAME = auto()
    APPLICATION_SECTION_NUM_PERSONS_ZERO = auto()
    APPLICATION_SECTION_PRICE_OPTION_MISSING = auto()
    APPLICATION_SECTION_PRICE_OPTION_NOT_OFFERED = auto()
    APPLICATION_SECTION_PURPOSE_MISSING = auto()
    APPLICATION_SECTION_RESERVATION_UNIT_NOT_IN_APPLICATION_ROUND = auto()
    APPLICATION_SECTION_SPORT_AND_SPORT_OTHER_BOTH_SET = auto()
    APPLICATION_SECTION_SPORT_MISSING = auto()
    APPLICATION_SECTION_SPORTS_DATA_NOT_ALLOWED = auto()
    APPLICATION_SECTION_RESERVATION_UNIT_OPTIONS_MISSING = auto()
    APPLICATION_SECTION_RESERVATIONS_BEGIN_DATE_BEFORE_ROUND = auto()
    APPLICATION_SECTION_RESERVATIONS_END_DATE_AFTER_ROUND = auto()
    APPLICATION_SECTION_SUITABLE_TIME_RANGES_MISSING = auto()
    APPLICATION_SECTION_SUITABLE_TIME_RANGES_OUTSIDE_OPENING_HOURS = auto()
    APPLICATION_SECTION_SUITABLE_TIME_RANGES_TOO_SHORT = auto()
    APPLICATION_SECTION_SUITABLE_TIME_RANGE_BEGIN_TIME_AFTER_END_TIME = auto()
    APPLICATION_SUBSCRIPTION_CANCELLED = auto()
    APPLICATION_STATUS_CANNOT_CANCEL = auto()
    APPLICATION_STATUS_CANNOT_SEND = auto()
    CANCELLATION_NOT_ALLOWED = auto()
    CANCELLATION_TIME_PAST = auto()
    CANNOT_REJECT_APPLICATION_OPTIONS = auto()
    CANNOT_REJECT_SECTION_OPTIONS = auto()
    CHANGES_NOT_ALLOWED = auto()
    DATABASE_ERROR = auto()
    DENY_REASON_DOES_NOT_EXIST = auto()
    ENTITY_NOT_FOUND = auto()
    EXTERNAL_SERVICE_ERROR = auto()
    HELSINKI_PROFILE_APPLICATION_USER_NOT_FOUND = auto()
    HELSINKI_PROFILE_INVALID_PARAMS = auto()
    HELSINKI_PROFILE_KEYCLOAK_REFRESH_TOKEN_EXPIRED = auto()
    HELSINKI_PROFILE_PERMISSION_DENIED = auto()
    HELSINKI_PROFILE_RESERVATION_USER_NOT_FOUND = auto()
    HELSINKI_PROFILE_TOKEN_INVALID = auto()
    HELSINKI_PROFILE_USER_MISSING_PROFILE_ID = auto()
    NOT_FOUND = auto()
    ORDER_CANCELLATION_NOT_ALLOWED = auto()
    ORDER_REFUND_IN_PROGRESS = auto()
    ORDER_REFUND_NOT_ALLOWED = auto()
    ORDER_STATUS_CHANGED = auto()
    OVERLAPPING_RESERVATIONS = auto()
    PINDORA_ERROR = auto()
    PRICE_CALCULATION_FAILED = auto()
    PRICE_COMPONENT_ACTIVE_DELETED = auto()
    PRICE_COMPONENT_ACTIVE_VALID_FROM_CHANGED = auto()
    PRICE_COMPONENT_AMOUNT_NEGATIVE = auto()
    PRICE_COMPONENT_BASE_HAS_CONDITIONS = auto()
    PRICE_COMPONENT_BASE_NOT_ADJUSTABLE = auto()
    PRICE_COMPONENT_DISCOUNT_WHEN_FREE = auto()
    PRICE_COMPONENT_GIVEN_TWICE = auto()
    PRICE_COMPONENT_KIND_CHANGED = auto()
    PRICE_COMPONENT_MIN_TOTAL_DURATION_NOT_BEFORE_MAX = auto()
    PRICE_COMPONENT_NOT_IN_PRICING_GROUP = auto()
    PRICE_COMPONENT_OPTION_INACTIVE = auto()
    PRICE_COMPONENT_OPTION_WRONG_UNIT_GROUP = auto()
    PRICE_COMPONENT_PAST_CHANGED = auto()
    PRICE_COMPONENT_PAST_DELETED = auto()
    PRICE_COMPONENT_SALES_ITEM_MISSING = auto()
    PRICE_COMPONENT_SALES_ITEM_TAX_LEVEL_MISMATCH = auto()
    PRICE_COMPONENT_TOTAL_DURATION_NOT_POSITIVE = auto()
    PRICE_COMPONENT_VALID_FROM_NOT_IN_FUTURE = auto()
    PRICE_COMPONENT_VALID_UNTIL_NOT_AFTER_VALID_FROM = auto()
    PRICE_COMPONENT_VALID_UNTIL_NOT_IN_FUTURE = auto()
    PRICE_OPTION_INACTIVE = auto()
    PRICING_GROUP_BEGINS_BEFORE_COMPONENTS = auto()
    PRICING_GROUP_COVERAGE_GAP = auto()
    PRICING_GROUP_COVERAGE_OVERLAP = auto()
    PRICING_GROUP_OWN_GROUP_HAS_MANY_RESERVATION_UNITS = auto()
    PRICING_GROUP_OWN_GROUP_RENAMED = auto()
    REQUIRED_FIELD_MISSING = auto()
    REQUIRES_REASON_FOR_APPLYING_FREE_OF_CHARGE = auto()
    RESERVATION_ACCESS_CODE_CHANGE_NOT_ALLOWED = auto()
    RESERVATION_ACCESS_CODE_NOT_GENERATED = auto()
    RESERVATION_APPROVING_NOT_ALLOWED = auto()
    RESERVATION_BEGIN_DATE_AFTER_END_DATE = auto()
    RESERVATION_BEGIN_IN_PAST = auto()
    RESERVATION_BEGIN_TIME_AFTER_END_TIME = auto()
    RESERVATION_CANCELLATION_NOT_ALLOWED = auto()
    RESERVATION_DENYING_NOT_ALLOWED = auto()
    RESERVATION_DURATION_INVALID = auto()
    RESERVATION_END_DATE_TOO_FAR = auto()
    RESERVATION_HAS_ENDED = auto()
    RESERVATION_MODIFICATION_NOT_ALLOWED = auto()
    RESERVATION_NOT_WITHIN_ALLOWED_TIME_RANGE = auto()
    RESERVATION_NO_PAYMENT_ORDER = auto()
    RESERVATION_PRICE_CANNOT_BE_CHANGED = auto()
    RESERVATION_PRICE_INTERVAL_TOO_LONG = auto()
    RESERVATION_PRICE_LINES_MISMATCH = auto()
    RESERVATION_PRICE_LINE_AMOUNT_NEGATIVE = auto()
    RESERVATION_PRICE_LINE_QUANTITY_NOT_POSITIVE = auto()
    RESERVATION_SERIES_ALREADY_STARTED = auto()
    RESERVATION_SERIES_HAS_ENDED = auto()
    RESERVATION_SERIES_INVALID_RECURRENCE_IN_DAYS = auto()
    RESERVATION_SERIES_INVALID_START_INTERVAL = auto()
    RESERVATION_SERIES_NOT_ACCESS_CODE = auto()
    RESERVATION_SERIES_NOT_OPEN = auto()
    RESERVATION_SERIES_NO_FUTURE_RESERVATIONS = auto()
    RESERVATION_SERIES_NO_RESERVATION = auto()
    RESERVATION_SERIES_OVERLAPS = auto()
    RESERVATION_SERIES_SHOULD_NOT_HAVE_ACTIVE_ACCESS_CODE = auto()
    RESERVATION_STATE_CHANGE_NOT_ALLOWED = auto()
    RESERVATION_TIME_DOES_NOT_MATCH_ALLOWED_INTERVAL = auto()
    RESERVATION_TYPE_NOT_ALLOWED = auto()
    RESERVATION_UNIT_ADULT_RESERVEE_REQUIRED = auto()
    RESERVATION_UNIT_CANNOT_USE_PRICING_GROUP = auto()
    RESERVATION_UNIT_FIRST_RESERVABLE_DATETIME_NOT_CALCULATED = auto()
    RESERVATION_UNIT_FREE_OF_CHARGE_NOT_ALLOWED = auto()
    RESERVATION_UNIT_HAS_FUTURE_RESERVATIONS = auto()
    RESERVATION_UNIT_IN_OPEN_ROUND = auto()
    RESERVATION_UNIT_IN_PENDING_APPLICATION_ROUND = auto()
    RESERVATION_UNIT_MAX_DURATION_EXCEEDED = auto()
    RESERVATION_UNIT_MAX_NUMBER_OF_RESERVATIONS_EXCEEDED = auto()
    RESERVATION_UNIT_MAX_RESERVATION_DURATION_INVALID = auto()
    RESERVATION_UNIT_MIN_DURATION_NOT_EXCEEDED = auto()
    RESERVATION_UNIT_MIN_MAX_RESERVATION_DURATIONS_INVALID = auto()
    RESERVATION_UNIT_MIN_PERSONS_GREATER_THAN_MAX_PERSONS = auto()
    RESERVATION_UNIT_MIN_RESERVATION_DURATION_INVALID = auto()
    RESERVATION_UNIT_MISSING_ACTIVE_ACCESS_TYPE = auto()
    RESERVATION_UNIT_MISSING_PAYMENT_PRODUCT = auto()
    RESERVATION_UNIT_MISSING_PAYMENT_TYPE = auto()
    RESERVATION_UNIT_MISSING_RESERVATION_UNIT_TYPE = auto()
    RESERVATION_UNIT_MISSING_SPACES_OR_RESOURCES = auto()
    RESERVATION_UNIT_MISSING_PRICE = auto()
    RESERVATION_UNIT_MISSING_TRANSLATIONS = auto()
    RESERVATION_UNIT_NOT_DIRECT_BOOKABLE = auto()
    RESERVATION_UNIT_NOT_FOUND_IN_PINDORA = auto()
    RESERVATION_UNIT_NOT_FOR_APPLICATION_ROUND = auto()
    RESERVATION_UNIT_NOT_RESERVABLE = auto()
    RESERVATION_UNIT_OWN_PRICING_BEGINS_IN_NEXT_PRICING_GROUP = auto()
    RESERVATION_UNIT_PRICING_GROUP_BEGINS_NOT_IN_FUTURE = auto()
    RESERVATION_UNIT_PRICING_GROUP_BEGINS_TWICE = auto()
    RESERVATION_UNIT_USES_SHARED_PRICING_GROUP = auto()
    RESERVATION_WRONG_ACCESS_TYPE = auto()
    TAX_LEVEL_HAS_NO_RATE = auto()
    UNIT_GROUP_NOT_USED_FOR_PRICING = auto()
    UPSTREAM_CALL_FAILED = auto()
    USER_NOT_INTERNAL_USER = auto()
    USER_NOT_OF_AGE = auto()
