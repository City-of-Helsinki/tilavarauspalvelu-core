import dataclasses
from typing import TYPE_CHECKING

from rest_framework.exceptions import ValidationError

from tilavarauspalvelu.typing import error_codes

if TYPE_CHECKING:
    from tilavarauspalvelu.models import UnitGroup


__all__ = [
    "UnitGroupValidator",
]


@dataclasses.dataclass(slots=True, frozen=True)
class UnitGroupValidator:
    unit_group: UnitGroup

    def validate_used_for_pricing(self) -> None:
        if not self.unit_group.is_used_for_pricing:
            msg = "Unit group is not used for pricing."
            raise ValidationError(msg, code=error_codes.UNIT_GROUP_NOT_USED_FOR_PRICING)
