import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from unittest.mock import patch

import pytest
from rest_framework.exceptions import ErrorDetail, ValidationError

from tilavarauspalvelu.enums import PaymentType, PriceComponentKind, PriceUnit
from tilavarauspalvelu.models import PriceComponent, ReservationPriceLine
from tilavarauspalvelu.services.pricing.changes import save_price_component_changes
from tilavarauspalvelu.tasks import refresh_reservation_unit_payment_products_task
from tilavarauspalvelu.typing import error_codes

from tests.factories import (
    ApplicationRoundFactory,
    PriceComponentFactory,
    PriceOptionFactory,
    PricingGroupFactory,
    ReservationFactory,
    ReservationPriceLineFactory,
    ReservationUnitFactory,
    ReservationUnitPricingGroupFactory,
    SalesItemFactory,
    TaxLevelFactory,
    UnitGroupFactory,
)
from tests.helpers import freeze_time

if TYPE_CHECKING:
    from collections.abc import Generator

    from pytest_django import Settings

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
    pytest.mark.usefixtures("freeze_today"),
]


JAN_1 = datetime.date(2026, 1, 1)
FEB_1 = datetime.date(2026, 2, 1)
FEB_15 = datetime.date(2026, 2, 15)
MAR_1 = datetime.date(2026, 3, 1)
APR_1 = datetime.date(2026, 4, 1)


# ── Helpers ──


@pytest.fixture
def freeze_today() -> Generator[None]:
    with freeze_time("2026-02-15T12:00:00+02:00"):
        yield


def error_details(error: ValidationError) -> list[ErrorDetail]:
    details = error.detail
    assert isinstance(details, list)

    error_details: list[ErrorDetail] = []
    for detail in details:
        assert isinstance(detail, ErrorDetail)
        error_details.append(detail)
    return error_details


# ── Price change ──


def test_save_price_component_changes__price_change_from_a_future_date() -> None:
    pricing_group = PricingGroupFactory.create()
    active = PriceComponentFactory.create(pricing_group=pricing_group, valid_from=JAN_1, amount=Decimal(10))

    active.valid_until = MAR_1
    new = PriceComponentFactory.build(
        pricing_group=pricing_group, tax_level=TaxLevelFactory.create(), valid_from=MAR_1, amount=Decimal(20)
    )

    save_price_component_changes(pricing_group=pricing_group, components=[active, new], deleted_component_pks=[])

    components = list(PriceComponent.objects.filter(pricing_group=pricing_group).order_by("valid_from"))
    assert len(components) == 2
    assert components[0].pk == active.pk
    assert components[0].valid_from == JAN_1
    assert components[0].valid_until == MAR_1
    assert components[0].amount == Decimal(10)
    assert components[1].valid_from == MAR_1
    assert components[1].valid_until is None
    assert components[1].amount == Decimal(20)


def test_save_price_component_changes__first_components_can_begin_in_the_past() -> None:
    pricing_group = PricingGroupFactory.create()
    new = PriceComponentFactory.build(pricing_group=pricing_group, tax_level=TaxLevelFactory.create(), valid_from=JAN_1)

    save_price_component_changes(pricing_group=pricing_group, components=[new], deleted_component_pks=[])

    components = list(PriceComponent.objects.filter(pricing_group=pricing_group))
    assert len(components) == 1
    assert components[0].valid_from == JAN_1


def test_save_price_component_changes__future_component_can_be_changed() -> None:
    pricing_group = PricingGroupFactory.create()
    PriceComponentFactory.create(pricing_group=pricing_group, valid_from=JAN_1, valid_until=MAR_1)
    future = PriceComponentFactory.create(pricing_group=pricing_group, valid_from=MAR_1, amount=Decimal(20))

    future.amount = Decimal(30)

    save_price_component_changes(pricing_group=pricing_group, components=[future], deleted_component_pks=[])

    future = PriceComponent.objects.get(pk=future.pk)
    assert future.amount == Decimal(30)


def test_save_price_component_changes__future_component_kind_cannot_be_changed() -> None:
    pricing_group = PricingGroupFactory.create()
    PriceComponentFactory.create(pricing_group=pricing_group, valid_from=JAN_1)
    future = PriceComponentFactory.create(
        pricing_group=pricing_group,
        kind=PriceComponentKind.SURCHARGE,
        valid_from=MAR_1,
    )

    future.kind = PriceComponentKind.BASE

    with pytest.raises(ValidationError) as error:  # noqa: PT011
        save_price_component_changes(pricing_group=pricing_group, components=[future], deleted_component_pks=[])

    assert error_details(error.value) == [
        ErrorDetail(
            f"The kind of price component {future.pk} cannot be changed.",
            code=error_codes.PRICE_COMPONENT_KIND_CHANGED,
        ),
    ]
    assert PriceComponent.objects.get(pk=future.pk).kind == PriceComponentKind.SURCHARGE


