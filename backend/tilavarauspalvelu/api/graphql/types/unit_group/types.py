from typing import TYPE_CHECKING

from graphene_django_extensions import DjangoNode

from tilavarauspalvelu.models import UnitGroup
from tilavarauspalvelu.typing import AnyUser

from .filtersets import UnitGroupFilterSet
from .permissions import UnitGroupPermission

if TYPE_CHECKING:
    from django.db import models

    from tilavarauspalvelu.typing import GQLInfo

__all__ = [
    "UnitGroupAllNode",
    "UnitGroupNode",
]


class UnitGroupNode(DjangoNode[UnitGroup, AnyUser]):
    class Meta:
        model = UnitGroup
        fields = [
            "pk",
            "name",
            "units",
        ]
        permission_classes = [UnitGroupPermission]
        filterset_class = UnitGroupFilterSet

    @classmethod
    def filter_queryset(cls, queryset: models.QuerySet, info: GQLInfo) -> models.QuerySet:
        # Always hide UnitGroups that don't have any units.
        # They are not useful for the frontend, as UnitGroups are set to units outside of the GraphQL API.
        return queryset.exclude(units__isnull=True).distinct()


class UnitGroupAllNode(DjangoNode[UnitGroup, AnyUser]):
    """Options for dropdowns. Archived unit groups are hidden here, but relations to them still show them."""

    class Meta:
        model = UnitGroup
        fields = [
            "pk",
            "name",
        ]
        filterset_class = UnitGroupFilterSet
        permission_classes = [UnitGroupPermission]
        skip_registry = True

    @classmethod
    def get_queryset(cls, queryset: models.QuerySet, info: GQLInfo) -> models.QuerySet:
        # The optimizer runs 'filter_queryset' only for the registered node of the model, so filter here.
        queryset = super().get_queryset(queryset, info)
        return queryset.filter(is_archived=False)
