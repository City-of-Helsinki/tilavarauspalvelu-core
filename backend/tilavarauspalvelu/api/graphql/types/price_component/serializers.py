from typing import Any

from graphene_django_extensions import NestingModelSerializer
from rest_framework.exceptions import ValidationError

from tilavarauspalvelu.enums import PriceComponentKind
from tilavarauspalvelu.models import PriceComponent
from tilavarauspalvelu.services.pricing.changes import NewPriceComponentInput, PriceComponentUpdateInput, Unset
from tilavarauspalvelu.typing import error_codes

__all__ = [
    "PriceComponentInputSerializer",
    "build_price_component_inputs",
]


class PriceComponentInputSerializer(NestingModelSerializer[PriceComponent]):
    """
    One component in a batch of changes. A component with a `pk` updates a saved component.
    Its fields that are left out keep their saved values. A component without a `pk` is new.
    """

    class Meta:
        model = PriceComponent
        fields = [
            "pk",
            "kind",
            "valid_from",
            "valid_until",
            "price_option",
            "amount",
            "price_unit",
            "can_apply_for_discount",
            "is_adjustable",
            "min_total_duration",
            "max_total_duration",
            "material_price_description",
            "tax_level",
            "sales_item",
        ]

    def validate(self, data: dict[str, Any]) -> dict[str, Any]:
        if data.get("pk") is not None:
            return data

        missing_fields = [field for field in ("valid_from", "amount", "price_unit", "tax_level") if field not in data]
        if missing_fields:
            msg = f"New price component is missing required fields: {', '.join(missing_fields)}."
            raise ValidationError(msg, code=error_codes.REQUIRED_FIELD_MISSING)
        return data


def build_price_component_inputs(
    component_data: list[dict[str, Any]],
) -> list[NewPriceComponentInput | PriceComponentUpdateInput]:
    """
    Make the inputs of the pricing service from the validated data of `PriceComponentInputSerializer`.
    A left-out field of a changed component is `Unset`. A left-out field of a new component gets its default.
    """
    component_inputs: list[NewPriceComponentInput | PriceComponentUpdateInput] = []
    for data in component_data:
        pk: int | None = data.get("pk")
        component_input: NewPriceComponentInput | PriceComponentUpdateInput
        if pk is None:
            component_input = NewPriceComponentInput(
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
        else:
            component_input = PriceComponentUpdateInput(
                pk=pk,
                kind=data.get("kind", Unset.UNSET),
                valid_from=data.get("valid_from", Unset.UNSET),
                valid_until=data.get("valid_until", Unset.UNSET),
                price_option=data.get("price_option", Unset.UNSET),
                amount=data.get("amount", Unset.UNSET),
                price_unit=data.get("price_unit", Unset.UNSET),
                can_apply_for_discount=data.get("can_apply_for_discount", Unset.UNSET),
                is_adjustable=data.get("is_adjustable", Unset.UNSET),
                min_total_duration=data.get("min_total_duration", Unset.UNSET),
                max_total_duration=data.get("max_total_duration", Unset.UNSET),
                material_price_description_fi=data.get("material_price_description_fi", Unset.UNSET),
                material_price_description_en=data.get("material_price_description_en", Unset.UNSET),
                material_price_description_sv=data.get("material_price_description_sv", Unset.UNSET),
                tax_level=data.get("tax_level", Unset.UNSET),
                sales_item=data.get("sales_item", Unset.UNSET),
            )

        component_inputs.append(component_input)

    return component_inputs
