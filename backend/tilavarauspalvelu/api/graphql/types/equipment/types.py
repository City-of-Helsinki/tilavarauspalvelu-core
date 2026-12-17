from typing import TYPE_CHECKING

from graphene_django_extensions import DjangoNode

from tilavarauspalvelu.models import Equipment
from tilavarauspalvelu.typing import AnyUser

from .filtersets import EquipmentAllFilterSet, EquipmentFilterSet
from .permissions import EquipmentAllPermission, EquipmentPermission

if TYPE_CHECKING:
    from django.db import models

    from tilavarauspalvelu.typing import GQLInfo


class EquipmentNode(DjangoNode[Equipment, AnyUser]):
    class Meta:
        model = Equipment
        fields = [
            "pk",
            "name",
            "category",
        ]
        filterset_class = EquipmentFilterSet
        permission_classes = [EquipmentPermission]


class EquipmentAllNode(DjangoNode[Equipment, AnyUser]):
    """
    Options for dropdowns. Archived equipments are hidden here, but relations to them still show them.
    This Node should be kept to the bare minimum and never expose any relations to avoid performance issues.
    """

    class Meta:
        model = Equipment
        fields = [
            "pk",
            "name",
        ]
        filterset_class = EquipmentAllFilterSet
        permission_classes = [EquipmentAllPermission]
        skip_registry = True

    @classmethod
    def get_queryset(cls, queryset: models.QuerySet, info: GQLInfo) -> models.QuerySet:
        # The optimizer runs 'filter_queryset' only for the registered node of the model, so filter here.
        queryset = super().get_queryset(queryset, info)
        return queryset.filter(is_archived=False)
