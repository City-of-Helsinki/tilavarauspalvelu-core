from typing import TYPE_CHECKING

from graphene_django_extensions import DjangoNode

from tilavarauspalvelu.models import ReservationPurpose
from tilavarauspalvelu.typing import AnyUser

from .filtersets import ReservationPurposeFilterSet
from .permissions import ReservationPurposePermission

if TYPE_CHECKING:
    from django.db import models

    from tilavarauspalvelu.typing import GQLInfo

__all__ = [
    "ReservationPurposeAllNode",
    "ReservationPurposeNode",
]


class ReservationPurposeNode(DjangoNode[ReservationPurpose, AnyUser]):
    class Meta:
        model = ReservationPurpose
        fields = [
            "pk",
            "rank",
            "name",
        ]
        filterset_class = ReservationPurposeFilterSet
        permission_classes = [ReservationPurposePermission]


class ReservationPurposeAllNode(DjangoNode[ReservationPurpose, AnyUser]):
    """Options for dropdowns. Archived reservation purposes are hidden here, but relations to them still show them."""

    class Meta:
        model = ReservationPurpose
        fields = [
            "pk",
            "rank",
            "name",
        ]
        filterset_class = ReservationPurposeFilterSet
        permission_classes = [ReservationPurposePermission]
        skip_registry = True

    @classmethod
    def get_queryset(cls, queryset: models.QuerySet, info: GQLInfo) -> models.QuerySet:
        # The optimizer runs 'filter_queryset' only for the registered node of the model, so filter here.
        queryset = super().get_queryset(queryset, info)
        return queryset.filter(is_archived=False)