def test_save_price_component_changes__future_component_can_be_deleted() -> None:
    pricing_group = PricingGroupFactory.create()
    active = PriceComponentFactory.create(pricing_group=pricing_group, valid_from=JAN_1, valid_until=MAR_1)
    future = PriceComponentFactory.create(pricing_group=pricing_group, valid_from=MAR_1)

    active.valid_until = None

    save_price_component_changes(pricing_group=pricing_group, components=[active], deleted_component_pks=[future.pk])

    components = list(PriceComponent.objects.filter(pricing_group=pricing_group))
    assert components == [active]
    assert components[0].valid_until is None


def test_save_price_component_changes__sends_accounting_of_reservation_units_once(settings: Settings) -> None:
    settings.UPDATE_ACCOUNTING = True
    pricing_group = PricingGroupFactory.create()
    active = PriceComponentFactory.create(pricing_group=pricing_group, valid_from=JAN_1)
    reservation_unit = ReservationUnitFactory.create()
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit, pricing_group=pricing_group, begins=JAN_1
    )
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit, pricing_group=pricing_group, begins=FEB_1
    )

    active.valid_until = MAR_1
    tax_level = TaxLevelFactory.create()
    new = PriceComponentFactory.build(pricing_group=pricing_group, tax_level=tax_level, valid_from=MAR_1)

    with patch.object(refresh_reservation_unit_payment_products_task, "delay_on_commit") as mock:
        save_price_component_changes(pricing_group=pricing_group, components=[active, new], deleted_component_pks=[])

    assert [call.args for call in mock.call_args_list] == [(reservation_unit.pk,)]


# ── Past components ──


def test_save_price_component_changes__past_component_cannot_be_changed() -> None:
    pricing_group = PricingGroupFactory.create()
    past = PriceComponentFactory.create(pricing_group=pricing_group, valid_from=JAN_1, valid_until=FEB_1)
    PriceComponentFactory.create(pricing_group=pricing_group, valid_from=FEB_1)

    past.amount = Decimal(99)

    with pytest.raises(ValidationError) as error:  # noqa: PT011
        save_price_component_changes(pricing_group=pricing_group, components=[past], deleted_component_pks=[])

    assert error_details(error.value) == [
        ErrorDetail(
            f"Price component {past.pk} is in the past and cannot be changed.",
            code=error_codes.PRICE_COMPONENT_PAST_CHANGED,
        ),
    ]
    assert PriceComponent.objects.get(pk=past.pk).amount == Decimal(10)


def test_save_price_component_changes__past_component_cannot_be_deleted() -> None:
    pricing_group = PricingGroupFactory.create()
    past = PriceComponentFactory.create(pricing_group=pricing_group, valid_from=JAN_1, valid_until=FEB_1)
    PriceComponentFactory.create(pricing_group=pricing_group, valid_from=FEB_1)

    with pytest.raises(ValidationError) as error:  # noqa: PT011
        save_price_component_changes(pricing_group=pricing_group, components=[], deleted_component_pks=[past.pk])

    assert error_details(error.value) == [
        ErrorDetail(
            f"Price component {past.pk} is in the past and cannot be deleted.",
            code=error_codes.PRICE_COMPONENT_PAST_DELETED,
        ),
    ]
    assert PriceComponent.objects.filter(pk=past.pk).exists()


# ── Active components ──


def test_save_price_component_changes__active_component_amount_can_be_changed() -> None:
    pricing_group = PricingGroupFactory.create()
    active = PriceComponentFactory.create(pricing_group=pricing_group, valid_from=JAN_1)

    active.amount = Decimal(99)

    save_price_component_changes(pricing_group=pricing_group, components=[active], deleted_component_pks=[])

    assert PriceComponent.objects.get(pk=active.pk).amount == Decimal(99)


def test_save_price_component_changes__active_component_tax_level_and_sales_item_can_be_changed() -> None:
    pricing_group = PricingGroupFactory.create()
    active = PriceComponentFactory.create(pricing_group=pricing_group, valid_from=JAN_1)
    tax_level = TaxLevelFactory.create()
    sales_item = SalesItemFactory.create(tax_level=tax_level)

    active.tax_level = tax_level
    active.sales_item = sales_item

    save_price_component_changes(pricing_group=pricing_group, components=[active], deleted_component_pks=[])

    saved_component = PriceComponent.objects.get(pk=active.pk)
    assert saved_component.tax_level == tax_level
    assert saved_component.sales_item == sales_item


