from __future__ import annotations

import dataclasses
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .model import ApplicationSubscription

__all__ = [
    "ApplicationSubscriptionActions",
]


@dataclasses.dataclass(slots=True, frozen=True)
class ApplicationSubscriptionActions:
    application_subscription: ApplicationSubscription
