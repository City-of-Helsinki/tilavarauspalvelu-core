import dataclasses
from typing import TYPE_CHECKING

from rest_framework.exceptions import ValidationError

from tilavarauspalvelu.enums import ApplicationRoundStatusChoice
from tilavarauspalvelu.typing import error_codes
from utils.date_utils import utc_datetime

if TYPE_CHECKING:
    from tilavarauspalvelu.models import ApplicationRound


__all__ = [
    "ApplicationRoundValidator",
]


@dataclasses.dataclass(slots=True, frozen=True)
class ApplicationRoundValidator:
    application_round: ApplicationRound

    def validate_open_for_applications(self) -> None:
        begin = self.application_round.application_period_begins_at
        end = self.application_round.application_period_ends_at
        now = utc_datetime()

        if begin < now <= end:
            return

        msg = "Application round is not open for applications"
        raise ValidationError(msg)

    def validate_in_allocation(self) -> None:
        if self.application_round.status == ApplicationRoundStatusChoice.IN_ALLOCATION:
            return

        msg = "Application round is not in allocation status."
        raise ValidationError(msg, code=error_codes.APPLICATION_ROUND_NOT_IN_ALLOCATION)