def test_save_price_component_changes__active_component_sales_item_change_refreshes_payment_products(
    settings: Settings,
) -> None:
    settings.UPDATE_PRODUCT_MAPPING = True
    pricing_group = PricingGroupFactory.create()
    active = PriceComponentFactory.create(pricing_group=pricing_group, valid_from=JAN_1)
    reservation_unit = ReservationUnitFactory.create()
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit, pricing_group=pricing_group, begins=JAN_1
    )

    active.sales_item = SalesItemFactory.create(tax_level=active.tax_level)

    with patch.object(refresh_reservation_unit_payment_products_task, "delay_on_commit") as mock:
        save_price_component_changes(pricing_group=pricing_group, components=[active], deleted_component_pks=[])

    assert [call.args for call in mock.call_args_list] == [(reservation_unit.pk,)]


def test_save_price_component_changes__active_surcharge_unit_adjustable_flag_and_descriptions_can_be_changed() -> None:
    pricing_group = PricingGroupFactory.create()
    PriceComponentFactory.create(pricing_group=pricing_group, valid_from=JAN_1)
    active = PriceComponentFactory.create(
        pricing_group=pricing_group,
        kind=PriceComponentKind.SURCHARGE,
        valid_from=JAN_1,
        price_unit=PriceUnit.PER_HOUR,
        is_adjustable=True,
        material_price_description_fi="",
        material_price_description_en="",
        material_price_description_sv="",
    )

    active.price_unit = PriceUnit.FIXED
    active.is_adjustable = False
    active.material_price_description_fi = "Materiaali"
    active.material_price_description_en = "Material"
    active.material_price_description_sv = "Materialet"

    save_price_component_changes(pricing_group=pricing_group, components=[active], deleted_component_pks=[])

    saved_component = PriceComponent.objects.get(pk=active.pk)
    assert saved_component.price_unit == PriceUnit.FIXED
    assert saved_component.is_adjustable is False
    assert saved_component.material_price_description_fi == "Materiaali"
    assert saved_component.material_price_description_en == "Material"
    assert saved_component.material_price_description_sv == "Materialet"


def test_save_price_component_changes__active_component_change_keeps_sold_price_lines() -> None:
    pricing_group = PricingGroupFactory.create()
    old_tax_level = TaxLevelFactory.create()
    old_sales_item = SalesItemFactory.create(tax_level=old_tax_level)
    active = PriceComponentFactory.create(
        pricing_group=pricing_group,
        valid_from=JAN_1,
        amount=Decimal(10),
        can_apply_for_discount=True,
        tax_level=old_tax_level,
        sales_item=old_sales_item,
    )
    reservation = ReservationFactory.create()
    line = ReservationPriceLineFactory.create(
        reservation=reservation,
        price_component=active,
        unit_amount=Decimal(10),
        amount_before_adjustment=Decimal(10),
        amount=Decimal(10),
        can_apply_for_discount=True,
        tax_level=old_tax_level,
        sales_item=old_sales_item,
    )

    new_tax_level = TaxLevelFactory.create()
    active.amount = Decimal(99)
    active.can_apply_for_discount = False
    active.tax_level = new_tax_level
    active.sales_item = SalesItemFactory.create(tax_level=new_tax_level)

    save_price_component_changes(pricing_group=pricing_group, components=[active], deleted_component_pks=[])

    saved_line = ReservationPriceLine.objects.get(pk=line.pk)
    assert saved_line.price_component == active
    assert saved_line.unit_amount == Decimal(10)
    assert saved_line.amount == Decimal(10)
    assert saved_line.tax_level == old_tax_level
    assert saved_line.sales_item == old_sales_item
    assert saved_line.can_apply_for_discount is True
    assert reservation.actions.can_apply_for_discount() is True


def test_save_price_component_changes__active_component_price_option_can_be_changed() -> None:
    unit_group = UnitGroupFactory.create()
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    option = PriceOptionFactory.create(unit_group=unit_group)
    active = PriceComponentFactory.create(pricing_group=pricing_group, price_option=None, valid_from=JAN_1)

    active.price_option = option

    save_price_component_changes(pricing_group=pricing_group, components=[active], deleted_component_pks=[])

    assert PriceComponent.objects.get(pk=active.pk).price_option == option


