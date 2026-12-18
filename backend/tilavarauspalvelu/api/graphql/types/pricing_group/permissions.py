from typing import TYPE_CHECKING, Any

from graphene_django_extensions.permissions import BasePermission

from tilavarauspalvelu.models import PricingGroup
from tilavarauspalvelu.typing import AnyUser

if TYPE_CHECKING:
    from query_optimizer.typing import GraphQLFilterInfo

__all__ = [
    "PricingGroupPermission",
    "SharedPricingGroupUpdatePermission",
]


class PricingGroupPermission(BasePermission[PricingGroup, AnyUser]):
    @classmethod
    def has_permission(cls, user: AnyUser) -> bool:
        return True

    @classmethod
    def has_node_permission(cls, instance: PricingGroup, user: AnyUser, filters: GraphQLFilterInfo) -> bool:
        return user.permissions.can_view_pricing_group(instance)

    @classmethod
    def has_create_permission(cls, user: AnyUser, input_data: dict[str, Any]) -> bool:
        unit_group_id = input_data.get("unit_group")
        if unit_group_id is None:
            return False
        return user.permissions.can_manage_unit_group_pricing(unit_group_id)

    @classmethod
    def has_update_permission(cls, instance: PricingGroup, user: AnyUser, input_data: dict[str, Any]) -> bool:
        return user.permissions.can_manage_pricing_group(instance)

    @classmethod
    def has_price_preview_permission(cls, instance: PricingGroup, user: AnyUser) -> bool:
        return user.permissions.can_manage_pricing_group(instance)


class SharedPricingGroupUpdatePermission(BasePermission[PricingGroup, AnyUser]):
    @classmethod
    def has_update_permission(cls, instance: PricingGroup, user: AnyUser, input_data: dict[str, Any]) -> bool:
        # An own pricing group gets its name from its reservation unit.
        if instance.unit_group_id is None:
            return False
        return user.permissions.can_manage_pricing_group(instance)
