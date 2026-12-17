from typing import TYPE_CHECKING

from graphene_django_extensions import DjangoNode
from graphene_django_extensions.permissions import AllowAuthenticated

from tilavarauspalvelu.models import ReservationDenyReason
from tilavarauspalvelu.typing import AnyUser

from .filtersets import ReservationDenyReasonFilterSet

if TYPE_CHECKING:
    from django.db import models

    from tilavarauspalvelu.typing import GQLInfo

__all__ = [
    "ReservationDenyReasonAllNode",
    "ReservationDenyReasonNode",
]


class ReservationDenyReasonNode(DjangoNode[ReservationDenyReason, AnyUser]):
    class Meta:
        model = ReservationDenyReason
        fields = [
            "pk",
            "reason",
        ]
        filterset_class = ReservationDenyReasonFilterSet
        permission_classes = [AllowAuthenticated]


class ReservationDenyReasonAllNode(DjangoNode[ReservationDenyReason, AnyUser]):
    """Options for dropdowns. Archived deny reasons are hidden here, but relations to them still show them."""

    class Meta:
        model = ReservationDenyReason
        fields = [
            "pk",
            "rank",
            "reason",
        ]
        filterset_class = ReservationDenyReasonFilterSet
        permission_classes = [AllowAuthenticated]
        skip_registry = True

    @classmethod
    def get_queryset(cls, queryset: models.QuerySet, info: GQLInfo) -> models.QuerySet:
        # The optimizer runs 'filter_queryset' only for the registered node of the model, so filter here.
        queryset = super().get_queryset(queryset, info)
        return queryset.filter(is_archived=False)