def test_save_price_component_changes__active_surcharge_discount_flag_and_conditions_can_be_changed() -> None:
    pricing_group = PricingGroupFactory.create()
    PriceComponentFactory.create(pricing_group=pricing_group, valid_from=JAN_1)
    active = PriceComponentFactory.create(
        pricing_group=pricing_group,
        kind=PriceComponentKind.SURCHARGE,
        valid_from=JAN_1,
        can_apply_for_discount=False,
        min_total_duration=datetime.timedelta(hours=6),
    )

    active.can_apply_for_discount = True
    active.min_total_duration = datetime.timedelta(hours=2)
    active.max_total_duration = datetime.timedelta(hours=4)

    save_price_component_changes(pricing_group=pricing_group, components=[active], deleted_component_pks=[])

    saved_component = PriceComponent.objects.get(pk=active.pk)
    assert saved_component.can_apply_for_discount is True
    assert saved_component.min_total_duration == datetime.timedelta(hours=2)
    assert saved_component.max_total_duration == datetime.timedelta(hours=4)


def test_save_price_component_changes__active_component_start_cannot_be_changed() -> None:
    pricing_group = PricingGroupFactory.create()
    active = PriceComponentFactory.create(pricing_group=pricing_group, valid_from=JAN_1)

    active.valid_from = FEB_1

    with pytest.raises(ValidationError) as error:  # noqa: PT011
        save_price_component_changes(pricing_group=pricing_group, components=[active], deleted_component_pks=[])

    assert error_details(error.value) == [
        ErrorDetail(
            f"Price component {active.pk} is active. Its start date cannot be changed.",
            code=error_codes.PRICE_COMPONENT_ACTIVE_VALID_FROM_CHANGED,
        ),
    ]
    assert PriceComponent.objects.get(pk=active.pk).valid_from == JAN_1


def test_save_price_component_changes__active_component_kind_cannot_be_changed() -> None:
    pricing_group = PricingGroupFactory.create()
    PriceComponentFactory.create(pricing_group=pricing_group, valid_from=JAN_1)
    active = PriceComponentFactory.create(
        pricing_group=pricing_group,
        kind=PriceComponentKind.SURCHARGE,
        valid_from=JAN_1,
    )

    active.kind = PriceComponentKind.BASE

    with pytest.raises(ValidationError) as error:  # noqa: PT011
        save_price_component_changes(pricing_group=pricing_group, components=[active], deleted_component_pks=[])

    assert error_details(error.value) == [
        ErrorDetail(
            f"The kind of price component {active.pk} cannot be changed.",
            code=error_codes.PRICE_COMPONENT_KIND_CHANGED,
        ),
    ]
    assert PriceComponent.objects.get(pk=active.pk).kind == PriceComponentKind.SURCHARGE


@pytest.mark.parametrize("valid_until", [FEB_1, FEB_15])
def test_save_price_component_changes__active_component_end_must_be_in_the_future(valid_until: datetime.date) -> None:
    pricing_group = PricingGroupFactory.create()
    active = PriceComponentFactory.create(pricing_group=pricing_group, valid_from=JAN_1)
    new = PriceComponentFactory.build(pricing_group=pricing_group, tax_level=TaxLevelFactory.create(), valid_from=APR_1)

    active.valid_until = valid_until

    with pytest.raises(ValidationError) as error:  # noqa: PT011
        save_price_component_changes(pricing_group=pricing_group, components=[active, new], deleted_component_pks=[])

    assert error_details(error.value) == [
        ErrorDetail(
            f"End date of price component {active.pk} must be after today.",
            code=error_codes.PRICE_COMPONENT_VALID_UNTIL_NOT_IN_FUTURE,
        ),
    ]
    assert PriceComponent.objects.get(pk=active.pk).valid_until is None


def test_save_price_component_changes__active_component_cannot_be_deleted() -> None:
    pricing_group = PricingGroupFactory.create()
    active = PriceComponentFactory.create(pricing_group=pricing_group, valid_from=JAN_1)

    with pytest.raises(ValidationError) as error:  # noqa: PT011
        save_price_component_changes(pricing_group=pricing_group, components=[], deleted_component_pks=[active.pk])

    assert error_details(error.value) == [
        ErrorDetail(
            f"Price component {active.pk} is active and cannot be deleted.",
            code=error_codes.PRICE_COMPONENT_ACTIVE_DELETED,
        ),
    ]
    assert PriceComponent.objects.filter(pk=active.pk).exists()


# ── New components ──


