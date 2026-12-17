from typing import TYPE_CHECKING

import graphene
from django.db import models
from easy_thumbnails.files import get_thumbnailer
from graphene_django_extensions import DjangoNode
from query_optimizer import AnnotatedField

from tilavarauspalvelu.models import IntendedUse
from tilavarauspalvelu.typing import AnyUser

from .filtersets import IntendedUseFilterSet
from .permissions import IntendedUsePermission

if TYPE_CHECKING:
    from tilavarauspalvelu.typing import GQLInfo

__all__ = [
    "IntendedUseAllNode",
    "IntendedUseNode",
]


class IntendedUseNode(DjangoNode[IntendedUse, AnyUser]):
    image_url = AnnotatedField(graphene.String, expression=models.F("image"))
    small_url = AnnotatedField(graphene.String, expression=models.F("image"))

    class Meta:
        model = IntendedUse
        fields = [
            "pk",
            "rank",
            "name",
            "image_url",
            "small_url",
        ]
        filterset_class = IntendedUseFilterSet
        permission_classes = [IntendedUsePermission]

    def resolve_image_url(root: IntendedUse, info: GQLInfo) -> str | None:
        # Annotating a ThumbnailerImageField annotates the name of the file (if it exists).
        image_name: str | None = getattr(root, "image_url", None)
        if not image_name:
            return None

        # Build the name into the absolute URL for the image.
        url = root.image.storage.url(image_name)
        return info.context.build_absolute_uri(url)

    def resolve_small_url(root: IntendedUse, info: GQLInfo) -> str | None:
        small_url: str | None = getattr(root, "small_url", None)
        if not small_url:
            return None

        url = get_thumbnailer(small_url)["purpose_image"].url
        return info.context.build_absolute_uri(url)


class IntendedUseAllNode(DjangoNode[IntendedUse, AnyUser]):
    """Options for dropdowns. Archived intended uses are hidden here, but relations to them still show them."""

    image_url = AnnotatedField(graphene.String, expression=models.F("image"))
    small_url = AnnotatedField(graphene.String, expression=models.F("image"))

    class Meta:
        model = IntendedUse
        fields = [
            "pk",
            "rank",
            "name",
            "image_url",
            "small_url",
        ]
        filterset_class = IntendedUseFilterSet
        permission_classes = [IntendedUsePermission]
        skip_registry = True

    @classmethod
    def get_queryset(cls, queryset: models.QuerySet, info: GQLInfo) -> models.QuerySet:
        # The optimizer runs 'filter_queryset' only for the registered node of the model, so filter here.
        queryset = super().get_queryset(queryset, info)
        return queryset.filter(is_archived=False)

    def resolve_image_url(root: IntendedUse, info: GQLInfo) -> str | None:
        # Annotating a ThumbnailerImageField annotates the name of the file (if it exists).
        image_name: str | None = getattr(root, "image_url", None)
        if not image_name:
            return None

        url = root.image.storage.url(image_name)
        return info.context.build_absolute_uri(url)

    def resolve_small_url(root: IntendedUse, info: GQLInfo) -> str | None:
        small_url: str | None = getattr(root, "small_url", None)
        if not small_url:
            return None

        url = get_thumbnailer(small_url)["purpose_image"].url
        return info.context.build_absolute_uri(url)
