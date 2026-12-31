from typing import TYPE_CHECKING

from graphene_django_extensions import DjangoNode

from tilavarauspalvelu.models import ReservationUnitOption
from tilavarauspalvelu.typing import AnyUser

from .filtersets import ReservationUnitOptionFilterSet
from .permissions import ReservationUnitOptionPermission

if TYPE_CHECKING:
    from django.db import models

    from tilavarauspalvelu.typing import GQLInfo


class ReservationUnitOptionNode(DjangoNode[ReservationUnitOption, AnyUser]):
    class Meta:
        model = ReservationUnitOption
        fields = [
            "pk",
            "preferred_order",
            "is_locked",
            "is_rejected",
            "reservation_unit",
            "application_section",
            "allocated_time_slots",
        ]
        filterset_class = ReservationUnitOptionFilterSet
        permission_classes = [ReservationUnitOptionPermission]
        restricted_fields = {
            "is_locked": lambda user: user.permissions.has_any_role(),
            "is_rejected": lambda user: user.permissions.has_any_role(),
        }

    @classmethod
    def filter_queryset(cls, queryset: models.QuerySet, info: GQLInfo) -> models.QuerySet:
        user = info.context.user

        if user.is_anonymous:
            return queryset.none()

        if user.permissions.has_any_role():
            return queryset

        return queryset.filter(application_section__application__user=user)
