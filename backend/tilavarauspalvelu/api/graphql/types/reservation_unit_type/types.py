from typing import TYPE_CHECKING

from graphene_django_extensions import DjangoNode

from tilavarauspalvelu.models import ReservationUnitType
from tilavarauspalvelu.typing import AnyUser

from .filtersets import ReservationUnitTypeFilterSet
from .permissions import ReservationUnitTypePermission

if TYPE_CHECKING:
    from django.db import models

    from tilavarauspalvelu.typing import GQLInfo

__all__ = [
    "ReservationUnitTypeAllNode",
    "ReservationUnitTypeNode",
]


class ReservationUnitTypeNode(DjangoNode[ReservationUnitType, AnyUser]):
    class Meta:
        model = ReservationUnitType
        fields = [
            "pk",
            "name",
            "rank",
        ]
        filterset_class = ReservationUnitTypeFilterSet
        permission_classes = [ReservationUnitTypePermission]


class ReservationUnitTypeAllNode(DjangoNode[ReservationUnitType, AnyUser]):
    """Options for dropdowns, without archived reservation unit types."""

    class Meta:
        model = ReservationUnitType
        fields = [
            "pk",
            "rank",
            "name",
        ]
        filterset_class = ReservationUnitTypeFilterSet
        permission_classes = [ReservationUnitTypePermission]
        skip_registry = True

    @classmethod
    def get_queryset(cls, queryset: models.QuerySet, info: GQLInfo) -> models.QuerySet:
        queryset = super().get_queryset(queryset, info)
        return queryset.filter(is_archived=False)
