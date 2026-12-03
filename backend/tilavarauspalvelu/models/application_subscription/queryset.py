from __future__ import annotations

from typing import TypeVar

from tilavarauspalvelu.models import ApplicationSubscription
from tilavarauspalvelu.models._base import ModelManager, ModelQuerySet

__all__ = [
    "ApplicationSubscriptionManager",
    "ApplicationSubscriptionQuerySet",
]


_TModel_co = TypeVar("_TModel_co", bound=ApplicationSubscription, covariant=True, default=ApplicationSubscription)
_TRow_co = TypeVar("_TRow_co", covariant=True, default=ApplicationSubscription)


class ApplicationSubscriptionQuerySet(ModelQuerySet[_TModel_co, _TRow_co]): ...


class ApplicationSubscriptionManager(ModelManager[ApplicationSubscription, ApplicationSubscriptionQuerySet]): ...
