import datetime
from typing import TYPE_CHECKING, Any

import graphene
from graphene_django_extensions import DjangoNode
from lookup_property import L
from query_optimizer import AnnotatedField, ManuallyOptimizedField, MultiField
from query_optimizer.optimizer import QueryOptimizer

from tilavarauspalvelu.api.graphql.types.price_option.types import PriceOptionNode
from tilavarauspalvelu.enums import AccessType, AccessTypeWithMultivalued, Weekday
from tilavarauspalvelu.integrations.keyless_entry import PindoraService
from tilavarauspalvelu.models import (
    AllocatedTimeSlot,
    ApplicationSection,
    PriceOption,
    ReservationSeries,
    ReservationUnit,
    ReservationUnitOption,
    Unit,
    UnitGroup,
    User,
)
from tilavarauspalvelu.typing import AnyUser
from utils.date_utils import local_date

from .filtersets import ReservationSeriesFilterSet
from .permissions import ReservationSeriesPermission

if TYPE_CHECKING:
    from django.db import models

    from tilavarauspalvelu.models.reservation_series.queryset import ReservationSeriesQuerySet
    from tilavarauspalvelu.typing import GQLInfo, PindoraSeriesInfoData

__all__ = [
    "ReservationSeriesNode",
]


class PindoraSeriesValidityInfoType(graphene.ObjectType):
    reservation_id = graphene.Int(required=True)
    reservation_series_id = graphene.Int(required=True)
    access_code_begins_at = graphene.DateTime(required=True)
    access_code_ends_at = graphene.DateTime(required=True)


class PindoraSeriesInfoType(graphene.ObjectType):
    access_code = graphene.String(required=True)
    access_code_generated_at = graphene.DateTime(required=True)
    access_code_is_active = graphene.Boolean(required=True)

    access_code_keypad_url = graphene.String(required=True)
    access_code_phone_number = graphene.String(required=True)
    access_code_sms_number = graphene.String(required=True)
    access_code_sms_message = graphene.String(required=True)

    access_code_validity = graphene.List(graphene.NonNull(PindoraSeriesValidityInfoType), required=True)


