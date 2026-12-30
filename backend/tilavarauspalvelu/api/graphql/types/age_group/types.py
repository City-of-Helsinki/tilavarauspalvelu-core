from typing import TYPE_CHECKING

from graphene_django_extensions import DjangoNode

from tilavarauspalvelu.models import AgeGroup
from tilavarauspalvelu.typing import AnyUser

from .permissions import AgeGroupPermission

if TYPE_CHECKING:
    from django.db import models

    from tilavarauspalvelu.typing import GQLInfo

__all__ = [
    "AgeGroupAllNode",
    "AgeGroupNode",
]


class AgeGroupNode(DjangoNode[AgeGroup, AnyUser]):
    class Meta:
        model = AgeGroup
        fields = [
            "pk",
            "minimum",
            "maximum",
        ]
        permission_classes = [AgeGroupPermission]


class AgeGroupAllNode(DjangoNode[AgeGroup, AnyUser]):
    """Options for dropdowns, without archived age groups."""

    class Meta:
        model = AgeGroup
        fields = [
            "pk",
            "minimum",
            "maximum",
        ]
        permission_classes = [AgeGroupPermission]
        skip_registry = True

    @classmethod
    def get_queryset(cls, queryset: models.QuerySet, info: GQLInfo) -> models.QuerySet:
        queryset = super().get_queryset(queryset, info)
        return queryset.filter(is_archived=False)
