from typing import TYPE_CHECKING, ClassVar

from django.db import models
from django.utils.translation import gettext_lazy as _
from lazy_managers import LazyModelAttribute, LazyModelManager
from mptt.fields import TreeForeignKey
from mptt.models import MPTTModel

if TYPE_CHECKING:
    from lazy_managers import LazyAttribute

    from tilavarauspalvelu.models import ReservationUnit, Resource
    from tilavarauspalvelu.models._base import ManyToManyRelatedManager, OneToManyRelatedManager
    from tilavarauspalvelu.models.reservation_unit.queryset import ReservationUnitQuerySet
    from tilavarauspalvelu.models.resource.queryset import ResourceQuerySet

    from .actions import SpaceActions
    from .queryset import SpaceManager
    from .validators import SpaceValidator


__all__ = [
    "Space",
]


# django-mptt has no types, so the Django plugin cannot find the type of the tree manager that MPTT adds.
class Space(MPTTModel):  # type: ignore[django-manager-missing]
    name = models.CharField(max_length=255)
    surface_area = models.IntegerField(blank=True, null=True)
    max_persons = models.PositiveIntegerField(null=True, blank=True)
    code = models.CharField(max_length=255, db_index=True, blank=True, default="")

    parent = TreeForeignKey(
        "self",
        related_name="children",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    unit = models.ForeignKey(
        "tilavarauspalvelu.Unit",
        related_name="spaces",
        on_delete=models.PROTECT,
    )

    # MPTT field hints
    tree_id: int
    level: int
    lft: int
    rght: int

    # Translated field hints
    name_fi: str | None
    name_sv: str | None
    name_en: str | None

    # mypy compares the type that `objects` has on a `Space` instance with the untyped `MPTTModel.objects`.
    # django-stubs makes a manager on an instance of its own model a separate type, so the two do not match.
    objects: ClassVar[SpaceManager] = LazyModelManager.new()  # type: ignore[assignment]
    actions: LazyAttribute[SpaceActions] = LazyModelAttribute.new()
    validators: LazyAttribute[SpaceValidator] = LazyModelAttribute.new()

    resources: OneToManyRelatedManager[Resource, ResourceQuerySet]
    reservation_units: ManyToManyRelatedManager[ReservationUnit, ReservationUnitQuerySet]

    class Meta:
        db_table = "space"
        base_manager_name = "objects"
        verbose_name = _("space")
        verbose_name_plural = _("spaces")
        ordering = ["pk"]

    def __str__(self) -> str:
        value = self.name
        if self.unit is not None:
            value += f", {self.unit!s}"
        return value
