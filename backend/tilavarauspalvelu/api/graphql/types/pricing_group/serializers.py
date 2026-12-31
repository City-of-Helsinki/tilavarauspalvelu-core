import datetime
from typing import TYPE_CHECKING, Any

from graphene_django_extensions import NestingModelSerializer
from graphene_django_extensions.converters import convert_serializer_fields_to_not_required
from rest_framework import serializers
from rest_framework.exceptions import ValidationError

from tilavarauspalvelu.api.graphql.types.price_component.serializers import (
    PriceComponentInputSerializer,
    build_price_component_inputs,
)
from tilavarauspalvelu.models import PriceOption, PricingGroup
from tilavarauspalvelu.services.pricing.changes import preview_price_component_changes, save_price_component_batch
from tilavarauspalvelu.typing import error_codes
from utils.date_utils import datetime_difference

if TYPE_CHECKING:
    from tilavarauspalvelu.models import UnitGroup
    from tilavarauspalvelu.services.pricing.changes import PricePreview

__all__ = [
    "PricingGroupComponentsSerializer",
    "PricingGroupCreateSerializer",
    "PricingGroupPricePreviewSerializer",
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

    instance: PricingGroup

    class Meta:
        model = PricingGroup
        fields = [
            "pk",
            "name",
        ]

    def validate(self, data: dict[str, Any]) -> dict[str, Any]:
        self.instance.validators.validate_can_be_renamed()
        return data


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


# The same input as a component of the batch mutation, where a changed component can leave out fields.
# The GraphQL input type is shared with the mutation, because it is named after this class.
PriceComponentUpdateInputSerializer = convert_serializer_fields_to_not_required(
    PriceComponentInputSerializer,
    lookup_field=None,
    top_level=False,
)


class PricingGroupPricePreviewSerializer(serializers.Serializer):
    """
    Calculate the price lines that a reservation would get from a pricing group with a batch of unsaved changes.
    The components and the deleted components are the same as in the batch mutation of the components.
    The resolver loads the pricing group to check the permission before the input, so it is the instance.
    """

    instance: PricingGroup

    pricing_group = serializers.IntegerField()
    components = PriceComponentUpdateInputSerializer(many=True, required=False)
    deleted_components = serializers.ListField(child=serializers.IntegerField(), required=False)
    price_option = serializers.PrimaryKeyRelatedField(
        queryset=PriceOption.objects.all(),
        required=False,
        allow_null=True,
    )
    begins_at = serializers.DateTimeField()
    ends_at = serializers.DateTimeField()

    def validate(self, data: dict[str, Any]) -> dict[str, Any]:
        # The price calculation loops once for each day.
        interval = datetime_difference(start_datetime=data["begins_at"], end_datetime=data["ends_at"])
        if interval > datetime.timedelta(days=366):
            msg = "Reservation price can be calculated for at most 366 days."
            raise ValidationError(msg, code=error_codes.RESERVATION_PRICE_INTERVAL_TOO_LONG)

        return data

    def preview(self) -> PricePreview:
        component_data: list[dict[str, Any]] = self.validated_data.get("components", [])
        component_inputs = build_price_component_inputs(component_data)
        deleted_component_pks: list[int] = self.validated_data.get("deleted_components", [])
        price_option: PriceOption | None = self.validated_data.get("price_option")

        return preview_price_component_changes(
            pricing_group=self.instance,
            component_inputs=component_inputs,
            deleted_component_pks=deleted_component_pks,
            price_option=price_option,
            begin=self.validated_data["begins_at"],
            end=self.validated_data["ends_at"],
        )
