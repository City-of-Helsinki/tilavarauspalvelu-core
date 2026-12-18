from typing import TYPE_CHECKING

from django.conf import settings
from graphene_django_extensions import NestingModelSerializer
from graphene_django_extensions.fields import IntegerPrimaryKeyField
from rest_framework.exceptions import ValidationError
from rest_framework.fields import DateTimeField, IntegerField

from tilavarauspalvelu.enums import AccessType, PaymentType
from tilavarauspalvelu.exceptions import PriceCalculationError
from tilavarauspalvelu.integrations.helsinki_profile.clients import HelsinkiProfileClient
from tilavarauspalvelu.integrations.keyless_entry import PindoraService
from tilavarauspalvelu.integrations.sentry import SentryLogger
from tilavarauspalvelu.models import Reservation, ReservationUnit
from tilavarauspalvelu.services.pricing.price_lines import build_price_lines, save_reservation_price_lines
from tilavarauspalvelu.typing import ReservationCreateData, error_codes
from utils.date_utils import DEFAULT_TIMEZONE, datetime_difference
from utils.external_service.errors import ExternalServiceError, ExternalServiceRequestError

if TYPE_CHECKING:
    from tilavarauspalvelu.integrations.helsinki_profile.typing import ReservationPrefillInfo
    from tilavarauspalvelu.models import User
    from tilavarauspalvelu.services.pricing.price_lines import PriceLines
    from tilavarauspalvelu.typing import AnyUser, WSGIRequest

__all__ = [
    "ReservationCreateSerializer",
]


