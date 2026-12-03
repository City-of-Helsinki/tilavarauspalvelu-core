from __future__ import annotations

from typing import TYPE_CHECKING

import django_filters
from django.db.models import Q
from graphene_django_extensions import ModelFilterSet
from graphene_django_extensions.filters import IntChoiceFilter, IntMultipleChoiceFilter

from tilavarauspalvelu.enums import UserRoleChoice
from tilavarauspalvelu.models import UnitGroup
from utils.fields.filters import TranslatedCharFilter

if TYPE_CHECKING:
    from django.db import models

    from tilavarauspalvelu.models.unit_group.queryset import UnitGroupQuerySet
    from tilavarauspalvelu.typing import AnyUser


class UnitGroupFilterSet(ModelFilterSet):
    pk = IntMultipleChoiceFilter()

    name_fi = TranslatedCharFilter(field_name="name_fi", lookup_expr="istartswith")
    name_en = TranslatedCharFilter(field_name="name_en", lookup_expr="istartswith")
    name_sv = TranslatedCharFilter(field_name="name_sv", lookup_expr="istartswith")

    is_used_for_pricing = django_filters.BooleanFilter()
    only_with_permission = django_filters.BooleanFilter(method="filter_by_only_with_permission")
    application_round = IntChoiceFilter(
        field_name="units__reservation_units__application_rounds",
    )

    class Meta:
        model = UnitGroup
        fields = {
            "name_fi": ["exact", "icontains", "istartswith"],
            "name_sv": ["exact", "icontains", "istartswith"],
            "name_en": ["exact", "icontains", "istartswith"],
        }
        order_by = [
            "pk",
            "name_fi",
            "name_en",
            "name_sv",
        ]

    @staticmethod
    def order_by_name_sv(qs: UnitGroupQuerySet, desc: bool) -> models.QuerySet:
        return qs.order_by_translated(field="name", language="sv", desc=desc)

    @staticmethod
    def order_by_name_en(qs: UnitGroupQuerySet, desc: bool) -> models.QuerySet:
        return qs.order_by_translated(field="name", language="en", desc=desc)

    def filter_by_only_with_permission(self, qs: models.QuerySet, name: str, value: bool) -> models.QuerySet:
        """
        Returns UnitGroups that the user has direct permission to and UnitGroups that contain at least one unit that
        the user has permission to.
        """
        if not value:
            return qs

        user: AnyUser = self.request.user
        if user.is_anonymous:
            return qs.none()
        if user.is_superuser:
            return qs

        # All roles except the notification manager work with units.
        role_choices = set(UserRoleChoice) - {UserRoleChoice.NOTIFICATION_MANAGER}
        if user.permissions.has_general_role(role_choices=role_choices):
            return qs

        g_ids = list(user.active_unit_group_roles)
        u_ids = list(user.active_unit_roles)

        return qs.filter(Q(id__in=g_ids) | Q(units__id__in=u_ids)).distinct()