@pytest.mark.parametrize("valid_from", [FEB_1, FEB_15])
def test_save_price_component_changes__new_component_must_begin_after_today(valid_from: datetime.date) -> None:
    pricing_group = PricingGroupFactory.create()
    active = PriceComponentFactory.create(pricing_group=pricing_group, valid_from=JAN_1)
    new = PriceComponentFactory.build(
        pricing_group=pricing_group, tax_level=TaxLevelFactory.create(), valid_from=valid_from
    )

    active.valid_until = MAR_1

    with pytest.raises(ValidationError) as error:  # noqa: PT011
        save_price_component_changes(pricing_group=pricing_group, components=[active, new], deleted_component_pks=[])

    assert error_details(error.value) == [
        ErrorDetail(
            f"New price component must begin after today, not on {valid_from.isoformat()}.",
            code=error_codes.PRICE_COMPONENT_VALID_FROM_NOT_IN_FUTURE,
        ),
    ]
    assert PriceComponent.objects.filter(pricing_group=pricing_group).count() == 1


def test_save_price_component_changes__component_of_another_group() -> None:
    pricing_group = PricingGroupFactory.create()
    PriceComponentFactory.create(pricing_group=pricing_group, valid_from=JAN_1)
    other = PriceComponentFactory.create(valid_from=MAR_1)

    with pytest.raises(ValidationError) as error:  # noqa: PT011
        save_price_component_changes(pricing_group=pricing_group, components=[other], deleted_component_pks=[])

    assert error_details(error.value) == [
        ErrorDetail(
            f"Price component {other.pk} does not belong to this pricing group.",
            code=error_codes.PRICE_COMPONENT_NOT_IN_PRICING_GROUP,
        ),
    ]


@pytest.mark.parametrize(
    ("component_fields", "message", "code"),
    [
        (
            {"amount": Decimal(-1)},
            "Amount cannot be negative.",
            error_codes.PRICE_COMPONENT_AMOUNT_NEGATIVE,
        ),
        (
            {"valid_until": JAN_1},
            "Valid from must be before valid until.",
            error_codes.PRICE_COMPONENT_VALID_UNTIL_NOT_AFTER_VALID_FROM,
        ),
    ],
)
def test_save_price_component_changes__model_constraints_are_checked(
    component_fields: dict[str, Any], message: str, code: str
) -> None:
    pricing_group = PricingGroupFactory.create()
    new = PriceComponentFactory.build(
        pricing_group=pricing_group, tax_level=TaxLevelFactory.create(), valid_from=JAN_1, **component_fields
    )

    with pytest.raises(ValidationError) as error:  # noqa: PT011
        save_price_component_changes(pricing_group=pricing_group, components=[new], deleted_component_pks=[])

    assert error_details(error.value) == [ErrorDetail(message, code=code)]
    assert not PriceComponent.objects.filter(pricing_group=pricing_group).exists()


def test_save_price_component_changes__free_component_cannot_allow_discount() -> None:
    pricing_group = PricingGroupFactory.create()
    new = PriceComponentFactory.build(
        pricing_group=pricing_group,
        tax_level=TaxLevelFactory.create(),
        amount=Decimal(0),
        can_apply_for_discount=True,
        valid_from=JAN_1,
    )

    with pytest.raises(ValidationError) as error:  # noqa: PT011
        save_price_component_changes(pricing_group=pricing_group, components=[new], deleted_component_pks=[])

    assert error_details(error.value) == [
        ErrorDetail(
            "A free price component cannot allow applying for a discount.",
            code=error_codes.PRICE_COMPONENT_DISCOUNT_WHEN_FREE,
        ),
    ]
    assert not PriceComponent.objects.filter(pricing_group=pricing_group).exists()


def test_save_price_component_changes__model_constraints_are_checked_for_changed_components() -> None:
    pricing_group = PricingGroupFactory.create()
    future = PriceComponentFactory.create(pricing_group=pricing_group, valid_from=MAR_1)

    future.amount = Decimal(-1)

    with pytest.raises(ValidationError) as error:  # noqa: PT011
        save_price_component_changes(pricing_group=pricing_group, components=[future], deleted_component_pks=[])

    assert error_details(error.value) == [
        ErrorDetail("Amount cannot be negative.", code=error_codes.PRICE_COMPONENT_AMOUNT_NEGATIVE),
    ]
    assert PriceComponent.objects.get(pk=future.pk).amount == Decimal(10)


# ── Price options ──


def test_save_price_component_changes__option_of_another_unit_group() -> None:
    pricing_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create())
    option = PriceOptionFactory.create(unit_group=UnitGroupFactory.create())
    new = PriceComponentFactory.build(
        pricing_group=pricing_group, tax_level=TaxLevelFactory.create(), price_option=option, valid_from=JAN_1
    )

    with pytest.raises(ValidationError) as error:  # noqa: PT011
        save_price_component_changes(pricing_group=pricing_group, components=[new], deleted_component_pks=[])

    assert error_details(error.value) == [
        ErrorDetail(
            "Price option must belong to the same unit group as the pricing group.",
            code=error_codes.PRICE_COMPONENT_OPTION_WRONG_UNIT_GROUP,
        ),
    ]
    assert not PriceComponent.objects.filter(pricing_group=pricing_group).exists()


