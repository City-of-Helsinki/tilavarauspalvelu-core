from __future__ import annotations

import dataclasses
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from tilavarauspalvelu.models import ApplicationSubscription


__all__ = [
    "ApplicationSubscriptionValidator",
]


@dataclasses.dataclass(slots=True, frozen=True)
class ApplicationSubscriptionValidator:
    application_subscription: ApplicationSubscription
