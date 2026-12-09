from typing import TypeVar

from tilavarauspalvelu.enums import ApplicationSubscriptionStatus
from tilavarauspalvelu.exceptions import ApplicationSubscriptionOrderCancellationError
from tilavarauspalvelu.integrations.sentry import SentryLogger
from tilavarauspalvelu.models import ApplicationSubscription
from tilavarauspalvelu.models._base import ModelManager, ModelQuerySet
from utils.date_utils import utc_datetime

__all__ = [
    "ApplicationSubscriptionManager",
    "ApplicationSubscriptionQuerySet",
]


_TModel_co = TypeVar("_TModel_co", bound=ApplicationSubscription, covariant=True, default=ApplicationSubscription)
_TRow_co = TypeVar("_TRow_co", covariant=True, default=ApplicationSubscription)


class ApplicationSubscriptionQuerySet(ModelQuerySet[_TModel_co, _TRow_co]): ...


class ApplicationSubscriptionManager(ModelManager[ApplicationSubscription, ApplicationSubscriptionQuerySet]):
    def cancel_drafts_after_confirmation_deadline(self) -> None:
        """Cancel the draft subscriptions whose application round's confirmation deadline has passed."""
        subscriptions = self.filter(
            status=ApplicationSubscriptionStatus.DRAFT,
            application__application_round__confirmation_deadline__lte=utc_datetime(),
        )

        for subscription in subscriptions:
            # The subscription stays a draft, so the next run tries again.
            try:
                subscription.actions.cancel()
            except ApplicationSubscriptionOrderCancellationError as error:
                SentryLogger.log_exception(
                    error,
                    details="Failed to cancel an application subscription after the confirmation deadline.",
                    application_subscription=subscription.pk,
                )
