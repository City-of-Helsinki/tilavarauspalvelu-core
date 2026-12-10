from typing import Any

from graphene_django_extensions.permissions import BasePermission

from tilavarauspalvelu.models import PriceOption
from tilavarauspalvelu.typing import AnyUser

__all__ = [
    "PriceOptionPermission",
]


class PriceOptionPermission(BasePermission[PriceOption, AnyUser]):
    @classmethod
    def has_permission(cls, user: AnyUser) -> bool:
        return True

    @classmethod
    def has_create_permission(cls, user: AnyUser, input_data: dict[str, Any]) -> bool:
        unit_group_id = input_data.get("unit_group")
        if unit_group_id is None:
            return False
        return user.permissions.can_manage_unit_group_pricing(unit_group_id)

    @classmethod
    def has_update_permission(cls, instance: PriceOption, user: AnyUser, input_data: dict[str, Any]) -> bool:
        return user.permissions.can_manage_unit_group_pricing(instance.unit_group_id)
