from typing import TYPE_CHECKING

from graphene_django_extensions import ModelFilterSet
from graphene_django_extensions.filters import IntChoiceFilter, IntMultipleChoiceFilter

from tilavarauspalvelu.models import PricingGroup, ReservationUnit, UnitGroup

if TYPE_CHECKING:
    from django.db import models

    from tilavarauspalvelu.models.pricing_group.queryset import PricingGroupQuerySet
    from tilavarauspalvelu.typing import AnyUser

__all__ = [
    "PricingGroupFilterSet",
]


class PricingGroupFilterSet(ModelFilterSet):
    pk = IntMultipleChoiceFilter()
    reservation_unit = IntChoiceFilter(method="filter_by_reservation_unit")

    class Meta:
        model = PricingGroup
        fields: list[str] = []
        order_by = [
            "pk",
            "name_fi",
            "name_en",
            "name_sv",
        ]

    def filter_queryset(self, queryset: models.QuerySet) -> models.QuerySet:
        """
        List only shared pricing groups.
        A user who can manage the reservation unit of the filter sees every group that the reservation unit can use.
        Otherwise, the user sees the groups of the unit groups where they can manage pricing.
        """
        queryset = super().filter_queryset(queryset.filter(unit_group__isnull=False))

        user: AnyUser = self.request.user
        reservation_unit_pk: int | None = self.form.cleaned_data.get("reservation_unit")
        if reservation_unit_pk is not None:
            reservation_unit = ReservationUnit.objects.select_related("unit").filter(pk=reservation_unit_pk).first()
            if reservation_unit is not None and user.permissions.can_manage_unit(reservation_unit.unit):
                return queryset

        if user.permissions.can_manage_all_unit_group_pricing():
            return queryset

        unit_group_ids = user.permissions.unit_group_ids_where_can_manage_pricing()
        return queryset.filter(unit_group__in=unit_group_ids)

    def filter_by_reservation_unit(self, queryset: models.QuerySet, name: str, value: int) -> models.QuerySet:
        unit_groups = UnitGroup.objects.filter(units__reservation_units=value)
        return queryset.filter(unit_group__in=unit_groups)

    @staticmethod
    def order_by_name_sv(queryset: PricingGroupQuerySet, desc: bool) -> models.QuerySet:
        return queryset.order_by_translated(field="name", language="sv", desc=desc)

    @staticmethod
    def order_by_name_en(queryset: PricingGroupQuerySet, desc: bool) -> models.QuerySet:
        return queryset.order_by_translated(field="name", language="en", desc=desc)