def test_save_price_component_changes__own_group_cannot_use_options() -> None:
    pricing_group = PricingGroupFactory.create(unit_group=None)
    option = PriceOptionFactory.create()
    new = PriceComponentFactory.build(
        pricing_group=pricing_group, tax_level=TaxLevelFactory.create(), price_option=option, valid_from=JAN_1
    )

    with pytest.raises(ValidationError) as error:  # noqa: PT011
        save_price_component_changes(pricing_group=pricing_group, components=[new], deleted_component_pks=[])

    assert error_details(error.value) == [
        ErrorDetail(
            "Price option must belong to the same unit group as the pricing group.",
            code=error_codes.PRICE_COMPONENT_OPTION_WRONG_UNIT_GROUP,
        ),
    ]


def test_save_price_component_changes__inactive_option() -> None:
    unit_group = UnitGroupFactory.create()
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    option = PriceOptionFactory.create(unit_group=unit_group, is_active=False)
    new = PriceComponentFactory.build(
        pricing_group=pricing_group, tax_level=TaxLevelFactory.create(), price_option=option, valid_from=JAN_1
    )

    with pytest.raises(ValidationError) as error:  # noqa: PT011
        save_price_component_changes(pricing_group=pricing_group, components=[new], deleted_component_pks=[])

    assert error_details(error.value) == [
        ErrorDetail("Price option is not active.", code=error_codes.PRICE_COMPONENT_OPTION_INACTIVE),
    ]


def test_save_price_component_changes__existing_component_can_keep_an_inactive_option() -> None:
    unit_group = UnitGroupFactory.create()
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    option = PriceOptionFactory.create(unit_group=unit_group)
    active = PriceComponentFactory.create(pricing_group=pricing_group, price_option=option, valid_from=JAN_1)
    option.is_active = False
    option.save()

    active.valid_until = MAR_1
    new = PriceComponentFactory.build(
        pricing_group=pricing_group, tax_level=TaxLevelFactory.create(), price_option=None, valid_from=MAR_1
    )

    save_price_component_changes(pricing_group=pricing_group, components=[active, new], deleted_component_pks=[])

    assert PriceComponent.objects.get(pk=active.pk).valid_until == MAR_1


# ── Coverage ──


def test_save_price_component_changes__coverage_errors_save_nothing() -> None:
    pricing_group = PricingGroupFactory.create()
    active = PriceComponentFactory.create(pricing_group=pricing_group, valid_from=JAN_1)
    new = PriceComponentFactory.build(
        pricing_group=pricing_group, tax_level=TaxLevelFactory.create(), valid_from=APR_1, amount=Decimal(20)
    )

    active.valid_until = MAR_1

    with pytest.raises(ValidationError) as error:  # noqa: PT011
        save_price_component_changes(pricing_group=pricing_group, components=[active, new], deleted_component_pks=[])

    assert error_details(error.value) == [
        ErrorDetail(
            "Pricing group has no price from 2026-03-01 until 2026-04-01.",
            code=error_codes.PRICING_GROUP_COVERAGE_GAP,
        ),
    ]
    assert PriceComponent.objects.get(pk=active.pk).valid_until is None
    assert PriceComponent.objects.filter(pricing_group=pricing_group).count() == 1


def test_save_price_component_changes__coverage_includes_reservation_units() -> None:
    pricing_group = PricingGroupFactory.create()
    ReservationUnitPricingGroupFactory.create(pricing_group=pricing_group, begins=JAN_1)
    new = PriceComponentFactory.build(pricing_group=pricing_group, tax_level=TaxLevelFactory.create(), valid_from=MAR_1)

    with pytest.raises(ValidationError) as error:  # noqa: PT011
        save_price_component_changes(pricing_group=pricing_group, components=[new], deleted_component_pks=[])

    assert error_details(error.value) == [
        ErrorDetail(
            "A reservation unit uses the pricing group from 2026-01-01, but its prices begin on 2026-03-01.",
            code=error_codes.PRICING_GROUP_BEGINS_BEFORE_COMPONENTS,
        ),
    ]


# ── Sales items ──


def test_save_price_component_changes__sales_item_must_have_the_tax_level_of_the_component() -> None:
    pricing_group = PricingGroupFactory.create()
    new = PriceComponentFactory.build(
        pricing_group=pricing_group,
        tax_level=TaxLevelFactory.create(),
        sales_item=SalesItemFactory.create(),
        valid_from=JAN_1,
    )

    with pytest.raises(ValidationError) as error:  # noqa: PT011
        save_price_component_changes(pricing_group=pricing_group, components=[new], deleted_component_pks=[])

    assert error_details(error.value) == [
        ErrorDetail(
            "The tax level of the sales item must be the same as the tax level of the price component.",
            code=error_codes.PRICE_COMPONENT_SALES_ITEM_TAX_LEVEL_MISMATCH,
        ),
    ]
    assert not PriceComponent.objects.filter(pricing_group=pricing_group).exists()


