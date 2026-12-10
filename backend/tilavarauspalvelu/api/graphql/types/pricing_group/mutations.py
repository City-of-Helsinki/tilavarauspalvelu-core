from graphene_django_extensions import CreateMutation, UpdateMutation

from tilavarauspalvelu.models import PricingGroup
from tilavarauspalvelu.typing import AnyUser

from .permissions import PricingGroupPermission, SharedPricingGroupUpdatePermission
from .serializers import PricingGroupComponentsSerializer, PricingGroupCreateSerializer, PricingGroupUpdateSerializer

__all__ = [
    "PricingGroupComponentsUpdateMutation",
    "PricingGroupCreateMutation",
    "PricingGroupUpdateMutation",
]


class PricingGroupCreateMutation(CreateMutation[PricingGroup, AnyUser]):
    class Meta:
        serializer_class = PricingGroupCreateSerializer
        permission_classes = [PricingGroupPermission]


class PricingGroupUpdateMutation(UpdateMutation[PricingGroup, AnyUser]):
    class Meta:
        serializer_class = PricingGroupUpdateSerializer
        permission_classes = [SharedPricingGroupUpdatePermission]


class PricingGroupComponentsUpdateMutation(UpdateMutation[PricingGroup, AnyUser]):
    class Meta:
        serializer_class = PricingGroupComponentsSerializer
        permission_classes = [PricingGroupPermission]
