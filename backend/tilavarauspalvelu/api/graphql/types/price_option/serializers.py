from typing import TYPE_CHECKING, Any

from graphene_django_extensions import NestingModelSerializer
from rest_framework.exceptions import ErrorDetail, ValidationError

from tilavarauspalvelu.models import PriceOption
from tilavarauspalvelu.services.pricing.application_round_options import check_price_option_change_keeps_round_options

if TYPE_CHECKING:
    from tilavarauspalvelu.models import UnitGroup

__all__ = [
    "PriceOptionCreateSerializer",
    "PriceOptionUpdateSerializer",
]


class PriceOptionCreateSerializer(NestingModelSerializer[PriceOption]):
    class Meta:
        model = PriceOption
        fields = [
            "pk",
            "name",
            "description",
            "is_sports_event",
            "unit_group",
        ]

    def validate_unit_group(self, unit_group: UnitGroup) -> UnitGroup:
        unit_group.validators.validate_used_for_pricing()
        return unit_group


class PriceOptionUpdateSerializer(NestingModelSerializer[PriceOption]):
    """The unit group of a price option cannot change."""

    instance: PriceOption

    class Meta:
        model = PriceOption
        fields = [
            "pk",
            "name",
            "description",
            "is_active",
            "is_sports_event",
        ]

    def validate(self, data: dict[str, Any]) -> dict[str, Any]:
        is_active = data.get("is_active", self.instance.is_active)
        is_sports_event = data.get("is_sports_event", self.instance.is_sports_event)
        if is_active == self.instance.is_active and is_sports_event == self.instance.is_sports_event:
            return data

        changed_option = PriceOption(
            pk=self.instance.pk,
            name=data.get("name", self.instance.name),
            unit_group_id=self.instance.unit_group_id,
            is_active=is_active,
            is_sports_event=is_sports_event,
        )
        errors = check_price_option_change_keeps_round_options(changed_option)
        if errors:
            details = [ErrorDetail(error.message, code=error.code) for error in errors]
            raise ValidationError(details)

        return data
