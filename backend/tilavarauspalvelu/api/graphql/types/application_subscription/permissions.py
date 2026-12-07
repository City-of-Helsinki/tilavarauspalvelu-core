from typing import TYPE_CHECKING, Any

from graphene_django_extensions.permissions import BasePermission

from tilavarauspalvelu.models import ApplicationSubscription
from tilavarauspalvelu.typing import AnyUser

if TYPE_CHECKING:
    from query_optimizer.typing import GraphQLFilterInfo


__all__ = [
    "ApplicationSubscriptionPermission",
]


class ApplicationSubscriptionPermission(BasePermission[ApplicationSubscription, AnyUser]):
    @classmethod
    def has_permission(cls, user: AnyUser) -> bool:
        return user.is_authenticated

    @classmethod
    def has_node_permission(
        cls,
        instance: ApplicationSubscription,
        user: AnyUser,
        filters: GraphQLFilterInfo,
    ) -> bool:
        if not user.is_authenticated:
            return False
        return instance.application.user_id == user.pk

    @classmethod
    def has_mutation_permission(cls, user: AnyUser, input_data: dict[str, Any]) -> bool:
        return False
