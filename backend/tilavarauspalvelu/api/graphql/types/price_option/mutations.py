from graphene_django_extensions import CreateMutation, UpdateMutation

from tilavarauspalvelu.models import PriceOption
from tilavarauspalvelu.typing import AnyUser

from .permissions import PriceOptionPermission
from .serializers import PriceOptionCreateSerializer, PriceOptionUpdateSerializer

__all__ = [
    "PriceOptionCreateMutation",
    "PriceOptionUpdateMutation",
]


class PriceOptionCreateMutation(CreateMutation[PriceOption, AnyUser]):
    class Meta:
        serializer_class = PriceOptionCreateSerializer
        permission_classes = [PriceOptionPermission]


class PriceOptionUpdateMutation(UpdateMutation[PriceOption, AnyUser]):
    class Meta:
        serializer_class = PriceOptionUpdateSerializer
        permission_classes = [PriceOptionPermission]