class ReservationCreateSerializer(NestingModelSerializer[Reservation, ReservationCreateData]):
    """Create a tentative reservation before moving to the checkout flow."""

    price_lines: PriceLines

    pk = IntegerField(read_only=True)
    reservation_unit = IntegerPrimaryKeyField(queryset=ReservationUnit.objects, required=True, write_only=True)

    begins_at = DateTimeField(required=True, write_only=True)
    ends_at = DateTimeField(required=True, write_only=True)

    class Meta:
        model = Reservation
        fields = [
            "pk",
            "reservation_unit",
            "begins_at",
            "ends_at",
        ]

    def validate(self, data: ReservationCreateData) -> ReservationCreateData:
        reservation_unit = data["reservation_unit"]
        begins_at = data["begins_at"].astimezone(DEFAULT_TIMEZONE)
        ends_at = data["ends_at"].astimezone(DEFAULT_TIMEZONE)
        duration = datetime_difference(start_datetime=begins_at, end_datetime=ends_at)

        # Endpoint requires users to be logged in
        user: User = self.context["request"].user

        user.validators.validate_is_internal_user_if_ad_user()

        reservation_unit.validators.validate_reservation_unit_is_direct_bookable()
        reservation_unit.validators.validate_reservation_unit_is_published()
        reservation_unit.validators.validate_reservation_unit_is_reservable_at(begin=begins_at)
        reservation_unit.validators.validate_user_is_adult_if_required(user=user)
        reservation_unit.validators.validate_user_has_not_exceeded_max_reservations(user=user)
        reservation_unit.validators.validate_begin_before_end(begin=begins_at, end=ends_at)
        reservation_unit.validators.validate_duration_is_allowed(duration=duration)
        reservation_unit.validators.validate_reservation_days_before(begin=begins_at)
        reservation_unit.validators.validate_reservation_unit_is_open(begin=begins_at, end=ends_at)
        reservation_unit.validators.validate_not_in_open_application_round(begin=begins_at.date(), end=ends_at.date())
        reservation_unit.validators.validate_reservation_begin_time(begin=begins_at)
        reservation_unit.validators.validate_no_overlapping_reservations(begins_at=begins_at, ends_at=ends_at)

        try:
            self.price_lines = build_price_lines(
                reservation_unit=reservation_unit,
                price_option=None,
                begin=begins_at,
                end=ends_at,
            )
        except PriceCalculationError as error:
            raise ValidationError(str(error), code=error_codes.PRICE_CALCULATION_FAILED) from error

        if self.price_lines.calculation.total > 0:
            reservation_unit.validators.validate_has_payment_type()

            if reservation_unit.payment_type != PaymentType.ON_SITE:
                reservation_unit.validators.validate_has_payment_product()

        data["buffer_time_before"] = reservation_unit.actions.get_actual_before_buffer(begins_at)
        data["buffer_time_after"] = reservation_unit.actions.get_actual_after_buffer(ends_at)
        data["user"] = user
        data["reservee_used_ad_login"] = getattr(user.id_token, "is_ad_login", False)
        data["access_type"] = reservation_unit.actions.get_access_type_at(begins_at, default=AccessType.UNRESTRICTED)

        if settings.PREFILL_RESERVATION_WITH_PROFILE_DATA:
            self.prefill_reservation_from_profile(data)

        return data

    def prefill_reservation_from_profile(self, data: ReservationCreateData) -> None:
        request: WSGIRequest = self.context["request"]
        user: AnyUser = request.user
        if user.is_anonymous:
            return

        id_token = user.id_token
        if id_token is None or id_token.is_ad_login:
            return

        try:
            prefill_info = HelsinkiProfileClient.get_reservation_prefill_info(user=user, session=request.session)
        except ExternalServiceError as error:
            SentryLogger.log_exception(
                error,
                details="Failed to read Helsinki Profile prefill data",
                user=user.pk,
            )
            prefill_info = None
        except Exception as error:  # noqa: BLE001
            msg = "Unexpected error reading profile data"
            SentryLogger.log_exception(error, details=msg, user=user.pk)
            return

        # Primarily use the prefill info directly from the profile, but if it is not available,
        # use the prefill info stored in the session.
        reservation_prefill_info: ReservationPrefillInfo | None
        reservation_prefill_info = prefill_info or request.session.get("reservation_prefill_info")
        if reservation_prefill_info is None:
            return

        # The session can have data from an older version, so a key can be missing.
        first_name = reservation_prefill_info.get("reservee_first_name")
        if first_name is not None:
            data["reservee_first_name"] = first_name

        last_name = reservation_prefill_info.get("reservee_last_name")
        if last_name is not None:
            data["reservee_last_name"] = last_name

        email = reservation_prefill_info.get("reservee_email")
        if email is not None:
            data["reservee_email"] = email

        phone = reservation_prefill_info.get("reservee_phone")
        if phone is not None:
            data["reservee_phone"] = phone

        address_zip = reservation_prefill_info.get("reservee_address_zip")
        if address_zip is not None:
            data["reservee_address_zip"] = address_zip

        municipality = reservation_prefill_info.get("municipality")
        if municipality is not None:
            data["municipality"] = municipality

    def create(self, validated_data: ReservationCreateData) -> Reservation:
        reservation: Reservation = super().create(validated_data)
        save_reservation_price_lines(reservation=reservation, price_lines=self.price_lines)

        # After creating the reservation, check again if there are any overlapping reservations.
        # This can fail if two reservations are created for reservation units in the same
        # space-resource hierarchy at almost the same time, meaning when we check for overlapping
        # reservations during validation, neither of the reservations are yet created.
        if reservation.actions.overlapping_reservations().exists():
            reservation.delete()
            msg = "Overlapping reservations were created at the same time."
            raise ValidationError(msg, code=error_codes.OVERLAPPING_RESERVATIONS)

        # Check the maximum number of reservations again for the same reason.
        reservation_unit = reservation.reservation_unit
        if reservation_unit.max_reservations_per_user is not None:
            user_reservations = Reservation.objects.all().filter_for_user_num_active_reservations(
                reservation_unit,
                reservation.user,
            )
            user_reservation_count = user_reservations.count()
            if user_reservation_count > reservation_unit.max_reservations_per_user:
                reservation.delete()
                msg = "Maximum number of active reservations for this reservation unit exceeded."
                raise ValidationError(msg, code=error_codes.RESERVATION_UNIT_MAX_NUMBER_OF_RESERVATIONS_EXCEEDED)

        # Pindora request must succeed, otherwise the reservation is removed.
        # Do this after the second overlapping reservation check, so that we don't need to
        # remove the access code in Pindora from the removed reservation.
        if reservation.access_type == AccessType.ACCESS_CODE:
            try:
                PindoraService.create_access_code(obj=reservation)

            except Exception as error:
                if isinstance(error, ExternalServiceRequestError):
                    SentryLogger.log_exception(error, details=f"Reservation: {reservation.pk}")
                reservation.delete()
                code = error_codes.PINDORA_ERROR if isinstance(error, ExternalServiceError) else None
                raise ValidationError(str(error), code=code) from error

        return reservation
