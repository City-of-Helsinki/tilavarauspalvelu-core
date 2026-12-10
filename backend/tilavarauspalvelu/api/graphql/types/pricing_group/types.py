from typing import TYPE_CHECKING

import graphene
from django.db import models
from graphene_django_extensions import DjangoNode
from query_optimizer import ManuallyOptimizedField

from tilavarauspalvelu.api.graphql.types.reservation_price_line.types import ReservationPriceType
from tilavarauspalvelu.models import PricingGroup, ReservationUnitPricingGroup
from tilavarauspalvelu.typing import AnyUser

from .filtersets import PricingGroupFilterSet
from .permissions import PricingGroupPermission

if TYPE_CHECKING:
    from query_optimizer.optimizer import QueryOptimizer

    from tilavarauspalvelu.services.pricing.changes import PricePreview, PricePreviewError
    from tilavarauspalvelu.services.pricing.price_lines import PriceLines
    from tilavarauspalvelu.typing import GQLInfo

__all__ = [
    "PricePreviewErrorType",
    "PricingGroupNode",
    "PricingGroupPricePreviewType",
]


class PricingGroupNode(DjangoNode[PricingGroup, AnyUser]):
    is_in_use = ManuallyOptimizedField(
        graphene.Boolean,
        required=True,
        description="Whether a reservation unit uses the pricing group today or from a future date.",
    )

    class Meta:
        model = PricingGroup
        fields = [
            "pk",
            "name",
            "unit_group",
            "components",
            "reservation_unit_pricing_groups",
            "is_in_use",
        ]
        permission_classes = [PricingGroupPermission]
        filterset_class = PricingGroupFilterSet

    @staticmethod
    def optimize_is_in_use(queryset: models.QuerySet, optimizer: QueryOptimizer) -> models.QuerySet:
        active_and_future_rows = ReservationUnitPricingGroup.objects.exclude_past().filter(
            pricing_group=models.OuterRef("pk"),
        )
        optimizer.annotations["is_in_use"] = models.Exists(active_and_future_rows)
        return queryset

    def resolve_is_in_use(root: PricingGroup, info: GQLInfo) -> bool:
        return root.is_in_use


class PricePreviewErrorType(graphene.ObjectType):
    code = graphene.String(required=True)
    message = graphene.String(required=True)
    begin = graphene.Date(description="The first date of the error, if the error is about dates.")
    end = graphene.Date(description="The end date of the error. Exclusive. Null means no end.")

    def resolve_code(root: PricePreviewError, info: GQLInfo) -> str:
        return root.code.value


class PricingGroupPricePreviewType(graphene.ObjectType):
    price = graphene.Field(
        ReservationPriceType,
        description=(
            "Null if the price cannot be calculated. "
            "The payment type is always null, because the preview has no reservation unit."
        ),
    )
    errors = graphene.List(graphene.NonNull(PricePreviewErrorType), required=True)

    def resolve_price(root: PricePreview, info: GQLInfo) -> PriceLines | None:
        return root.price_lines

    def resolve_errors(root: PricePreview, info: GQLInfo) -> list[PricePreviewError]:
        return root.errors
