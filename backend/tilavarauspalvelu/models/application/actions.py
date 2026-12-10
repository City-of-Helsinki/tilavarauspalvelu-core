import dataclasses
from typing import TYPE_CHECKING

from django.conf import settings
from django.db import transaction

from tilavarauspalvelu.enums import ApplicationSubscriptionStatus, ReservationCancelReasonChoice, ReservationStateChoice
from tilavarauspalvelu.exceptions import ApplicationSubscriptionOrderCreationError, MissingValueError
from tilavarauspalvelu.integrations.email.main import EmailService
from tilavarauspalvelu.integrations.keyless_entry import PindoraService
from tilavarauspalvelu.integrations.keyless_entry.exceptions import PindoraNotFoundError
from tilavarauspalvelu.integrations.sentry import SentryLogger
from tilavarauspalvelu.integrations.verkkokauppa.helpers import (
    create_mock_verkkokauppa_subscription_order,
    get_verkkokauppa_subscription_order_params,
)
from tilavarauspalvelu.integrations.verkkokauppa.order.exceptions import CreateOrderError
from tilavarauspalvelu.integrations.verkkokauppa.verkkokauppa_api_client import VerkkokauppaAPIClient
from tilavarauspalvelu.models import (
    AllocatedTimeSlot,
    Application,
    ApplicationSection,
    ApplicationSubscription,
    Reservation,
    ReservationUnitOption,
)
from utils.date_utils import local_date_of, local_datetime, utc_datetime
from utils.external_service.errors import ExternalServiceError

if TYPE_CHECKING:
    import datetime

    from tilavarauspalvelu.integrations.verkkokauppa.order.types import Order
    from tilavarauspalvelu.typing import AnyUser


__all__ = [
    "ApplicationActions",
]


@dataclasses.dataclass(slots=True, frozen=True)
class ApplicationActions:
    application: Application

    def reset_application_allocation(self) -> None:
        """
        Remove application allocations, and unlock locked reservation unit options.
        Rejected options stay rejected.
        """
        ReservationUnitOption.objects.filter(application_section__application=self.application).update(is_locked=False)

        AllocatedTimeSlot.objects.filter(
            reservation_unit_option__application_section__application=self.application,
        ).delete()

    def reset_sent_at_if_changed_by_applicant(self, *, user: AnyUser) -> None:
        """
        A sent application must be validated and sent again after the applicant changes it.
        A change by staff keeps the application sent.
        """
        if user.pk != self.application.user_id:
            return

        self.application.sent_at = None
        self.application.save(update_fields=["sent_at", "updated_at"])

    def create_subscription_order_in_verkkokauppa(self) -> Order:
        """
        Create the webshop order with which the applicant confirms this paid application.

        :raises ApplicationSubscriptionOrderCreationError: The order could not be created.
        """
        if settings.MOCK_VERKKOKAUPPA_API_ENABLED:
            return create_mock_verkkokauppa_subscription_order(self.application)

        if not settings.VERKKOKAUPPA_SUBSCRIPTION_ORDERS_ENABLED:
            msg = "Subscription orders are not enabled in the webshop."
            raise ApplicationSubscriptionOrderCreationError(msg)

        invoicing_date = self._get_first_invoicing_date()
        order_params = get_verkkokauppa_subscription_order_params(self.application, invoicing_date=invoicing_date)

        try:
            return VerkkokauppaAPIClient.create_subscription_order(order_params=order_params)
        except CreateOrderError as error:
            sentry_msg = "Creating subscription order in Verkkokauppa failed"
            SentryLogger.log_exception(error, details=sentry_msg, application_id=self.application.pk)
            msg = "Could not create the subscription order in the webshop."
            raise ApplicationSubscriptionOrderCreationError(msg) from error

    def cancel_reservations_if_not_confirmed(self) -> None:
        """
        Cancel the future reservations of this paid application, if the applicant did not confirm it
        before the confirmation deadline of its round. Send an email to the applicant about the cancellation.
        Does nothing if the deadline has not passed, the application does not require confirmation,
        or its subscription is not cancelled.
        """
        application = self.application

        with transaction.atomic():
            # The applicant can start or finish the confirmation at the same time.
            locked_applications = Application.objects.select_for_update(of=("self",)).select_related(
                "application_round"
            )
            application.refresh_from_db(from_queryset=locked_applications)
            subscription = ApplicationSubscription.objects.select_for_update().filter(application=application).first()

            deadline = application.application_round.confirmation_deadline
            if deadline is None or deadline > utc_datetime():
                return

            # A draft subscription has a webshop order that the applicant can still pay.
            if subscription is not None and subscription.status != ApplicationSubscriptionStatus.CANCELLED:
                return

            if not application.requires_confirmation:
                return

            reservations = Reservation.objects.filter(
                reservation_series__allocated_time_slot__reservation_unit_option__application_section__application=application,
                begins_at__gt=local_datetime(),
                state__in=ReservationStateChoice.states_going_to_occur,
            )

            # Evaluate before the cancellations, since cancelled reservations no longer match the filters.
            section_pks_with_access_codes = reservations.requires_active_access_code().values(
                "reservation_series__allocated_time_slot__reservation_unit_option__application_section"
            )
            sections_with_access_codes = list(ApplicationSection.objects.filter(pk__in=section_pks_with_access_codes))
            reservations_to_cancel = list(reservations)

            if not reservations_to_cancel:
                return

            # Save each reservation separately, so that the cancellations are in the audit log.
            for reservation in reservations_to_cancel:
                reservation.state = ReservationStateChoice.CANCELLED
                reservation.cancel_reason = ReservationCancelReasonChoice.NOT_CONFIRMED
                reservation.save(update_fields=["state", "cancel_reason"])

        for section in sections_with_access_codes:
            # A failed reschedule must not stop the cancellations of the other applications.
            try:
                PindoraService.reschedule_access_code(section)
            except PindoraNotFoundError:
                pass
            except ExternalServiceError as error:
                SentryLogger.log_exception(
                    error,
                    details="Pindora: Failed to reschedule the access code of a cancelled unconfirmed application.",
                    application_section=section.pk,
                )

        EmailService.send_seasonal_booking_application_not_confirmed_email(application=application)

    def _get_first_invoicing_date(self) -> datetime.date:
        """The date of the last reservation in the first calendar month that has reservations."""
        reservations = Reservation.objects.filter(
            reservation_series__allocated_time_slot__reservation_unit_option__application_section__application=self.application,
            state__in=ReservationStateChoice.states_going_to_occur,
        )

        first_begins_at = reservations.order_by("begins_at").values_list("begins_at", flat=True).first()

        # Only an application with a paid reservation that is going to occur requires confirmation.
        if first_begins_at is None:
            msg = "An application that requires confirmation has a reservation that is going to occur."
            raise MissingValueError(msg)

        first_date = local_date_of(first_begins_at)
        reservations_in_first_month = reservations.filter(
            begins_at__year=first_date.year,
            begins_at__month=first_date.month,
        )
        last_begins_at = reservations_in_first_month.order_by("-begins_at").values_list("begins_at", flat=True).first()

        if last_begins_at is None:
            msg = "The first month of reservations has a reservation."
            raise MissingValueError(msg)

        return local_date_of(last_begins_at)