def test_save_price_component_changes__paid_online_needs_sales_item() -> None:
    pricing_group = PricingGroupFactory.create()
    ReservationUnitPricingGroupFactory.create(
        pricing_group=pricing_group,
        begins=JAN_1,
        reservation_unit__name="Sali",
        reservation_unit__payment_type=PaymentType.ONLINE,
    )
    new = PriceComponentFactory.build(pricing_group=pricing_group, tax_level=TaxLevelFactory.create(), valid_from=JAN_1)

    with pytest.raises(ValidationError) as error:  # noqa: PT011
        save_price_component_changes(pricing_group=pricing_group, components=[new], deleted_component_pks=[])

    assert error_details(error.value) == [
        ErrorDetail(
            "Paid prices need a sales item, because these reservation units are paid online: Sali. "
            "Price components: new from 2026-01-01.",
            code=error_codes.PRICE_COMPONENT_SALES_ITEM_MISSING,
        ),
    ]
    assert not PriceComponent.objects.filter(pricing_group=pricing_group).exists()


def test_save_price_component_changes__paid_online_active_component_cannot_lose_sales_item() -> None:
    pricing_group = PricingGroupFactory.create()
    ReservationUnitPricingGroupFactory.create(
        pricing_group=pricing_group,
        begins=JAN_1,
        reservation_unit__name="Sali",
        reservation_unit__payment_type=PaymentType.ONLINE,
    )
    tax_level = TaxLevelFactory.create()
    sales_item = SalesItemFactory.create(tax_level=tax_level)
    active = PriceComponentFactory.create(
        pricing_group=pricing_group,
        tax_level=tax_level,
        sales_item=sales_item,
        valid_from=JAN_1,
    )

    active.sales_item = None

    with pytest.raises(ValidationError) as error:  # noqa: PT011
        save_price_component_changes(pricing_group=pricing_group, components=[active], deleted_component_pks=[])

    assert error_details(error.value) == [
        ErrorDetail(
            "Paid prices need a sales item, because these reservation units are paid online: Sali. "
            f"Price components: {active.pk} from 2026-01-01.",
            code=error_codes.PRICE_COMPONENT_SALES_ITEM_MISSING,
        ),
    ]
    assert PriceComponent.objects.get(pk=active.pk).sales_item == sales_item


def test_save_price_component_changes__paid_on_site_needs_no_sales_item() -> None:
    pricing_group = PricingGroupFactory.create()
    ReservationUnitPricingGroupFactory.create(
        pricing_group=pricing_group,
        begins=JAN_1,
        reservation_unit__payment_type=PaymentType.ON_SITE,
    )
    new = PriceComponentFactory.build(pricing_group=pricing_group, tax_level=TaxLevelFactory.create(), valid_from=JAN_1)

    save_price_component_changes(pricing_group=pricing_group, components=[new], deleted_component_pks=[])

    component = PriceComponent.objects.get(pricing_group=pricing_group)
    assert component.sales_item is None


# ── Application rounds ──


def test_save_price_component_changes__option_removed_from_open_application_round() -> None:
    unit_group = UnitGroupFactory.create()
    adults = PriceOptionFactory.create(unit_group=unit_group, name="Adults")
    juniors = PriceOptionFactory.create(unit_group=unit_group, name="Juniors")
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    adults_component = PriceComponentFactory.create(pricing_group=pricing_group, price_option=adults, valid_from=JAN_1)
    juniors_component = PriceComponentFactory.create(
        pricing_group=pricing_group,
        price_option=juniors,
        valid_from=JAN_1,
    )
    row = ReservationUnitPricingGroupFactory.create(pricing_group=pricing_group, begins=JAN_1)
    application_round = ApplicationRoundFactory.create(
        name="Kesä",
        reservation_units=[row.reservation_unit],
        application_period_begins_at=datetime.datetime(2026, 2, 1, tzinfo=datetime.UTC),
        application_period_ends_at=datetime.datetime(2026, 3, 1, tzinfo=datetime.UTC),
        reservation_period_begin_date=datetime.date(2026, 5, 1),
        reservation_period_end_date=datetime.date(2026, 8, 31),
    )

    juniors_component.valid_until = datetime.date(2026, 6, 1)

    with pytest.raises(ValidationError) as error:  # noqa: PT011
        save_price_component_changes(
            pricing_group=pricing_group,
            components=[adults_component, juniors_component],
            deleted_component_pks=[],
        )

    assert error_details(error.value) == [
        ErrorDetail(
            (
                f"Application round '{application_round.name}': "
                f"Reservation unit {row.reservation_unit.pk} has price options 'Adults' on 2026-06-01, "
                f"but reservation unit {row.reservation_unit.pk} has 'Adults', 'Juniors' on 2026-05-01. "
                "All reservation units must have the same price options for the whole reservation period."
            ),
            code=error_codes.APPLICATION_ROUND_PRICE_OPTIONS_INCONSISTENT,
        ),
        ErrorDetail(
            (
                f"Application round '{application_round.name}': "
                "The change removes price options 'Juniors' from the application round. "
                "Applicants can select them until the reservations of the round are made."
            ),
            code=error_codes.APPLICATION_ROUND_PRICE_OPTIONS_REMOVED,
        ),
    ]
    assert PriceComponent.objects.get(pk=juniors_component.pk).valid_until is None