class ReservationSeriesNode(DjangoNode[ReservationSeries, AnyUser]):
    access_type = AnnotatedField(
        graphene.Enum.from_enum(AccessTypeWithMultivalued),
        expression=L("access_type"),
        required=True,
    )
    used_access_types = AnnotatedField(
        graphene.List(graphene.Enum.from_enum(AccessType)),
        expression=L("used_access_types"),
        required=True,
    )
    should_have_active_access_code = AnnotatedField(
        graphene.Boolean,
        expression=L("should_have_active_access_code"),
        required=True,
    )
    is_access_code_is_active_correct = AnnotatedField(
        graphene.Boolean,
        expression=L("is_access_code_is_active_correct"),
        required=True,
    )
    weekdays = graphene.Field(
        graphene.List(graphene.Enum.from_enum(Weekday)),
        required=True,
    )

    total_price = AnnotatedField(
        graphene.Decimal,
        expression=L("total_price"),
        description="Sum of the total prices of the reservations in the series that are going to occur.",
    )
    price_option = ManuallyOptimizedField(
        PriceOptionNode,
        description="Price option of the application section that the series was made for.",
    )

    pindora_info = MultiField(
        PindoraSeriesInfoType,
        fields=["ext_uuid", "end_date"],
        description=(
            "Info fetched from Pindora API. Cached per reservation for 30s. "
            "Please don't use this when filtering multiple series, queries to Pindora are not optimized."
        ),
    )

    class Meta:
        model = ReservationSeries
        fields = [
            "pk",
            "ext_uuid",
            "user",
            "age_group",
            "name",
            "description",
            "reservation_unit",
            "begin_time",
            "end_time",
            "begin_date",
            "end_date",
            "recurrence_in_days",
            "weekdays",
            "created_at",
            "reservations",
            "rejected_occurrences",
            "allocated_time_slot",
            "should_have_active_access_code",
            "access_type",
            "pindora_info",
            "total_price",
            "price_option",
        ]
        restricted_fields = {
            "name": lambda user, series: user.permissions.can_view_reservation_series(series),
            "description": lambda user, series: user.permissions.can_view_reservation_series(series),
            "user": lambda user, series: user.permissions.can_view_reservation_series(series),
            "allocated_time_slot": lambda user, series: user.permissions.can_view_reservation_series(series),
            "should_have_active_access_code": lambda user, series: user.permissions.can_view_reservation_series(series),
            "pindora_info": lambda user, series: user.permissions.can_view_reservation_series(series),
            "total_price": lambda user, series: user.permissions.can_view_reservation_series(series),
            "price_option": lambda user, series: user.permissions.can_view_reservation_series(series),
        }
        filterset_class = ReservationSeriesFilterSet
        permission_classes = [ReservationSeriesPermission]

    @classmethod
    def filter_queryset(cls, queryset: models.QuerySet, info: GQLInfo) -> models.QuerySet:
        user = info.context.user

        if user.is_anonymous:
            return queryset.none()
        if not user.permissions.has_any_role():
            return queryset.filter(user=user)
        return queryset

    @classmethod
    def pre_optimization_hook(cls, queryset: models.QuerySet, optimizer: QueryOptimizer) -> models.QuerySet:
        # A join skips the manual optimizers of 'ApplicationNode', so load the units of the applications here.
        optimizer.manual_optimizers["application_units_for_permissions"] = cls._add_application_units_for_permissions  # type: ignore[assignment]

        # The permission checks read the user, and the unit of the reservation unit with its unit groups.
        optimizer.only_fields.append("user")
        user_optimizer = optimizer.get_or_set_child_optimizer(
            name="user",
            optimizer=QueryOptimizer(User, optimizer.info, name="user", parent=optimizer),
        )
        user_optimizer.only_fields.append("id")

        optimizer.only_fields.append("reservation_unit")
        reservation_unit_optimizer = optimizer.get_or_set_child_optimizer(
            name="reservation_unit",
            optimizer=QueryOptimizer(ReservationUnit, optimizer.info, name="reservation_unit", parent=optimizer),
        )

        reservation_unit_optimizer.only_fields.append("unit")
        unit_optimizer = reservation_unit_optimizer.get_or_set_child_optimizer(
            name="unit",
            optimizer=QueryOptimizer(Unit, optimizer.info, name="unit", parent=reservation_unit_optimizer),
        )
        unit_optimizer.only_fields.append("id")

        unit_groups_optimizer = unit_optimizer.get_or_set_child_optimizer(
            name="unit_groups",
            optimizer=QueryOptimizer(UnitGroup, optimizer.info, name="unit_groups", parent=unit_optimizer),
            set_as="prefetch_related",
        )
        unit_groups_optimizer.only_fields.append("id")

        # 'AllocatedTimeSlotNode' matches a prefetched series to its allocation with this column.
        optimizer.only_fields.append("allocated_time_slot")
        return queryset

    @classmethod
    def _add_application_units_for_permissions(
        cls,
        queryset: ReservationSeriesQuerySet,
        optimizer: QueryOptimizer,  # noqa: ARG003
        **kwargs: Any,
    ) -> models.QuerySet:
        return queryset.with_application_permissions()

    @staticmethod
    def optimize_price_option(queryset: models.QuerySet, optimizer: QueryOptimizer) -> models.QuerySet:
        optimizer.only_fields.append("allocated_time_slot")
        allocation_optimizer = optimizer.get_or_set_child_optimizer(
            name="allocated_time_slot",
            optimizer=QueryOptimizer(
                AllocatedTimeSlot,
                optimizer.info,
                name="allocated_time_slot",
                parent=optimizer,
            ),
        )

        allocation_optimizer.only_fields.append("reservation_unit_option")
        option_optimizer = allocation_optimizer.get_or_set_child_optimizer(
            name="reservation_unit_option",
            optimizer=QueryOptimizer(
                ReservationUnitOption,
                optimizer.info,
                name="reservation_unit_option",
                parent=allocation_optimizer,
            ),
        )

        option_optimizer.only_fields.append("application_section")
        section_optimizer = option_optimizer.get_or_set_child_optimizer(
            name="application_section",
            optimizer=QueryOptimizer(
                ApplicationSection,
                optimizer.info,
                name="application_section",
                parent=option_optimizer,
            ),
        )

        section_optimizer.only_fields.append("price_option")
        price_option_optimizer = section_optimizer.get_or_set_child_optimizer(
            name="price_option",
            optimizer=QueryOptimizer(
                PriceOption,
                optimizer.info,
                name="price_option",
                parent=section_optimizer,
            ),
        )

        # The field returns a whole price option node, so load every column.
        price_option_optimizer.only_fields.extend(field.attname for field in PriceOption._meta.concrete_fields)
        return queryset

    def resolve_price_option(root: ReservationSeries, info: GQLInfo) -> PriceOption | None:
        if root.allocated_time_slot is None:
            return None
        return root.allocated_time_slot.reservation_unit_option.application_section.price_option

    def resolve_pindora_info(root: ReservationSeries, info: GQLInfo) -> PindoraSeriesInfoData | None:
        # Not using access codes
        if not root.should_have_active_access_code:
            return None

        # No need to show Pindora info after 24 hours have passed since the series has ended
        today = local_date()
        cutoff = root.end_date + datetime.timedelta(hours=24)
        if today > cutoff:
            return None

        has_perms = info.context.user.permissions.can_view_reservation_series(root, reserver_needs_role=True)

        if root.allocated_time_slot is not None:
            section = root.allocated_time_slot.reservation_unit_option.application_section
            application_round = section.application.application_round

            # Don't show Pindora info without permissions if the application round results haven't been sent yet
            if not has_perms and application_round.sent_at is None:
                return None

        try:
            response = PindoraService.get_access_code(obj=root)
        except Exception:  # noqa: BLE001
            return None

        # Don't allow reserver to view Pindora info without view permissions if the access code is not active
        if not has_perms and not response.access_code_is_active:
            return None

        return response
