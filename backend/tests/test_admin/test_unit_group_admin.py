from __future__ import annotations

from typing import TYPE_CHECKING, Any

import pytest
from django.urls import reverse

from tilavarauspalvelu.models import UnitGroup

from tests.factories import UnitFactory, UnitGroupFactory, UserFactory
from tests.test_admin.helpers import collect_admin_form_errors

if TYPE_CHECKING:
    from rest_framework.test import APIClient

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


# ── Helpers ──


def unit_group_form_data(*, name: str, unit_pk: int, is_used_for_pricing: bool) -> dict[str, Any]:
    data = {
        "name_fi": name,
        "name_en": "",
        "name_sv": "",
        "units": [unit_pk],
    }
    if is_used_for_pricing:
        data["is_used_for_pricing"] = "on"
    return data


# ── Used for pricing ──


def test_unit_group_admin__mark_as_used_for_pricing(api_client: APIClient) -> None:
    api_client.force_login(UserFactory.create_superuser())
    unit = UnitFactory.create()
    unit_group = UnitGroupFactory.create(name="Liikunta", units=[unit], is_used_for_pricing=False)

    url = reverse("admin:tilavarauspalvelu_unitgroup_change", args=[unit_group.pk])
    data = unit_group_form_data(name="Liikunta", unit_pk=unit.pk, is_used_for_pricing=True)
    response = api_client.post(path=url, data=data)

    assert response.status_code == 302, response.content

    unit_group.refresh_from_db()
    assert unit_group.is_used_for_pricing is True


def test_unit_group_admin__second_unit_group_used_for_pricing_is_rejected(api_client: APIClient) -> None:
    api_client.force_login(UserFactory.create_superuser())
    UnitGroupFactory.create(name="Liikunta", is_used_for_pricing=True)
    unit = UnitFactory.create()
    unit_group = UnitGroupFactory.create(name="Kulttuuri", units=[unit], is_used_for_pricing=False)

    url = reverse("admin:tilavarauspalvelu_unitgroup_change", args=[unit_group.pk])
    data = unit_group_form_data(name="Kulttuuri", unit_pk=unit.pk, is_used_for_pricing=True)

    errors: list[dict[str, Any]] = []
    with collect_admin_form_errors(errors):
        response = api_client.post(path=url, data=data)

    assert response.status_code == 200
    assert errors == [
        {
            "code": "",
            "message": "Only one unit group can be used for pricing.",
        },
    ]

    unit_group.refresh_from_db()
    assert unit_group.is_used_for_pricing is False
    assert UnitGroup.objects.filter(is_used_for_pricing=True).count() == 1
