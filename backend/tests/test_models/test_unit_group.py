from __future__ import annotations

import pytest
from django.db import IntegrityError

from tilavarauspalvelu.models import UnitGroup

from tests.factories import UnitGroupFactory
from tests.helpers import exact

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


# ── Used for pricing ──


def test_unit_group__only_one_is_used_for_pricing() -> None:
    UnitGroupFactory.create(is_used_for_pricing=True)

    msg = (
        'duplicate key value violates unique constraint "unit_group_unique_is_used_for_pricing"\n'
        "DETAIL:  Key (is_used_for_pricing)=(t) already exists."
    )
    with pytest.raises(IntegrityError, match=exact(msg)):
        UnitGroupFactory.create(is_used_for_pricing=True)


def test_unit_group__many_are_not_used_for_pricing() -> None:
    UnitGroupFactory.create(is_used_for_pricing=False)
    UnitGroupFactory.create(is_used_for_pricing=False)

    assert UnitGroup.objects.filter(is_used_for_pricing=False).count() == 2


def test_unit_group__used_for_pricing() -> None:
    unit_group = UnitGroupFactory.create(is_used_for_pricing=True)
    UnitGroupFactory.create(is_used_for_pricing=False)

    assert list(UnitGroup.objects.used_for_pricing()) == [unit_group]
