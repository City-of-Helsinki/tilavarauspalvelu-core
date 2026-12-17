from typing import TYPE_CHECKING

from graphene_django_extensions import DjangoNode

from tilavarauspalvelu.models import ReservationUnitCancellationRule
from tilavarauspalvelu.typing import AnyUser

from .filtersets import ReservationUnitCancellationRuleFilterSet
from .permissions import ReservationUnitCancellationRulePermission

if TYPE_CHECKING:
    from django.db import models

    from tilavarauspalvelu.typing import GQLInfo

__all__ = [
    "ReservationUnitCancellationRuleAllNode",
    "ReservationUnitCancellationRuleNode",
]


class ReservationUnitCancellationRuleNode(DjangoNode[ReservationUnitCancellationRule, AnyUser]):
    class Meta:
        model = ReservationUnitCancellationRule
        fields = [
            "pk",
            "name",
            "can_be_cancelled_time_before",
        ]
        filterset_class = ReservationUnitCancellationRuleFilterSet
        permission_classes = [ReservationUnitCancellationRulePermission]


class ReservationUnitCancellationRuleAllNode(DjangoNode[ReservationUnitCancellationRule, AnyUser]):
    """Options for dropdowns. Archived cancellation rules are hidden here, but relations to them still show them."""

    class Meta:
        model = ReservationUnitCancellationRule
        fields = [
            "pk",
            "name",
        ]
        filterset_class = ReservationUnitCancellationRuleFilterSet
        permission_classes = [ReservationUnitCancellationRulePermission]
        skip_registry = True

    @classmethod
    def get_queryset(cls, queryset: models.QuerySet, info: GQLInfo) -> models.QuerySet:
        # The optimizer runs 'filter_queryset' only for the registered node of the model, so filter here.
        queryset = super().get_queryset(queryset, info)
        return queryset.filter(is_archived=False)
