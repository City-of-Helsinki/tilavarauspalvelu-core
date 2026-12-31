import dataclasses
from typing import TYPE_CHECKING

from django.conf import settings
from django.core.exceptions import ValidationError

from tilavarauspalvelu.enums import ApplicationStatusChoice, ApplicationSubscriptionStatus
from tilavarauspalvelu.typing import error_codes
from utils.date_utils import utc_datetime

if TYPE_CHECKING:
    from tilavarauspalvelu.models import Application


__all__ = [
    "ApplicationValidator",
]


@dataclasses.dataclass(slots=True, frozen=True)
class ApplicationValidator:
    application: Application

    @classmethod
    def validate_not_too_many_sections(cls, section_count: int) -> None:
        if section_count > settings.MAXIMUM_SECTIONS_PER_APPLICATION:
            msg = (
                f"Cannot create more than {settings.MAXIMUM_SECTIONS_PER_APPLICATION} "
                f"application sections in one application"
            )
            raise ValidationError(msg, code=error_codes.APPLICATION_SECTIONS_MAXIMUM_EXCEEDED)

    def validate_can_be_confirmed(self) -> None:
        if self.application.status != ApplicationStatusChoice.RESULTS_SENT:
            msg = "The results of the application have not been sent"
            raise ValidationError(msg, code=error_codes.APPLICATION_RESULTS_NOT_SENT)

        if not self.application.requires_confirmation:
            msg = "Application does not require confirmation"
            raise ValidationError(msg, code=error_codes.APPLICATION_DOES_NOT_REQUIRE_CONFIRMATION)

        if hasattr(self.application, "subscription"):
            subscription_status = self.application.subscription.status

            if subscription_status == ApplicationSubscriptionStatus.CONFIRMED:
                msg = "Application has already been confirmed"
                raise ValidationError(msg, code=error_codes.APPLICATION_ALREADY_CONFIRMED)

            if subscription_status == ApplicationSubscriptionStatus.CANCELLED:
                msg = "The confirmation of the application has been cancelled"
                raise ValidationError(msg, code=error_codes.APPLICATION_SUBSCRIPTION_CANCELLED)

        confirmation_deadline = self.application.application_round.confirmation_deadline

        # Staff can remove the deadline in the admin after the results are sent.
        if confirmation_deadline is None:
            msg = "Application round has no confirmation deadline"
            raise ValidationError(msg, code=error_codes.APPLICATION_ROUND_CONFIRMATION_DEADLINE_MISSING)

        if confirmation_deadline <= utc_datetime():
            msg = "Application can no longer be confirmed since its confirmation deadline has passed"
            raise ValidationError(msg, code=error_codes.APPLICATION_CONFIRMATION_DEADLINE_PASSED)
