from typing import TYPE_CHECKING, Any

from graphene_django_extensions import NestingModelSerializer
from rest_framework import serializers
from rest_framework.exceptions import ValidationError

from tilavarauspalvelu.api.graphql.types.price_component.serializers import PriceComponentInputSerializer
from tilavarauspalvelu.enums import PriceComponentKind
from tilavarauspalvelu.models import PriceComponent, PricingGroup
from tilavarauspalvelu.services.pricing.changes import save_price_component_changes
from tilavarauspalvelu.typing import error_codes

if TYPE_CHECKING:
    from tilavarauspalvelu.models import UnitGroup

__all__ = [
    "PricingGroupComponentsSerializer",
    "PricingGroupCreateSerializer",
    "PricingGroupUpdateSerializer",
    "build_price_components",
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

        components = build_price_components(pricing_group=instance, component_data=component_data)

        save_price_component_changes(
            pricing_group=instance,
            components=components,
            deleted_component_pks=deleted_component_pks,
        )
        return instance


def build_price_components(
    *,
    pricing_group: PricingGroup,
    component_data: list[dict[str, Any]],
) -> list[PriceComponent]:
    """
    Make the unsaved components of a batch of changes from the validated input.

    :raises ValidationError: If a component with a pk does not belong to the pricing group.
    """
    saved_component_queryset = PriceComponent.objects.filter(pricing_group=pricing_group)
    saved_components = {component.pk: component for component in saved_component_queryset}

    components: list[PriceComponent] = []
    for data in component_data:
        pk: int | None = data.get("pk")
        saved_component = saved_components.get(pk) if pk is not None else None

        # The input validation checks the required fields only for a component without a pk.
        if pk is not None and saved_component is None:
            msg = f"Price component {pk} does not belong to this pricing group."
            raise ValidationError(msg, code=error_codes.PRICE_COMPONENT_NOT_IN_PRICING_GROUP)

        # A field that is left out of an update keeps its saved value.
        if saved_component is not None:
            component = PriceComponent(
                pk=saved_component.pk,
                pricing_group=pricing_group,
                kind=data.get("kind", saved_component.kind),
                valid_from=data.get("valid_from", saved_component.valid_from),
                valid_until=data.get("valid_until", saved_component.valid_until),
                price_option=data.get("price_option", saved_component.price_option),
                amount=data.get("amount", saved_component.amount),
                price_unit=data.get("price_unit", saved_component.price_unit),
                can_apply_for_discount=data.get("can_apply_for_discount", saved_component.can_apply_for_discount),
                is_adjustable=data.get("is_adjustable", saved_component.is_adjustable),
                min_total_duration=data.get("min_total_duration", saved_component.min_total_duration),
                max_total_duration=data.get("max_total_duration", saved_component.max_total_duration),
                material_price_description_fi=data.get(
                    "material_price_description_fi",
                    saved_component.material_price_description_fi,
                ),
                material_price_description_en=data.get(
                    "material_price_description_en",
                    saved_component.material_price_description_en,
                ),
                material_price_description_sv=data.get(
                    "material_price_description_sv",
                    saved_component.material_price_description_sv,
                ),
                tax_level=data.get("tax_level", saved_component.tax_level),
                sales_item=data.get("sales_item", saved_component.sales_item),
            )

        else:
            component = PriceComponent(
                pk=pk,
                pricing_group=pricing_group,
                kind=data.get("kind", PriceComponentKind.BASE),
                valid_from=data["valid_from"],
                valid_until=data.get("valid_until"),
                price_option=data.get("price_option"),
                amount=data["amount"],
                price_unit=data["price_unit"],
                can_apply_for_discount=data.get("can_apply_for_discount", False),
                is_adjustable=data.get("is_adjustable", True),
                min_total_duration=data.get("min_total_duration"),
                max_total_duration=data.get("max_total_duration"),
                material_price_description_fi=data.get("material_price_description_fi", ""),
                material_price_description_en=data.get("material_price_description_en", ""),
                material_price_description_sv=data.get("material_price_description_sv", ""),
                tax_level=data["tax_level"],
                sales_item=data.get("sales_item"),
            )

        components.append(component)

    return components
