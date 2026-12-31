from typing import TYPE_CHECKING, Any

import graphene
from django.db.models import F, Q
from graphene_django_extensions import DjangoNode
from lookup_property import L
from query_optimizer import AnnotatedField
from query_optimizer.optimizer import QueryOptimizer

from tilavarauspalvelu.api.graphql.types.application_section.types import ApplicationSectionNode
from tilavarauspalvelu.api.graphql.types.user.types import ApplicantNode
from tilavarauspalvelu.enums import ApplicationStatusChoice, ApplicationSubscriptionStatus, UserRoleChoice
from tilavarauspalvelu.models import Application, ApplicationRound, User
from tilavarauspalvelu.typing import AnyUser

from .filtersets import ApplicationFilterSet
from .permissions import ApplicationPermission

if TYPE_CHECKING:
    from django.db import models

    from tilavarauspalvelu.models.application.queryset import ApplicationQuerySet
    from tilavarauspalvelu.typing import GQLInfo

__all__ = [
    "ApplicationNode",
]


def _can_view_application_price(user: AnyUser, application: Application) -> bool | None:
    # Before the results are sent, the price would show the allocation result to the applicant.
    if user.pk == application.user_id and application.application_round.sent_at is not None:
        return True

    # The staff check below loads the units of the application, so skip it for users without roles.
    if not user.permissions.has_any_role():
        return None

    if user.permissions.can_view_application(application, reserver_needs_role=True):
        return True

    return None


class ApplicationNode(DjangoNode[Application, AnyUser]):
    status = AnnotatedField(graphene.Enum.from_enum(ApplicationStatusChoice), expression=L("status"), required=True)
    total_price = AnnotatedField(
        graphene.Decimal,
        expression=L("total_price"),
        description=(
            "Sum of the prices of the application's reservations that are going to occur. "
            "Null for the applicant until the results of the application round are sent."
        ),
    )
    requires_confirmation = AnnotatedField(
        graphene.Boolean,
        expression=L("requires_confirmation"),
        description=(
            "Whether the applicant must confirm the application by the confirmation deadline of the application round. "
            "Null for the applicant until the results of the application round are sent."
        ),
    )
    subscription_status = AnnotatedField(
        graphene.Enum.from_enum(ApplicationSubscriptionStatus),
        expression=F("subscription__status"),
        description=(
            "Status of the webshop subscription with which the applicant confirms a paid application. "
            "Null if the applicant has not started the confirmation. "
            "Null for the applicant until the results of the application round are sent."
        ),
    )
    subscription_confirmed_at = AnnotatedField(
        graphene.DateTime,
        expression=F("subscription__confirmed_at"),
        description=(
            "When the applicant confirmed the paid application. "
            "Null for the applicant until the results of the application round are sent."
        ),
    )

    application_sections = ApplicationSectionNode.ListField()
    user = ApplicantNode.RelatedField()

    class Meta:
        model = Application
        fields = [
            "pk",
            "applicant_type",
            "additional_information",
            "working_memo",
            #
            "billing_street_address",
            "billing_post_code",
            "billing_city",
            #
            "organisation_name",
            "organisation_email",
            "organisation_identifier",
            "organisation_year_established",
            "organisation_active_members",
            "organisation_core_business",
            "organisation_street_address",
            "organisation_post_code",
            "organisation_city",
            #
            # Contact person
            "contact_person_first_name",
            "contact_person_last_name",
            "contact_person_email",
            "contact_person_phone_number",
            #
            # Datetimes
            "cancelled_at",
            "sent_at",
            "created_at",
            "updated_at",
            #
            # Lookup properties
            "status",
            "total_price",
            "requires_confirmation",
            #
            # Application subscription
            "subscription_status",
            "subscription_confirmed_at",
            #
            # Relations
            "application_round",
            "application_sections",
            "user",
            "municipality",
        ]
        restricted_fields = {
            "working_memo": lambda user, application: user.permissions.can_view_application(
                application, reserver_needs_role=True
            ),
            "total_price": _can_view_application_price,
            "requires_confirmation": _can_view_application_price,
            "subscription_status": _can_view_application_price,
            "subscription_confirmed_at": _can_view_application_price,
        }
        filterset_class = ApplicationFilterSet
        permission_classes = [ApplicationPermission]
        max_complexity = 24

    @classmethod
    def pre_optimization_hook(cls, queryset: ApplicationQuerySet, optimizer: QueryOptimizer) -> models.QuerySet:  # type: ignore[override]
        # The optimizer passes the default queryset of the model, which has the custom queryset methods.
        optimizer.manual_optimizers["units_for_permissions"] = cls._add_units_for_permissions  # type: ignore[assignment]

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

        # Add application period end for the "can_manage_application" permission check
        application_round_optimizer = optimizer.get_or_set_child_optimizer(
            "application_round",
            QueryOptimizer(
                ApplicationRound,
                info=optimizer.info,
                name="application_round",
                parent=optimizer,
            ),
        )
        application_round_optimizer.only_fields.append("application_period_ends_at")

        # Add results sent time for the price field permission checks
        application_round_optimizer.only_fields.append("sent_at")

        return queryset

    @classmethod
    def _add_units_for_permissions(
        cls,
        queryset: ApplicationQuerySet,
        optimizer: QueryOptimizer,  # noqa: ARG003
        **kwargs: Any,
    ) -> models.QuerySet:
        return queryset.with_permissions()

    @classmethod
    def filter_queryset(cls, queryset: models.QuerySet, info: GQLInfo) -> models.QuerySet:
        user = info.context.user

        if user.is_anonymous or not user.is_active:
            return queryset.none()
        if user.is_superuser:
            return queryset

        roles = UserRoleChoice.can_view_applications()
        if user.permissions.has_general_role(role_choices=roles):
            return queryset

        u_ids = user.permissions.unit_ids_where_has_role(role_choices=roles)
        g_ids = user.permissions.unit_group_ids_where_has_role(role_choices=roles)

        return queryset.filter(
            Q(user=user)
            | Q(application_sections__reservation_unit_options__reservation_unit__unit__in=u_ids)
            | Q(application_sections__reservation_unit_options__reservation_unit__unit__unit_groups__in=g_ids)
        ).distinct()
