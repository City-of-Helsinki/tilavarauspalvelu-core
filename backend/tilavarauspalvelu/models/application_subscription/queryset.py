from contextlib import suppress
from typing import TypeVar

from tilavarauspalvelu.enums import ApplicationSubscriptionStatus
from tilavarauspalvelu.integrations.verkkokauppa.order.exceptions import CancelOrderError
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
        ).select_related("application__user")

        for subscription in subscriptions:
            # The cancellation logs the error. The next run tries again.
            with suppress(CancelOrderError):
                subscription.actions.cancel()
