from typing import TYPE_CHECKING

from graphene_django_extensions import DjangoNode

from tilavarauspalvelu.models import SalesItem
from tilavarauspalvelu.typing import AnyUser

from .filtersets import SalesItemFilterSet
from .permissions import SalesItemPermission

if TYPE_CHECKING:
    from django.db import models

    from tilavarauspalvelu.typing import GQLInfo

__all__ = [
    "SalesItemAllNode",
    "SalesItemNode",
]


class SalesItemNode(DjangoNode[SalesItem, AnyUser]):
    class Meta:
        model = SalesItem
        fields = [
            "pk",
            "name",
            "tax_level",
        ]
        filterset_class = SalesItemFilterSet
        permission_classes = [SalesItemPermission]


class SalesItemAllNode(DjangoNode[SalesItem, AnyUser]):
    """Options for dropdowns. Archived sales items are hidden here, but relations to them still show them."""

    class Meta:
        model = SalesItem
        fields = [
            "pk",
            "name",
            "tax_level",
        ]
        filterset_class = SalesItemFilterSet
        permission_classes = [SalesItemPermission]
        skip_registry = True

    @classmethod
    def get_queryset(cls, queryset: models.QuerySet, info: GQLInfo) -> models.QuerySet:
        # The optimizer runs 'filter_queryset' only for the registered node of the model, so filter here.
        queryset = super().get_queryset(queryset, info)
        return queryset.filter(is_archived=False)
