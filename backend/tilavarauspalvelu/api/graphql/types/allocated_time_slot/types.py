from typing import TYPE_CHECKING, Any

from django.db import models
from graphene_django_extensions import DjangoNode
from lookup_property import L

from tilavarauspalvelu.enums import ApplicationStatusChoice, UserRoleChoice
from tilavarauspalvelu.models import AllocatedTimeSlot
from tilavarauspalvelu.typing import AnyUser

from .filtersets import AllocatedTimeSlotFilterSet
from .permissions import AllocatedTimeSlotPermission

if TYPE_CHECKING:
    from query_optimizer.optimizer import QueryOptimizer

    from tilavarauspalvelu.models.allocated_timeslot.queryset import AllocatedTimeSlotQuerySet
    from tilavarauspalvelu.typing import GQLInfo

__all__ = [
    "AllocatedTimeSlotNode",
]


class AllocatedTimeSlotNode(DjangoNode[AllocatedTimeSlot, AnyUser]):
    class Meta:
        model = AllocatedTimeSlot
        fields = [
            "pk",
            "day_of_the_week",
            "begin_time",
            "end_time",
            "reservation_unit_option",
            "reservation_series",
        ]
        filterset_class = AllocatedTimeSlotFilterSet
        permission_classes = [AllocatedTimeSlotPermission]

    @classmethod
    def pre_optimization_hook(cls, queryset: AllocatedTimeSlotQuerySet, optimizer: QueryOptimizer) -> models.QuerySet:  # type: ignore[override]
        # A join skips the manual optimizers of 'ApplicationNode', so load the units of the applications here.
        optimizer.manual_optimizers["application_units_for_permissions"] = cls._add_application_units_for_permissions  # type: ignore[assignment]
        return queryset

    @classmethod
    def _add_application_units_for_permissions(
        cls,
        queryset: AllocatedTimeSlotQuerySet,
        optimizer: QueryOptimizer,  # noqa: ARG003
        **kwargs: Any,
    ) -> models.QuerySet:
        return queryset.with_application_permissions()

    @classmethod
    def filter_queryset(cls, queryset: models.QuerySet, info: GQLInfo) -> models.QuerySet:
        user = info.context.user

        if user.is_anonymous or not user.is_active:
            return queryset.none()
        if user.is_superuser:
            return queryset

        # Handlers must see the allocations of other units that block their own reservation units.
        # Otherwise they can allocate the same space twice.
        if info.field_name == "affectingAllocatedTimeSlots" and user.permissions.has_any_role():
            return queryset

        roles = UserRoleChoice.can_view_applications()
        if user.permissions.has_general_role(role_choices=roles):
            return queryset

        unit_ids = user.permissions.unit_ids_where_has_role(role_choices=roles)
        unit_group_ids = user.permissions.unit_group_ids_where_has_role(role_choices=roles)

        # Staff see the allocations of the application sections that 'ApplicationSectionNode.filter_queryset' shows.
        return (
            queryset
            .alias(application_status=L("reservation_unit_option__application_section__application__status"))
            .filter(
                models.Q(
                    reservation_unit_option__application_section__application__user=user,
                    application_status=ApplicationStatusChoice.RESULTS_SENT,
                )
                | models.Q(
                    reservation_unit_option__application_section__reservation_unit_options__reservation_unit__unit__in=unit_ids,
                )
                | models.Q(
                    reservation_unit_option__application_section__reservation_unit_options__reservation_unit__unit__unit_groups__in=unit_group_ids,
                )
            )
            .distinct()
        )
