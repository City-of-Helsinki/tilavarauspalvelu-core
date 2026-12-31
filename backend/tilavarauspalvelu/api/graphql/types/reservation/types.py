from typing import TYPE_CHECKING, Any

import graphene
from django.conf import settings
from django.db import models
from django.db.models import OuterRef
from graphene_django_extensions import DjangoNode
from lookup_property import L
from query_optimizer import AnnotatedField, MultiField
from query_optimizer.optimizer import QueryOptimizer
from rest_framework.reverse import reverse
from whenever import Instant, TimeDelta

from tilavarauspalvelu.api.graphql.types.reservation_price_line.types import ReservationPriceLineNode
from tilavarauspalvelu.api.graphql.types.user.types import UserNode
from tilavarauspalvelu.enums import (
    AccessType,
    ReservationCancelReasonChoice,
    ReservationStateChoice,
    ReservationTypeChoice,
    ReserveeType,
)
from tilavarauspalvelu.integrations.keyless_entry import PindoraService
from tilavarauspalvelu.models import Reservation, ReservationUnit, User
from tilavarauspalvelu.typing import AnyUser
from utils.db import SubqueryArray
from utils.utils import ical_hmac_signature

from .filtersets import ReservationFilterSet
from .permissions import ReservationPermission

if TYPE_CHECKING:
    import datetime

    from tilavarauspalvelu.models import ReservationPriceLine
    from tilavarauspalvelu.models.reservation.queryset import ReservationQuerySet
    from tilavarauspalvelu.typing import GQLInfo, PindoraReservationInfoData

__all__ = [
    "ReservationNode",
]


class PindoraReservationInfoType(graphene.ObjectType):
    access_code = graphene.String(required=True)
    access_code_generated_at = graphene.DateTime(required=True)
    access_code_is_active = graphene.Boolean(required=True)

    access_code_keypad_url = graphene.String(required=True)
    access_code_phone_number = graphene.String(required=True)
    access_code_sms_number = graphene.String(required=True)
    access_code_sms_message = graphene.String(required=True)

    access_code_begins_at = graphene.DateTime(required=True)
    access_code_ends_at = graphene.DateTime(required=True)


def private_field_check(user: AnyUser, reservation: Reservation) -> bool | None:
    result = user.permissions.can_view_reservation(reservation)
    return True if result else None


def staff_field_check(user: AnyUser, reservation: Reservation) -> bool | None:
    result = user.permissions.can_view_reservation(reservation, reserver_needs_role=True)
    return True if result else None


