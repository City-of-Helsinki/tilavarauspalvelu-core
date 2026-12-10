from typing import TYPE_CHECKING

from graphene_django_extensions import NestingModelSerializer
from graphene_django_extensions.fields import EnumFriendlyChoiceField
from rest_framework.exceptions import ValidationError
from rest_framework.fields import IntegerField

from tilavarauspalvelu.enums import AccessType, ReservationStateChoice
from tilavarauspalvelu.exceptions import PriceCalculationError
from tilavarauspalvelu.integrations.email.main import EmailService
from tilavarauspalvelu.integrations.keyless_entry import PindoraService
from tilavarauspalvelu.integrations.sentry import SentryLogger
from tilavarauspalvelu.models import Reservation
from tilavarauspalvelu.services.pricing.price_lines import build_price_lines, save_reservation_price_lines
from tilavarauspalvelu.typing import ReservationAdjustTimeData, error_codes
from utils.date_utils import DEFAULT_TIMEZONE, datetime_difference
from utils.external_service.errors import ExternalServiceError

if TYPE_CHECKING:
    from tilavarauspalvelu.services.pricing.price_lines import PriceLines


class ReservationAdjustTimeSerializer(NestingModelSerializer[Reservation, ReservationAdjustTimeData]):
    """Adjust the time of a reservation."""

    instance: Reservation
    price_lines: PriceLines

    pk = IntegerField(required=True)

    state = EnumFriendlyChoiceField(
        choices=ReservationStateChoice.choices,
        enum=ReservationStateChoice,
        read_only=True,
    )

    class Meta:
        model = Reservation
        fields = [
            "pk",
            "begins_at",
            "ends_at",
            "state",
        ]
        extra_kwargs = {
            "begins_at": {"required": True},
            "ends_at": {"required": True},
        }

    def validate(self, data: ReservationAdjustTimeData) -> ReservationAdjustTimeData:
        self.instance.user.validators.validate_is_internal_user_if_ad_user()

        self.instance.validators.validate_reservation_state_allows_rescheduling()
        self.instance.validators.validate_reservation_type_allows_rescheduling()
        self.instance.validators.validate_reservation_not_handled()
        self.instance.validators.validate_reservation_not_paid()
        self.instance.validators.validate_reservation_not_past_or_ongoing()

        begins_at = data["begins_at"].astimezone(DEFAULT_TIMEZONE)
        ends_at = data["ends_at"].astimezone(DEFAULT_TIMEZONE)
        duration = datetime_difference(start_datetime=begins_at, end_datetime=ends_at)

        current_begin = self.instance.begins_at.astimezone(DEFAULT_TIMEZONE)

        reservation_unit = self.instance.reservation_unit

        reservation_unit.validators.validate_reservation_unit_is_direct_bookable()
        reservation_unit.validators.validate_reservation_unit_is_published()
        reservation_unit.validators.validate_reservation_unit_is_reservable_at(begin=begins_at)
        reservation_unit.validators.validate_begin_before_end(begin=begins_at, end=ends_at)
        reservation_unit.validators.validate_duration_is_allowed(duration=duration)
        reservation_unit.validators.validate_reservation_days_before(begin=begins_at)
        reservation_unit.validators.validate_reservation_unit_is_open(begin=begins_at, end=ends_at)
        reservation_unit.validators.validate_cancellation_rule(begin=current_begin)
        reservation_unit.validators.validate_not_in_open_application_round(begin=begins_at.date(), end=ends_at.date())
        reservation_unit.validators.validate_reservation_begin_time(begin=begins_at)
        reservation_unit.validators.validate_no_overlapping_reservations(
            begins_at=begins_at, ends_at=ends_at, ignore_ids=[self.instance.pk]
        )

        try:
            self.price_lines = build_price_lines(
                reservation_unit=reservation_unit,
                price_option=self.instance.price_option,
                begin=begins_at,
                end=ends_at,
            )
        except PriceCalculationError as error:
            msg = "Reservation cannot be rescheduled since it has no price at the new time."
            raise ValidationError(msg, code=error_codes.RESERVATION_MODIFICATION_NOT_ALLOWED) from error

        if self.price_lines.calculation.total > 0:
            msg = "Reservation cannot be rescheduled to a point where it would become paid."
            raise ValidationError(msg, code=error_codes.RESERVATION_MODIFICATION_NOT_ALLOWED)

        if self.instance.requires_handling:
            data["state"] = ReservationStateChoice.REQUIRES_HANDLING

        data["buffer_time_before"] = reservation_unit.actions.get_actual_before_buffer(begins_at)
        data["buffer_time_after"] = reservation_unit.actions.get_actual_after_buffer(ends_at)
        data["access_type"] = reservation_unit.actions.get_access_type_at(begins_at, default=AccessType.UNRESTRICTED)

        return data

    def update(self, instance: Reservation, validated_data: ReservationAdjustTimeData) -> Reservation:
        previous_data = ReservationAdjustTimeData(
            begins_at=instance.begins_at,
            ends_at=instance.ends_at,
            state=ReservationStateChoice(instance.state),
            buffer_time_before=instance.buffer_time_before,
            buffer_time_after=instance.buffer_time_after,
            access_type=AccessType(instance.access_type),
        )

        had_access_code = instance.access_type == AccessType.ACCESS_CODE
        super().update(instance=instance, validated_data=validated_data)
        has_access_code = instance.access_type == AccessType.ACCESS_CODE

        # After rescheduling the reservation, check for overlapping reservations again.
        # This can fail if another reservation is created of moved to the same time
        # in a reservation unit in the same space-resource hierarchy at almost the same time.
        if instance.actions.overlapping_reservations().exists():
            # Rollback the changes
            super().update(instance=instance, validated_data=previous_data)
            msg = "Overlapping reservations were created at the same time."
            raise ValidationError(msg, code=error_codes.OVERLAPPING_RESERVATIONS)

        if had_access_code or has_access_code:
            try:
                PindoraService.sync_access_code(obj=instance)
            except ExternalServiceError as error:
                SentryLogger.log_exception(
                    error,
                    details=f"Reservation: {instance.pk}",
                )
                # Rollback the changes
                super().update(instance=instance, validated_data=previous_data)
                raise ValidationError(str(error), code=error_codes.PINDORA_ERROR) from error

        save_reservation_price_lines(reservation=instance, price_lines=self.price_lines)

        EmailService.send_reservation_rescheduled_email(reservation=instance)

        if instance.state == ReservationStateChoice.REQUIRES_HANDLING:
            EmailService.send_reservation_requires_handling_staff_notification_email(reservation=instance)

        return instance
