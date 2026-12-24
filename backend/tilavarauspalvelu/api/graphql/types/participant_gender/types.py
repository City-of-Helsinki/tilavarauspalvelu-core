from typing import TYPE_CHECKING

from graphene_django_extensions import DjangoNode

from tilavarauspalvelu.models import ParticipantGender
from tilavarauspalvelu.typing import AnyUser

from .filtersets import ParticipantGenderFilterSet
from .permissions import ParticipantGenderPermission

if TYPE_CHECKING:
    from django.db import models

    from tilavarauspalvelu.typing import GQLInfo

__all__ = [
    "ParticipantGenderAllNode",
    "ParticipantGenderNode",
]


class ParticipantGenderNode(DjangoNode[ParticipantGender, AnyUser]):
    class Meta:
        model = ParticipantGender
        fields = [
            "pk",
            "rank",
            "name",
        ]
        filterset_class = ParticipantGenderFilterSet
        permission_classes = [ParticipantGenderPermission]


class ParticipantGenderAllNode(DjangoNode[ParticipantGender, AnyUser]):
    """Options for dropdowns, without archived participant genders."""

    class Meta:
        model = ParticipantGender
        fields = [
            "pk",
            "rank",
            "name",
        ]
        filterset_class = ParticipantGenderFilterSet
        permission_classes = [ParticipantGenderPermission]
        skip_registry = True

    @classmethod
    def get_queryset(cls, queryset: models.QuerySet, info: GQLInfo) -> models.QuerySet:
        queryset = super().get_queryset(queryset, info)
        return queryset.filter(is_archived=False)
