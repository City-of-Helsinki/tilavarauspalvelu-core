from typing import TYPE_CHECKING

import graphene
from graphene_django_extensions import DjangoNode
from query_optimizer import MultiField
from query_optimizer.optimizer import QueryOptimizer

from tilavarauspalvelu.enums import ApplicationSubscriptionStatus
from tilavarauspalvelu.models import Application, ApplicationSubscription
from tilavarauspalvelu.typing import AnyUser

from .permissions import ApplicationSubscriptionPermission

if TYPE_CHECKING:
    import uuid

    from django.db import models

    from tilavarauspalvelu.typing import GQLInfo


__all__ = [
    "ApplicationSubscriptionNode",
]


class ApplicationSubscriptionNode(DjangoNode[ApplicationSubscription, AnyUser]):
    order_uuid = MultiField(graphene.UUID, fields=["remote_id"], required=True)
    application_pk = MultiField(graphene.Int, fields=["application"], required=True)
    status = graphene.Field(graphene.Enum.from_enum(ApplicationSubscriptionStatus), required=True)
    confirmed_at = graphene.DateTime()

    class Meta:
        model = ApplicationSubscription
        fields = [
            "order_uuid",
            "application_pk",
            "status",
            "confirmed_at",
        ]
        permission_classes = [ApplicationSubscriptionPermission]

    @classmethod
    def pre_optimization_hook(cls, queryset: models.QuerySet, optimizer: QueryOptimizer) -> models.QuerySet:
        # The permission check reads the owner of the application.
        application_optimizer = optimizer.get_or_set_child_optimizer(
            "application",
            QueryOptimizer(
                Application,
                info=optimizer.info,
                name="application",
                parent=optimizer,
            ),
        )
        application_optimizer.only_fields.append("user")
        return queryset

    def resolve_order_uuid(root: ApplicationSubscription, info: GQLInfo) -> uuid.UUID:
        return root.remote_id

    def resolve_application_pk(root: ApplicationSubscription, info: GQLInfo) -> int:
        return root.application_id