def test_save_price_component_changes__active_option_changed_in_open_application_round() -> None:
    unit_group = UnitGroupFactory.create()
    adults = PriceOptionFactory.create(unit_group=unit_group, name="Adults")
    juniors = PriceOptionFactory.create(unit_group=unit_group, name="Juniors")
    seniors = PriceOptionFactory.create(unit_group=unit_group, name="Seniors")
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=pricing_group, price_option=adults, valid_from=JAN_1)
    juniors_component = PriceComponentFactory.create(
        pricing_group=pricing_group,
        price_option=juniors,
        valid_from=JAN_1,
    )
    row = ReservationUnitPricingGroupFactory.create(pricing_group=pricing_group, begins=JAN_1)
    application_round = ApplicationRoundFactory.create(
        name="Kesä",
        reservation_units=[row.reservation_unit],
        application_period_begins_at=datetime.datetime(2026, 2, 1, tzinfo=datetime.UTC),
        application_period_ends_at=datetime.datetime(2026, 3, 1, tzinfo=datetime.UTC),
        reservation_period_begin_date=datetime.date(2026, 5, 1),
        reservation_period_end_date=datetime.date(2026, 8, 31),
    )

    juniors_component.price_option = seniors

    with pytest.raises(ValidationError) as error:  # noqa: PT011
        save_price_component_changes(
            pricing_group=pricing_group,
            components=[juniors_component],
            deleted_component_pks=[],
        )

    assert error_details(error.value) == [
        ErrorDetail(
            (
                f"Application round '{application_round.name}': "
                "The change removes price options 'Juniors' from the application round. "
                "Applicants can select them until the reservations of the round are made."
            ),
            code=error_codes.APPLICATION_ROUND_PRICE_OPTIONS_REMOVED,
        ),
    ]
    assert PriceComponent.objects.get(pk=juniors_component.pk).price_option == juniors


def test_save_price_component_changes__own_group_in_inconsistent_application_round() -> None:
    unit_group = UnitGroupFactory.create()
    adults = PriceOptionFactory.create(unit_group=unit_group)
    shared_group = PricingGroupFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=shared_group, price_option=adults, valid_from=JAN_1)
    shared_row = ReservationUnitPricingGroupFactory.create(pricing_group=shared_group, begins=JAN_1)

    own_group = PricingGroupFactory.create(unit_group=None)
    own_component = PriceComponentFactory.create(pricing_group=own_group, valid_from=JAN_1)
    own_row = ReservationUnitPricingGroupFactory.create(pricing_group=own_group, begins=JAN_1)

    ApplicationRoundFactory.create(
        reservation_units=[shared_row.reservation_unit, own_row.reservation_unit],
        application_period_begins_at=datetime.datetime(2026, 2, 1, tzinfo=datetime.UTC),
        application_period_ends_at=datetime.datetime(2026, 3, 1, tzinfo=datetime.UTC),
        reservation_period_begin_date=datetime.date(2026, 5, 1),
        reservation_period_end_date=datetime.date(2026, 8, 31),
    )

    own_component.valid_until = MAR_1
    new = PriceComponentFactory.build(
        pricing_group=own_group,
        valid_from=MAR_1,
        amount=Decimal(20),
        tax_level=own_component.tax_level,
    )

    save_price_component_changes(pricing_group=own_group, components=[own_component, new], deleted_component_pks=[])

    components = list(PriceComponent.objects.filter(pricing_group=own_group).order_by("valid_from"))
    assert [component.amount for component in components] == [Decimal(10), Decimal(20)]
