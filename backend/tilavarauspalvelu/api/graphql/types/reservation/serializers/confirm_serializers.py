from graphene_django_extensions import NestingModelSerializer
from graphene_django_extensions.fields import EnumFriendlyChoiceField
from rest_framework.exceptions import ValidationError
from rest_framework.fields import IntegerField

from tilavarauspalvelu.enums import AccessType, PaymentType, ReservationStateChoice
from tilavarauspalvelu.exceptions import MissingValueError, ReservationOrderCreationError, TaxLevelHasNoRateError
from tilavarauspalvelu.integrations.email.main import EmailService
from tilavarauspalvelu.integrations.keyless_entry import PindoraService
from tilavarauspalvelu.integrations.sentry import SentryLogger
from tilavarauspalvelu.models import Reservation
from tilavarauspalvelu.services.pricing.price_lines import set_price_line_taxes
from tilavarauspalvelu.typing import ReservationConfirmData, error_codes
from utils.date_utils import local_date, local_datetime
from utils.external_service.errors import ExternalServiceError

__all__ = [
    "ReservationConfirmSerializer",
]


class ReservationConfirmSerializer(NestingModelSerializer[Reservation, ReservationConfirmData]):
    """Confirm a tentative reservation. Reservation might still require handling and/or payment."""

    instance: Reservation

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
            "state",
        ]

    def validate(self, data: ReservationConfirmData) -> ReservationConfirmData:
        self.instance.validators.validate_can_change_reservation()
        self.instance.validators.validate_no_payment_order()
        self.instance.validators.validate_required_metadata_fields()
        self.instance.validators.validate_free_of_charge_arguments()

        data["confirmed_at"] = local_datetime()

        # If no payment is required, we can skip the rest of the validation.
        if self.instance.total_price_net == 0:
            data["payment_type"] = None
            data["state"] = self.instance.actions.get_state_on_reservation_confirmed(payment_type=None)
            return data

        reservation_unit = self.instance.reservation_unit
        reservation_unit.validators.validate_has_payment_type()
        if reservation_unit.payment_type is None:
            msg = "The reservation unit is validated to have a payment type."
            raise MissingValueError(msg)

        data["payment_type"] = PaymentType(reservation_unit.payment_type)

        if data["payment_type"] != PaymentType.ON_SITE:
            price_lines = list(self.instance.price_lines.all())
            reservation_unit.validators.validate_has_payment_products(price_lines=price_lines)

        data["state"] = self.instance.actions.get_state_on_reservation_confirmed(payment_type=data["payment_type"])

        return data

    def update(self, instance: Reservation, validated_data: ReservationConfirmData) -> Reservation:
        state = validated_data["state"]

        try:
            # A webshop payment uses the tax rates of the date of sale.
            # Set them before the payment order, so that it gets the right tax amounts.
            if validated_data["payment_type"] in PaymentType.requires_verkkokauppa:
                set_price_line_taxes(reservation=self.instance, on_date=local_date())

            if self.instance.total_price_net > 0 and state.should_create_payment_order:
                payment_type = validated_data["payment_type"]
                if payment_type is None:
                    msg = "The validation sets the payment type."
                    raise MissingValueError(msg)

                self.instance.actions.create_payment_order_paid_immediately(payment_type=payment_type)

        except ReservationOrderCreationError as error:
            raise ValidationError(str(error), code=error_codes.UPSTREAM_CALL_FAILED) from error
        except TaxLevelHasNoRateError as error:
            raise ValidationError(str(error), code=error_codes.TAX_LEVEL_HAS_NO_RATE) from error

        super().update(instance=instance, validated_data=validated_data)

        if instance.state == ReservationStateChoice.CONFIRMED:
            if instance.access_type == AccessType.ACCESS_CODE:
                # Allow activation in Pindora to fail, will be handled by a background task.
                try:
                    PindoraService.activate_access_code(obj=instance)
                except ExternalServiceError as error:
                    SentryLogger.log_exception(error, details=f"Reservation: {instance.pk}")

            EmailService.send_reservation_created_email(reservation=instance)
            EmailService.send_reservation_created_staff_notification_email(reservation=instance)

        elif instance.state == ReservationStateChoice.REQUIRES_HANDLING:
            EmailService.send_reservation_requires_handling_email(reservation=instance)
            EmailService.send_reservation_requires_handling_staff_notification_email(reservation=instance)

        return instance
