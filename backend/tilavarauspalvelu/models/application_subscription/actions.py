import dataclasses
from functools import partial
from typing import TYPE_CHECKING

from django.conf import settings
from django.db import transaction

from tilavarauspalvelu.enums import ApplicationSubscriptionStatus
from tilavarauspalvelu.exceptions import (
    ApplicationDoesNotRequireConfirmationError,
    ApplicationSubscriptionCancelledError,
    ApplicationSubscriptionOrderCancellationError,
)
from tilavarauspalvelu.integrations.email.main import EmailService
from tilavarauspalvelu.integrations.sentry import SentryLogger
from tilavarauspalvelu.models import ApplicationSubscription
from utils.date_utils import local_datetime

if TYPE_CHECKING:
    import uuid


__all__ = [
    "ApplicationSubscriptionActions",
]


@dataclasses.dataclass(slots=True, frozen=True)
class ApplicationSubscriptionActions:
    application_subscription: ApplicationSubscription

    def confirm(self, *, subscription_id: uuid.UUID) -> None:
        """
        Mark the application of this subscription as confirmed, and send the confirmation email to the applicant.
        Does nothing if the subscription is already confirmed.
        Logs an error if it was confirmed with another subscription ID.

        :raises ApplicationSubscriptionCancelledError: The subscription is cancelled.
        :raises ApplicationDoesNotRequireConfirmationError: The application does not require confirmation.
        """
        subscription = self.application_subscription

        with transaction.atomic():
            # The webshop can call the webhook again while the first call is still running.
            locked_subscriptions = ApplicationSubscription.objects.select_for_update()
            subscription.refresh_from_db(from_queryset=locked_subscriptions)

            details = {
                "application_subscription": subscription.pk,
                "application": subscription.application_id,
                "remote_id": str(subscription.remote_id),
                "subscription_id": str(subscription_id),
            }

            if subscription.status == ApplicationSubscriptionStatus.CONFIRMED:
                # A second subscription for the same application can bill the applicant twice.
                if subscription.subscription_id != subscription_id:
                    msg = "Verkkokauppa: Another subscription was created for a confirmed application subscription."
                    details["confirmed_subscription_id"] = str(subscription.subscription_id)
                    SentryLogger.log_message(msg, details=details, level="error")
                return

            if subscription.status == ApplicationSubscriptionStatus.CANCELLED:
                msg = "Verkkokauppa: Subscription was created for a cancelled application subscription."
                SentryLogger.log_message(msg, details=details, level="error")
                raise ApplicationSubscriptionCancelledError(msg)

            application = subscription.application
            if not application.requires_confirmation:
                msg = "Verkkokauppa: Subscription was created for an application that does not require confirmation."
                SentryLogger.log_message(msg, details=details, level="error")
                raise ApplicationDoesNotRequireConfirmationError(msg)

            subscription.status = ApplicationSubscriptionStatus.CONFIRMED
            subscription.subscription_id = subscription_id
            subscription.confirmed_at = local_datetime()
            subscription.save(update_fields=["status", "subscription_id", "confirmed_at"])

            send_email = partial(
                EmailService.send_seasonal_booking_application_confirmed_email, application=application
            )
            transaction.on_commit(send_email)

    def cancel(self) -> None:
        """
        Cancel the webshop order of this draft subscription, and mark the subscription as cancelled.
        Does nothing if the subscription is not a draft.

        :raises ApplicationSubscriptionOrderCancellationError: The order could not be cancelled.
        """
        subscription = self.application_subscription

        with transaction.atomic():
            # The webshop can confirm the subscription while it is cancelled.
            locked_subscriptions = ApplicationSubscription.objects.select_for_update()
            subscription.refresh_from_db(from_queryset=locked_subscriptions)

            if subscription.status != ApplicationSubscriptionStatus.DRAFT:
                return

            # Only the mock webshop creates subscription orders, so there is no real order to cancel yet.
            if not settings.MOCK_VERKKOKAUPPA_API_ENABLED:
                msg = "Application subscription orders can be cancelled only with the mock webshop."
                raise ApplicationSubscriptionOrderCancellationError(msg)

            subscription.status = ApplicationSubscriptionStatus.CANCELLED
            subscription.save(update_fields=["status"])
