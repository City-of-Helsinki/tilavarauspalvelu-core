from typing import TYPE_CHECKING

import graphene
from graphene_django_extensions import DjangoNode

from tilavarauspalvelu.models import TermsOfUse
from tilavarauspalvelu.typing import AnyUser

from .filtersets import TermsOfUseFilterSet
from .permissions import TermsOfUsePermission

if TYPE_CHECKING:
    from django.db import models

    from tilavarauspalvelu.typing import GQLInfo

__all__ = [
    "TermsOfUseAllNode",
    "TermsOfUseNode",
]


class TermsOfUseNode(DjangoNode[TermsOfUse, AnyUser]):
    pk = graphene.String()

    class Meta:
        model = TermsOfUse
        fields = [
            "pk",
            "name",
            "text",
            "terms_type",
        ]
        filterset_class = TermsOfUseFilterSet
        permission_classes = [TermsOfUsePermission]


class TermsOfUseAllNode(DjangoNode[TermsOfUse, AnyUser]):
    """Options for dropdowns. Archived terms of use are hidden here, but relations to them still show them."""

    pk = graphene.String()

    class Meta:
        model = TermsOfUse
        fields = [
            "pk",
            "name",
            "terms_type",
        ]
        filterset_class = TermsOfUseFilterSet
        permission_classes = [TermsOfUsePermission]
        skip_registry = True

    @classmethod
    def get_queryset(cls, queryset: models.QuerySet, info: GQLInfo) -> models.QuerySet:
        # The optimizer runs 'filter_queryset' only for the registered node of the model, so filter here.
        queryset = super().get_queryset(queryset, info)
        return queryset.filter(is_archived=False)
