from typing import TYPE_CHECKING, Any

from graphene_django_extensions import DjangoNode

from tilavarauspalvelu.models import RejectedOccurrence
from tilavarauspalvelu.typing import AnyUser

from .filtersets import RejectedOccurrenceFilterSet
from .permissions import RejectedOccurrencePermission

if TYPE_CHECKING:
    from django.db import models
    from query_optimizer.optimizer import QueryOptimizer

    from tilavarauspalvelu.models.rejected_occurrence.queryset import RejectedOccurrenceQuerySet


class RejectedOccurrenceNode(DjangoNode[RejectedOccurrence, AnyUser]):
    class Meta:
        model = RejectedOccurrence
        fields = [
            "pk",
            "begin_datetime",
            "end_datetime",
            "rejection_reason",
            "created_at",
            "reservation_series",
        ]
        filterset_class = RejectedOccurrenceFilterSet
        permission_classes = [RejectedOccurrencePermission]

    @classmethod
    def pre_optimization_hook(cls, queryset: RejectedOccurrenceQuerySet, optimizer: QueryOptimizer) -> models.QuerySet:  # type: ignore[override]
        # A join skips the manual optimizers of 'ApplicationNode', so load the units of the applications here.
        optimizer.manual_optimizers["application_units_for_permissions"] = cls._add_application_units_for_permissions  # type: ignore[assignment]
        return queryset

    @classmethod
    def _add_application_units_for_permissions(
        cls,
        queryset: RejectedOccurrenceQuerySet,
        optimizer: QueryOptimizer,  # noqa: ARG003
        **kwargs: Any,
    ) -> models.QuerySet:
        return queryset.with_application_permissions()
