from typing import Any

from graphene_django_extensions import NestingModelSerializer
from rest_framework.exceptions import ValidationError

from tilavarauspalvelu.enums import ApplicationRoundStatusChoice
from tilavarauspalvelu.models import ReservationUnitOption
from tilavarauspalvelu.typing import error_codes


class ReservationUnitOptionApplicantSerializer(NestingModelSerializer[ReservationUnitOption]):
    class Meta:
        model = ReservationUnitOption
        fields = [
            "pk",
            "preferred_order",
            "reservation_unit",
        ]


class ReservationUnitOptionHandlerSerializer(NestingModelSerializer[ReservationUnitOption]):
    instance: ReservationUnitOption

    class Meta:
        model = ReservationUnitOption
        fields = [
            "pk",
            "is_rejected",
            "is_locked",
        ]

    def validate_is_rejected(self, value: bool) -> bool:  # noqa: FBT001
        if value and self.instance.allocated_time_slots.exists():
            msg = "Cannot reject a reservation unit option with allocations"
            raise ValidationError(msg)
        return value

    def validate(self, data: dict[str, Any]) -> dict[str, Any]:
        application_round = self.instance.application_section.application.application_round
        if application_round.status != ApplicationRoundStatusChoice.IN_ALLOCATION:
            msg = "Application round is not in allocation status."
            raise ValidationError(msg, code=error_codes.APPLICATION_ROUND_NOT_IN_ALLOCATION)

        return data
