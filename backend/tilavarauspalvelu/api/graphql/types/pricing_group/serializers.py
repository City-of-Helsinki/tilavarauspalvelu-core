from typing import TYPE_CHECKING, Any

from graphene_django_extensions import NestingModelSerializer
from rest_framework import serializers

from tilavarauspalvelu.api.graphql.types.price_component.serializers import (
    PriceComponentInputSerializer,
    build_price_component_inputs,
)
from tilavarauspalvelu.models import PricingGroup
from tilavarauspalvelu.services.pricing.changes import save_price_component_batch

if TYPE_CHECKING:
    from tilavarauspalvelu.models import UnitGroup

__all__ = [
    "PricingGroupComponentsSerializer",
    "PricingGroupCreateSerializer",
    "PricingGroupUpdateSerializer",
]


class PricingGroupCreateSerializer(NestingModelSerializer[PricingGroup]):
    """Create a shared pricing group. Its components are added with a batch of changes."""

    class Meta:
        model = PricingGroup
        fields = [
            "pk",
            "name",
            "unit_group",
        ]
        extra_kwargs = {
            "unit_group": {"required": True, "allow_null": False},
        }

    def validate_unit_group(self, unit_group: UnitGroup) -> UnitGroup:
        unit_group.validators.validate_used_for_pricing()
        return unit_group


class PricingGroupUpdateSerializer(NestingModelSerializer[PricingGroup]):
    """The unit group of a pricing group cannot change."""

    class Meta:
        model = PricingGroup
        fields = [
            "pk",
            "name",
        ]


class PricingGroupComponentsSerializer(NestingModelSerializer[PricingGroup]):
    """Change the components of a pricing group as one batch."""

    instance: PricingGroup

    components = PriceComponentInputSerializer(many=True, required=False)
    deleted_components = serializers.ListField(
        child=serializers.IntegerField(),
        required=False,
        write_only=True,
    )

    class Meta:
        model = PricingGroup
        fields = [
            "pk",
            "components",
            "deleted_components",
        ]

    def update(self, instance: PricingGroup, validated_data: dict[str, Any]) -> PricingGroup:
        component_data: list[dict[str, Any]] = validated_data.pop("components", [])
        deleted_component_pks: list[int] = validated_data.pop("deleted_components", [])
        component_inputs = build_price_component_inputs(component_data)

        save_price_component_batch(
            pricing_group=instance,
            component_inputs=component_inputs,
            deleted_component_pks=deleted_component_pks,
        )
        return instance
