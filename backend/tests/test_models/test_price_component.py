from __future__ import annotations

import datetime
from decimal import Decimal

import pytest
from django.db import IntegrityError

from tilavarauspalvelu.enums import PriceComponentKind, PriceUnit
from tilavarauspalvelu.models import PriceComponent

from tests.factories import PriceComponentFactory

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


# ── Amount ──


def test_price_component__amount_cannot_be_negative() -> None:
    with pytest.raises(IntegrityError) as error:
        PriceComponentFactory.create(amount=Decimal(-1))

    assert "price_component_amount_not_negative" in str(error.value)


def test_price_component__surcharge_amount_cannot_be_negative() -> None:
    with pytest.raises(IntegrityError) as error:
        PriceComponentFactory.create(kind=PriceComponentKind.SURCHARGE, amount=Decimal(-1))

    assert "price_component_amount_not_negative" in str(error.value)


# ── Discount ──


def test_price_component__free_component_cannot_allow_discount() -> None:
    with pytest.raises(IntegrityError) as error:
        PriceComponentFactory.create_free(can_apply_for_discount=True)

    assert "price_component_discount_only_when_paid" in str(error.value)


def test_price_component__free_surcharge_cannot_allow_discount() -> None:
    with pytest.raises(IntegrityError) as error:
        PriceComponentFactory.create_free(kind=PriceComponentKind.SURCHARGE, can_apply_for_discount=True)

    assert "price_component_discount_only_when_paid" in str(error.value)


def test_price_component__paid_component_can_allow_discount() -> None:
    component = PriceComponentFactory.create(amount=Decimal(10), can_apply_for_discount=True)

    component = PriceComponent.objects.get(pk=component.pk)
    assert component.can_apply_for_discount is True


# ── Adjustable ──


def test_price_component__base_component_must_be_adjustable() -> None:
    with pytest.raises(IntegrityError) as error:
        PriceComponentFactory.create(kind=PriceComponentKind.BASE, is_adjustable=False)

    assert "price_component_base_is_adjustable" in str(error.value)


def test_price_component__surcharge_can_be_not_adjustable() -> None:
    component = PriceComponentFactory.create(kind=PriceComponentKind.SURCHARGE, is_adjustable=False)

    component = PriceComponent.objects.get(pk=component.pk)
    assert component.is_adjustable is False


# ── Total duration ──


@pytest.mark.parametrize(
    ("min_total_duration", "max_total_duration"),
    [
        (datetime.timedelta(), None),
        (datetime.timedelta(hours=-1), None),
        (None, datetime.timedelta()),
        (None, datetime.timedelta(hours=-1)),
    ],
)
def test_price_component__total_duration_must_be_positive(
    min_total_duration: datetime.timedelta | None,
    max_total_duration: datetime.timedelta | None,
) -> None:
    with pytest.raises(IntegrityError) as error:
        PriceComponentFactory.create(
            kind=PriceComponentKind.SURCHARGE,
            price_unit=PriceUnit.FIXED,
            min_total_duration=min_total_duration,
            max_total_duration=max_total_duration,
        )

    assert "price_component_total_duration_positive" in str(error.value)


@pytest.mark.parametrize(
    "max_total_duration",
    [
        datetime.timedelta(hours=6),
        datetime.timedelta(hours=5),
    ],
)
def test_price_component__min_total_duration_must_be_less_than_max(max_total_duration: datetime.timedelta) -> None:
    with pytest.raises(IntegrityError) as error:
        PriceComponentFactory.create(
            kind=PriceComponentKind.SURCHARGE,
            price_unit=PriceUnit.FIXED,
            min_total_duration=datetime.timedelta(hours=6),
            max_total_duration=max_total_duration,
        )

    assert "price_component_min_total_duration_before_max" in str(error.value)


@pytest.mark.parametrize(
    ("min_total_duration", "max_total_duration"),
    [
        (datetime.timedelta(hours=6), None),
        (None, datetime.timedelta(hours=6)),
    ],
)
def test_price_component__base_component_cannot_have_total_duration(
    min_total_duration: datetime.timedelta | None,
    max_total_duration: datetime.timedelta | None,
) -> None:
    with pytest.raises(IntegrityError) as error:
        PriceComponentFactory.create(
            kind=PriceComponentKind.BASE,
            price_unit=PriceUnit.FIXED,
            min_total_duration=min_total_duration,
            max_total_duration=max_total_duration,
        )

    assert "price_component_base_has_no_conditions" in str(error.value)


@pytest.mark.parametrize(
    ("min_total_duration", "max_total_duration"),
    [
        (datetime.timedelta(hours=6), None),
        (None, datetime.timedelta(hours=6)),
    ],
)
def test_price_component__surcharge_with_total_duration_must_have_fixed_price(
    min_total_duration: datetime.timedelta | None,
    max_total_duration: datetime.timedelta | None,
) -> None:
    with pytest.raises(IntegrityError) as error:
        PriceComponentFactory.create(
            kind=PriceComponentKind.SURCHARGE,
            price_unit=PriceUnit.PER_HOUR,
            min_total_duration=min_total_duration,
            max_total_duration=max_total_duration,
        )

    assert "price_component_surcharge_with_total_duration_is_fixed" in str(error.value)


def test_price_component__fixed_surcharge_can_have_total_duration() -> None:
    component = PriceComponentFactory.create(
        kind=PriceComponentKind.SURCHARGE,
        price_unit=PriceUnit.FIXED,
        min_total_duration=datetime.timedelta(hours=2),
        max_total_duration=datetime.timedelta(hours=6),
    )

    component = PriceComponent.objects.get(pk=component.pk)
    assert component.min_total_duration == datetime.timedelta(hours=2)
    assert component.max_total_duration == datetime.timedelta(hours=6)


# ── Validity ──


@pytest.mark.parametrize(
    "valid_until",
    [
        datetime.date(2026, 1, 1),
        datetime.date(2025, 12, 31),
    ],
)
def test_price_component__valid_until_must_be_after_valid_from(valid_until: datetime.date) -> None:
    with pytest.raises(IntegrityError) as error:
        PriceComponentFactory.create(valid_from=datetime.date(2026, 1, 1), valid_until=valid_until)

    assert "price_component_valid_from_before_valid_until" in str(error.value)


def test_price_component__valid_until_can_be_empty() -> None:
    component = PriceComponentFactory.create(valid_from=datetime.date(2026, 1, 1), valid_until=None)

    component = PriceComponent.objects.get(pk=component.pk)
    assert component.valid_until is None
