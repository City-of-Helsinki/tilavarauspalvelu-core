import dataclasses
import datetime
from typing import TYPE_CHECKING

from django.conf import settings
from django.db import models
from rest_framework.exceptions import ValidationError
from whenever import Instant, TimeDelta, ZonedDateTime

from tilavarauspalvelu.enums import (
    PriceComponentKind,
    ReservationKind,
    ReservationTypeChoice,
    ReservationUnitPublishingState,
)
from tilavarauspalvelu.models import PriceComponent, Reservation, ReservationUnitPricingGroup
from tilavarauspalvelu.typing import error_codes
from utils.date_utils import DEFAULT_TIMEZONE_ID, local_add_days, local_date, local_datetime, local_start_of_day

if TYPE_CHECKING:
    from collections.abc import Collection

    from tilavarauspalvelu.models import ReservationPriceLine, ReservationUnit, User

__all__ = [
    "ReservationUnitValidator",
]


@dataclasses.dataclass(slots=True, frozen=True)
class ReservationUnitValidator:
    reservation_unit: ReservationUnit

    def validate_has_price_today(self) -> None:
        """A free price is a price too. A reservation unit without a price in effect today cannot be published."""
        today = local_date()
        pricing_group_row = (
            ReservationUnitPricingGroup.objects
            .filter(reservation_unit=self.reservation_unit, begins__lte=today)
            .order_by("-begins")
            .first()
        )
        has_price = (
            pricing_group_row is not None
            and PriceComponent.objects.filter(
                models.Q(valid_until__isnull=True) | models.Q(valid_until__gt=today),
                # Same as the price summary: a component of an inactive price option is not a price.
                models.Q(price_option__isnull=True) | models.Q(price_option__is_active=True),
                pricing_group_id=pricing_group_row.pricing_group_id,
                kind=PriceComponentKind.BASE,
                valid_from__lte=today,
            ).exists()
        )
        if not has_price:
            msg = "Not draft reservation unit must have a price in effect today."
            raise ValidationError(msg, code=error_codes.RESERVATION_UNIT_MISSING_PRICE)

    def validate_reservation_unit_is_published(self) -> None:
        if self.reservation_unit.publishing_state not in ReservationUnitPublishingState.states_that_are_visible:
            msg = "Reservation unit is not currently published."
            raise ValidationError(msg, code=error_codes.RESERVATION_UNIT_NOT_RESERVABLE)

    def validate_reservation_unit_is_reservable_at(self, begin: Instant) -> None:
        if not self.reservation_unit.actions.is_reservable_at(moment=begin):
            msg = "Reservation unit is not reservable at the time of the reservation."
            raise ValidationError(msg, code=error_codes.RESERVATION_UNIT_NOT_RESERVABLE)

    def validate_user_is_adult_if_required(self, user: User) -> None:
        if self.reservation_unit.require_adult_reservee:
            user.validators.validate_is_of_age(code=error_codes.RESERVATION_UNIT_ADULT_RESERVEE_REQUIRED)

    def validate_user_has_not_exceeded_max_reservations(self, user: User) -> None:
        if self.reservation_unit.max_reservations_per_user is None:
            return

        qs = Reservation.objects.all().filter_for_user_num_active_reservations(self.reservation_unit, user)

        num_active_user_reservations = qs.count()
        if num_active_user_reservations >= self.reservation_unit.max_reservations_per_user:
            msg = "Maximum number of active reservations for this reservation unit exceeded."
            raise ValidationError(msg, code=error_codes.RESERVATION_UNIT_MAX_NUMBER_OF_RESERVATIONS_EXCEEDED)

    def validate_reservation_unit_is_direct_bookable(self) -> None:
        if self.reservation_unit.reservation_kind == ReservationKind.SEASON:
            msg = "Reservation unit is not direct bookable."
            raise ValidationError(msg, code=error_codes.RESERVATION_UNIT_NOT_DIRECT_BOOKABLE)

    def validate_begin_before_end(self, *, begin: Instant, end: Instant) -> None:
        if begin >= end:
            msg = "Reservation must end after it begins"
            raise ValidationError(msg, code=error_codes.RESERVATION_DURATION_INVALID)

    def validate_duration_is_allowed(self, duration: TimeDelta) -> None:
        if duration <= TimeDelta.ZERO:
            msg = "Reservation duration must be positive."
            raise ValidationError(msg, code=error_codes.RESERVATION_DURATION_INVALID)

        max_duration = self.reservation_unit.max_reservation_duration
        if max_duration and duration > TimeDelta(max_duration):
            msg = "Reservation duration exceeds reservation unit's maximum allowed duration."
            raise ValidationError(msg, code=error_codes.RESERVATION_UNIT_MAX_DURATION_EXCEEDED)

        min_duration = self.reservation_unit.min_reservation_duration
        if min_duration and duration < TimeDelta(min_duration):
            msg = "Reservation duration is less than the reservation unit's minimum allowed duration."
            raise ValidationError(msg, code=error_codes.RESERVATION_UNIT_MIN_DURATION_NOT_EXCEEDED)

        interval_minutes = self.reservation_unit.actions.start_interval_minutes

        if duration % TimeDelta(minutes=interval_minutes) != TimeDelta.ZERO:
            msg = f"Reservation duration is not a multiple of the start interval of {interval_minutes} minutes."
            raise ValidationError(msg, code=error_codes.RESERVATION_TIME_DOES_NOT_MATCH_ALLOWED_INTERVAL)

    def validate_reservation_begin_time(self, begin: Instant) -> None:
        if begin < Instant.now():
            msg = "Reservation cannot begin in the past."
            raise ValidationError(msg, code=error_codes.RESERVATION_BEGIN_IN_PAST)

        local_begin = begin.to_tz(DEFAULT_TIMEZONE_ID)
        begin_date = local_begin.date().to_stdlib()
        begin_time = local_begin.time().to_stdlib()
        possible_start_times = self.reservation_unit.actions.get_possible_start_times(begin_date)

        if begin_time not in possible_start_times:
            msg = "Reservation start time does not match the reservation unit's allowed start interval."
            raise ValidationError(msg, code=error_codes.RESERVATION_TIME_DOES_NOT_MATCH_ALLOWED_INTERVAL)

    def validate_reservation_begin_time_staff(self, begin: Instant) -> None:
        now = ZonedDateTime.now(DEFAULT_TIMEZONE_ID)

        # Staff can move reservations to an earlier time today,
        # or yesterday if it's the first hour of the day.
        min_allowed_date = now.date().to_stdlib()
        if now.hour == 0:
            min_allowed_date -= datetime.timedelta(days=1)

        local_begin = begin.to_tz(DEFAULT_TIMEZONE_ID)
        begin_date = local_begin.date().to_stdlib()
        if begin_date < min_allowed_date:
            msg = "Reservation cannot begin this much in the past."
            raise ValidationError(msg, code=error_codes.RESERVATION_BEGIN_IN_PAST)

        begin_time = local_begin.time().to_stdlib()
        possible_start_times = self.reservation_unit.actions.get_possible_start_times_staff()

        if begin_time not in possible_start_times:
            msg = "Reservation start time does not match the reservation unit's allowed start interval."
            raise ValidationError(msg, code=error_codes.RESERVATION_TIME_DOES_NOT_MATCH_ALLOWED_INTERVAL)

    def validate_no_overlapping_reservations(
        self,
        *,
        begins_at: datetime.datetime,
        ends_at: datetime.datetime,
        new_buffer_time_before: datetime.timedelta | None = None,
        new_buffer_time_after: datetime.timedelta | None = None,
        ignore_ids: Collection[int] = (),
    ) -> None:
        # TODO: Using this might fail unrelated mutations if there is an overlapping reservation in one mutation.
        if self.reservation_unit.actions.has_overlapping_reservations(
            start_datetime=begins_at,
            end_datetime=ends_at,
            buffer_time_before=new_buffer_time_before,
            buffer_time_after=new_buffer_time_after,
            ignore_ids=ignore_ids,
        ):
            msg = "Reservation overlaps with existing reservations."
            raise ValidationError(msg, code=error_codes.OVERLAPPING_RESERVATIONS)

    def validate_reservation_days_before(self, begin: Instant) -> None:
        # The limits are calendar days, so they do not depend on the length of the days between.
        max_days_before = self.reservation_unit.reservations_max_days_before
        if max_days_before:
            last_begin = local_add_days(local_datetime(), days=max_days_before)
            if begin > Instant(last_begin):
                msg = f"Reservation start time is earlier than {max_days_before} days before."
                raise ValidationError(msg, code=error_codes.RESERVATION_NOT_WITHIN_ALLOWED_TIME_RANGE)

        min_days_before = self.reservation_unit.reservations_min_days_before
        if min_days_before:
            first_begin = local_add_days(local_start_of_day(), days=min_days_before)
            if begin < Instant(first_begin):
                msg = f"Reservation start time is later than {min_days_before} days before."
                raise ValidationError(msg, code=error_codes.RESERVATION_NOT_WITHIN_ALLOWED_TIME_RANGE)

    def validate_reservation_unit_is_open(self, *, begin: Instant, end: Instant) -> None:
        if not self.reservation_unit.actions.is_open(start_datetime=begin, end_datetime=end):
            msg = "Reservation unit is not open within desired reservation time."
            raise ValidationError(msg, code=error_codes.RESERVATION_UNIT_NOT_RESERVABLE)

    def validate_not_in_open_application_round(self, *, begin: datetime.date, end: datetime.date) -> None:
        if self.reservation_unit.actions.is_in_open_application_round(start_date=begin, end_date=end):
            msg = "Reservation unit is in an open application round."
            raise ValidationError(msg, code=error_codes.RESERVATION_UNIT_IN_OPEN_ROUND)

    def validate_can_be_added_to_application_round(self) -> None:
        name = self.reservation_unit.name

        if self.reservation_unit.is_archived:
            msg = f"Reservation unit '{name}' is archived, so it cannot be added to an application round."
            raise ValidationError(msg, code=error_codes.RESERVATION_UNIT_NOT_FOR_APPLICATION_ROUND)

        if self.reservation_unit.is_draft:
            msg = f"Reservation unit '{name}' is a draft, so it cannot be added to an application round."
            raise ValidationError(msg, code=error_codes.RESERVATION_UNIT_NOT_FOR_APPLICATION_ROUND)

    def validate_not_removed_from_pending_application_rounds(
        self,
        *,
        is_draft: bool,
        is_archived: bool,
        reservation_kind: ReservationKind,
    ) -> None:
        """
        Check that the new values keep the reservation unit usable in the application rounds
        whose reservations are not made yet. Values that do not change are not checked.
        """
        becomes_draft = is_draft and not self.reservation_unit.is_draft
        becomes_archived = is_archived and not self.reservation_unit.is_archived
        becomes_direct_only = (
            reservation_kind == ReservationKind.DIRECT
            and self.reservation_unit.reservation_kind != ReservationKind.DIRECT
        )
        if not becomes_draft and not becomes_archived and not becomes_direct_only:
            return

        pending_rounds = self.reservation_unit.application_rounds.all().reservations_pending().order_by("name")
        round_names = list(pending_rounds.values_list("name", flat=True))
        if not round_names:
            return

        msg = (
            f"Reservation unit is in application rounds whose reservations are not made yet: "
            f"{', '.join(round_names)}. It cannot be a draft, be archived, or allow only direct reservations "
            f"until it is removed from these rounds."
        )
        raise ValidationError(msg, code=error_codes.RESERVATION_UNIT_IN_PENDING_APPLICATION_ROUND)

    def validate_has_payment_type(self) -> None:
        if self.reservation_unit.payment_type is None:
            msg = "Reservation unit has no payment type."
            raise ValidationError(msg, code=error_codes.RESERVATION_UNIT_MISSING_PAYMENT_TYPE)

    def validate_has_payment_products(self, *, price_lines: Collection[ReservationPriceLine]) -> None:
        """Each price line with a positive final amount must have a verkkokauppa product for its sales item."""
        if settings.MOCK_VERKKOKAUPPA_API_ENABLED:
            return

        paid_lines = [
            line for line in price_lines if (line.amount if line.override_amount is None else line.override_amount) > 0
        ]
        if not paid_lines:
            return

        msg = "Reservation unit is missing payment product"

        if any(line.sales_item_id is None for line in paid_lines):
            raise ValidationError(msg, code=error_codes.RESERVATION_UNIT_MISSING_PAYMENT_PRODUCT)

        merchant = self.reservation_unit.actions.get_merchant()
        if merchant is None:
            raise ValidationError(msg, code=error_codes.RESERVATION_UNIT_MISSING_PAYMENT_PRODUCT)

        sales_item_pks = {line.sales_item_id for line in paid_lines}
        products = self.reservation_unit.payment_products.filter(merchant=merchant, sales_item__in=sales_item_pks)
        sales_item_pks_with_product = set(products.values_list("sales_item_id", flat=True))

        if sales_item_pks != sales_item_pks_with_product:
            raise ValidationError(msg, code=error_codes.RESERVATION_UNIT_MISSING_PAYMENT_PRODUCT)

    def validate_cancellation_rule(self, begin: Instant) -> None:
        cancel_rule = self.reservation_unit.cancellation_rule
        if cancel_rule is None:
            msg = "Reservation cannot be changed because it has no cancellation rule."
            raise ValidationError(msg, code=error_codes.CANCELLATION_NOT_ALLOWED)

        cancel_period = TimeDelta(cancel_rule.can_be_cancelled_time_before or datetime.timedelta())
        last_cancellable_moment = begin - cancel_period

        if Instant.now() > last_cancellable_moment:
            msg = "Reservation time cannot be changed because the cancellation period has expired."
            raise ValidationError(msg, code=error_codes.CANCELLATION_TIME_PAST)

    def validate_can_create_reservation_type(self, reservation_type: ReservationTypeChoice) -> None:
        if reservation_type not in ReservationTypeChoice.types_that_staff_can_create:
            msg = "Staff users are not allowed to create reservations of this type."
            raise ValidationError(msg, code=error_codes.RESERVATION_TYPE_NOT_ALLOWED)
