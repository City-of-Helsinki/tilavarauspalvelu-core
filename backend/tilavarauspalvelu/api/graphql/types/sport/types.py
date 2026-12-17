from typing import TYPE_CHECKING

from graphene_django_extensions import DjangoNode

from tilavarauspalvelu.models import Sport
from tilavarauspalvelu.typing import AnyUser

from .filtersets import SportFilterSet
from .permissions import SportPermission

if TYPE_CHECKING:
    from django.db import models

    from tilavarauspalvelu.typing import GQLInfo

__all__ = [
    "SportAllNode",
    "SportNode",
]


class SportNode(DjangoNode[Sport, AnyUser]):
    class Meta:
        model = Sport
        fields = [
            "pk",
            "rank",
            "name",
        ]
        filterset_class = SportFilterSet
        permission_classes = [SportPermission]


class SportAllNode(DjangoNode[Sport, AnyUser]):
    """Options for dropdowns. Archived sports are hidden here, but relations to them still show them."""

    class Meta:
        model = Sport
        fields = [
            "pk",
            "rank",
            "name",
        ]
        filterset_class = SportFilterSet
        permission_classes = [SportPermission]
        skip_registry = True

    @classmethod
    def get_queryset(cls, queryset: models.QuerySet, info: GQLInfo) -> models.QuerySet:
        # The optimizer runs 'filter_queryset' only for the registered node of the model, so filter here.
        queryset = super().get_queryset(queryset, info)
        return queryset.filter(is_archived=False)