class ReservationNode(DjangoNode[Reservation, AnyUser]):
    reservee_name = AnnotatedField(
        graphene.String,
        expression=L("reservee_name"),
    )

    is_blocked = AnnotatedField(
        graphene.Boolean,
        expression=models.Q(type=ReservationTypeChoice.BLOCKED.value),
        required=True,
    )
    is_handled = AnnotatedField(
        graphene.Boolean,
        expression=models.Q(handled_at__isnull=False),
        required=False,
    )
    access_code_should_be_active = AnnotatedField(
        graphene.Boolean,
        expression=L("access_code_should_be_active"),
        required=False,
    )
    is_access_code_is_active_correct = AnnotatedField(
        graphene.Boolean,
        expression=L("is_access_code_is_active_correct"),
        required=False,
    )

    calendar_url = graphene.String()
    draft_expires_at = graphene.DateTime()

    affected_reservation_units = AnnotatedField(
        graphene.List(graphene.Int, required=True),
        description="Which reservation units' reserveability is affected by this reservation?",
        expression=(
            SubqueryArray(
                queryset=ReservationUnit.objects.filter(reservations=OuterRef("id")).affected_reservation_unit_ids,
                agg_field="ids",
                distinct=True,
            )
        ),
    )

    pindora_info = MultiField(
        PindoraReservationInfoType,
        fields=["access_type", "ext_uuid", "state", "ends_at"],
        description=(
            "Info fetched from Pindora API. Cached per reservation for 30s. "
            "Please don't use this when filtering multiple reservations, queries to Pindora are not optimized."
        ),
    )

    #
    # These fields are defined "unnecessarily" since they can be null due to permission checks.
    #
    name = graphene.String()
    description = graphene.String()
    num_persons = graphene.Int()
    state = graphene.Field(graphene.Enum.from_enum(ReservationStateChoice))
    type = graphene.Field(graphene.Enum.from_enum(ReservationTypeChoice))
    handling_details = graphene.String()
    working_memo = graphene.String()
    #
    cancel_reason = graphene.Field(graphene.Enum.from_enum(ReservationCancelReasonChoice))
    cancel_details = graphene.String()
    #
    handled_at = graphene.DateTime()
    created_at = graphene.DateTime()
    #
    total_price = AnnotatedField(graphene.Decimal, expression=L("total_price"), required=False)
    total_price_without_overrides = AnnotatedField(
        graphene.Decimal,
        expression=L("total_price_without_overrides"),
        required=False,
    )
    total_price_net = AnnotatedField(graphene.Decimal, expression=L("total_price_net"), required=False)
    #
    access_type = graphene.Field(graphene.Enum.from_enum(AccessType))
    access_code_generated_at = graphene.DateTime()
    access_code_is_active = graphene.Boolean(required=False)
    #
    applying_for_free_of_charge = graphene.Boolean(required=False)
    free_of_charge_reason = graphene.String()
    #
    reservee_identifier = graphene.String()
    reservee_first_name = graphene.String()
    reservee_last_name = graphene.String()
    reservee_email = graphene.String()
    reservee_phone = graphene.String()
    reservee_address_zip = graphene.String()
    reservee_organisation_name = graphene.String()
    reservee_type = graphene.Field(graphene.Enum.from_enum(ReserveeType))
    #
    user = graphene.Field(UserNode)
    price_lines = graphene.List(graphene.NonNull(ReservationPriceLineNode))

    class Meta:
        model = Reservation
        fields = [
            #
            "pk",
            "ext_uuid",
            "name",
            "description",
            "num_persons",
            "state",
            "type",
            "municipality",
            "cancel_details",
            "handling_details",
            "working_memo",
            #
            "begins_at",
            "ends_at",
            "buffer_time_before",
            "buffer_time_after",
            "handled_at",
            "created_at",
            #
            "total_price",
            "total_price_without_overrides",
            "total_price_net",
            "price_lines",
            "price_option",
            #
            "access_type",
            "access_code_generated_at",
            "access_code_is_active",
            "access_code_should_be_active",
            "is_access_code_is_active_correct",
            "pindora_info",
            #
            "applying_for_free_of_charge",
            "free_of_charge_reason",
            #
            "reservee_identifier",
            "reservee_name",
            "reservee_first_name",
            "reservee_last_name",
            "reservee_email",
            "reservee_phone",
            "reservee_address_zip",
            "reservee_organisation_name",
            "reservee_type",
            #
            "reservation_unit",
            "user",
            "reservation_series",
            "deny_reason",
            "cancel_reason",
            "purpose",
            "age_group",
            #
            "is_blocked",
            "is_handled",
            "payment_order",
            "calendar_url",
        ]
        restricted_fields = {
            field: (
                staff_field_check
                if field
                in {
                    # STAFF FIELDS
                    "handling_details",
                    "working_memo",
                    "handled_at",
                }
                # FIELDS ARE PRIVATE BY DEFAULT
                else private_field_check
            )
            for field in fields
            if field
            not in {
                # PUBLIC FIELDS
                "pk",
                "state",
                "begins_at",
                "ends_at",
                "buffer_time_before",
                "buffer_time_after",
                "reservation_unit",
                "is_blocked",
            }
        }
        max_complexity = 39
        filterset_class = ReservationFilterSet
        permission_classes = [ReservationPermission]

    @classmethod
    def pre_optimization_hook(cls, queryset: ReservationQuerySet, optimizer: QueryOptimizer) -> models.QuerySet:  # type: ignore[override]
        # The optimizer passes the default queryset of the model, which has the custom queryset methods.
        optimizer.manual_optimizers["units_for_permissions"] = cls._add_units_for_permissions  # type: ignore[assignment]

        # A join skips the manual optimizers of 'ApplicationNode', so load the units of the applications here.
        optimizer.manual_optimizers["application_units_for_permissions"] = cls._add_application_units_for_permissions  # type: ignore[assignment]

        # Add user id for permission checks
        user_optimizer = optimizer.get_or_set_child_optimizer(
            "user",
            QueryOptimizer(
                User,
                info=optimizer.info,
                name="user",
                parent=optimizer,
            ),
        )
        user_optimizer.only_fields.append("id")
        return queryset

    @classmethod
    def _add_application_units_for_permissions(
        cls,
        queryset: ReservationQuerySet,
        optimizer: QueryOptimizer,  # noqa: ARG003
        **kwargs: Any,
    ) -> models.QuerySet:
        return queryset.with_application_permissions()

    @classmethod
    def _add_units_for_permissions(
        cls,
        queryset: ReservationQuerySet,
        optimizer: QueryOptimizer,  # noqa: ARG003
        **kwargs: Any,
    ) -> models.QuerySet:
        return queryset.with_permissions()

    def resolve_price_lines(root: Reservation, info: GQLInfo) -> models.QuerySet[ReservationPriceLine]:
        return root.price_lines.all()

    def resolve_calendar_url(root: Reservation, info: GQLInfo) -> str:
        scheme = info.context.scheme
        host = info.context.get_host()
        calendar_url = reverse("reservation_calendar", kwargs={"pk": root.pk})
        signature = ical_hmac_signature(f"reservation-{root.pk}")
        return f"{scheme}://{host}{calendar_url}?hash={signature}"

    def resolve_pindora_info(root: Reservation, info: GQLInfo) -> PindoraReservationInfoData | None:
        # No Pindora info if access type is not 'ACCESS_CODE'
        if root.access_type != AccessType.ACCESS_CODE:
            return None

        # No need to show Pindora info after 24 hours have passed since it ended
        cutoff = Instant(root.ends_at) + TimeDelta(hours=24)
        if Instant.now() > cutoff:
            return None

        has_perms = info.context.user.permissions.can_view_reservation(root, reserver_needs_role=True)

        # Don't allow reserver to view Pindora info without view permissions if the reservation is not confirmed
        if not has_perms and root.state != ReservationStateChoice.CONFIRMED:
            return None

        if root.reservation_series is not None and root.reservation_series.allocated_time_slot is not None:
            section = root.reservation_series.allocated_time_slot.reservation_unit_option.application_section
            application_round = section.application.application_round

            # Don't show Pindora info without permissions if the application round results haven't been sent yet
            if not has_perms and application_round.sent_at is None:
                return None

        try:
            response = PindoraService.get_access_code(obj=root)
        except Exception:  # noqa: BLE001
            return None

        # Don't allow reserver to view Pindora info without permissions if the access code is not active
        if not has_perms and not response.access_code_is_active:
            return None

        return response

    def resolve_draft_expires_at(root: Reservation, info: GQLInfo) -> datetime.datetime | None:
        if root.state != ReservationStateChoice.CREATED or root.created_at is None:
            return None

        expires_at = Instant(root.created_at) + TimeDelta(minutes=settings.PRUNE_RESERVATIONS_OLDER_THAN_MINUTES)
        return expires_at.to_stdlib()
