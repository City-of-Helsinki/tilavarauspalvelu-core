from typing import TYPE_CHECKING

import graphene
from graphene_django_extensions import DjangoNode
from lookup_property import L
from query_optimizer import AnnotatedField

from tilavarauspalvelu.models import TaxLevel
from tilavarauspalvelu.typing import AnyUser

from .filtersets import TaxLevelFilterSet
from .permissions import TaxLevelPermission

if TYPE_CHECKING:
    from django.db import models

    from tilavarauspalvelu.typing import GQLInfo

__all__ = [
    "TaxLevelAllNode",
    "TaxLevelNode",
]


class TaxLevelNode(DjangoNode[TaxLevel, AnyUser]):
    current_percentage = AnnotatedField(graphene.Decimal, expression=L("current_percentage"))

    class Meta:
        model = TaxLevel
        fields = [
            "pk",
            "name",
            "current_percentage",
        ]
        filterset_class = TaxLevelFilterSet
        permission_classes = [TaxLevelPermission]


class TaxLevelAllNode(DjangoNode[TaxLevel, AnyUser]):
    """Options for dropdowns. Archived tax levels are hidden here, but relations to them still show them."""

    current_percentage = AnnotatedField(graphene.Decimal, expression=L("current_percentage"))

    class Meta:
        model = TaxLevel
        fields = [
            "pk",
            "name",
            "current_percentage",
        ]
        filterset_class = TaxLevelFilterSet
        permission_classes = [TaxLevelPermission]
        skip_registry = True

    @classmethod
    def get_queryset(cls, queryset: models.QuerySet, info: GQLInfo) -> models.QuerySet:
        # The optimizer runs 'filter_queryset' only for the registered node of the model, so filter here.
        queryset = super().get_queryset(queryset, info)
        return queryset.filter(is_archived=False)
