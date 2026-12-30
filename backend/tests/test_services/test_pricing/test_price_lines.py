import datetime
from decimal import Decimal
from typing import TYPE_CHECKING
from unittest import mock

import pytest
from auditlog.models import LogEntry
from auditlog.registry import auditlog
from whenever import Instant

from tilavarauspalvelu.enums import PriceComponentKind, PriceUnit
from tilavarauspalvelu.exceptions import MissingValueError, PriceCalculationError
from tilavarauspalvelu.models import Reservation, ReservationPriceLine
from tilavarauspalvelu.services.pricing.price_calculation import load_pricing_data
from tilavarauspalvelu.services.pricing.price_lines import (
    build_price_lines,
    build_price_lines_with_data,
    set_price_line_taxes,
    set_reservation_price_lines,
)
from utils.date_utils import local_datetime

from tests.factories import (
    PriceComponentFactory,
    PriceOptionFactory,
    PricingGroupFactory,
    ReservationFactory,
    ReservationPriceLineFactory,
    ReservationUnitFactory,
    ReservationUnitPricingGroupFactory,
    SalesItemFactory,
    TaxLevelFactory,
    TaxLevelRateFactory,
    UnitGroupFactory,
)
from tests.helpers import exact, freeze_time

if TYPE_CHECKING:
    from collections.abc import Generator

    from pytest_django import DjangoAssertNumQueries, Settings

    from tilavarauspalvelu.models import TaxLevel

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


# ── Helpers ──


JAN_1 = datetime.date(2026, 1, 1)
MAR_1 = datetime.date(2026, 3, 1)


def create_tax_level_with_rate_change() -> TaxLevel:
    """A tax level with the rate 24 % until March 1st 2026 and 25.5 % after it."""
    tax_level = TaxLevelFactory.create(rates=[])
    TaxLevelRateFactory.create(tax_level=tax_level, begins=datetime.date(2000, 1, 1), percentage=Decimal(24))
    TaxLevelRateFactory.create(tax_level=tax_level, begins=MAR_1, percentage=Decimal("25.5"))
    return tax_level


@pytest.fixture
def price_line_audit_logging(settings: Settings) -> Generator[None]:
    """Register price lines for audit logging, and unregister them after the test."""
    settings.AUDIT_LOGGING_ENABLED = True
    auditlog.register(ReservationPriceLine)
    try:
        yield
    finally:
        auditlog.unregister(ReservationPriceLine)


# ── Build price lines ──


@freeze_time("2026-02-15T12:00:00+02:00")
def test_build_price_lines__hourly_price() -> None:
    reservation_unit = ReservationUnitFactory.create()
    pricing_group = PricingGroupFactory.create()
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=pricing_group,
        begins=JAN_1,
    )
    tax_level = create_tax_level_with_rate_change()
    sales_item = SalesItemFactory.create(tax_level=tax_level)
    component = PriceComponentFactory.create(
        pricing_group=pricing_group,
        valid_from=JAN_1,
        amount=Decimal(10),
        price_unit=PriceUnit.PER_HOUR,
        tax_level=tax_level,
        sales_item=sales_item,
    )

    # The reservation is after the rate change, but the line gets today's rate.
    result = build_price_lines(
        reservation_unit=reservation_unit,
        price_option=None,
        begin=Instant(local_datetime(2026, 3, 10, 10)),
        end=Instant(local_datetime(2026, 3, 10, 11, 30)),
    )

    assert len(result.lines) == 1
    line = result.lines[0]
    assert line.pk is None
    assert line.price_component == component
    assert line.description_fi == ""
    assert line.description_en == ""
    assert line.description_sv == ""
    assert line.material_price_description_fi == ""
    assert line.material_price_description_en == ""
    assert line.material_price_description_sv == ""
    assert line.quantity == Decimal("1.5")
    assert line.price_unit == PriceUnit.PER_HOUR
    assert line.can_apply_for_discount is False
    assert line.unit_amount == Decimal(10)
    assert line.amount_before_adjustment == Decimal("15.00")
    assert line.adjustment_percentage == Decimal(0)
    assert line.amount == Decimal("15.00")
    assert line.override_amount is None
    assert line.sales_item == sales_item
    assert line.tax_level == tax_level
    assert line.tax_percentage == Decimal(24)
    assert line.vat_code == ""
    assert line.payment_product is None
    assert result.calculation.total == Decimal("15.00")


def test_build_price_lines__price_change_during_reservation_gives_two_lines() -> None:
    reservation_unit = ReservationUnitFactory.create()
    pricing_group = PricingGroupFactory.create()
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=pricing_group,
        begins=JAN_1,
    )
    old_component = PriceComponentFactory.create(
        pricing_group=pricing_group,
        valid_from=JAN_1,
        valid_until=MAR_1,
        amount=Decimal(10),
        price_unit=PriceUnit.PER_HOUR,
    )
    new_component = PriceComponentFactory.create(
        pricing_group=pricing_group,
        valid_from=MAR_1,
        amount=Decimal(20),
        price_unit=PriceUnit.PER_HOUR,
    )

    result = build_price_lines(
        reservation_unit=reservation_unit,
        price_option=None,
        begin=Instant(local_datetime(2026, 2, 28, 22)),
        end=Instant(local_datetime(2026, 3, 1, 1)),
    )

    assert len(result.lines) == 2
    assert result.lines[0].price_component == old_component
    assert result.lines[0].quantity == Decimal(2)
    assert result.lines[0].amount == Decimal("20.00")
    assert result.lines[1].price_component == new_component
    assert result.lines[1].quantity == Decimal(1)
    assert result.lines[1].amount == Decimal("20.00")


@freeze_time("2026-02-15T12:00:00+02:00")
def test_build_price_lines__surcharge_gets_its_own_line_with_its_own_tax_level_and_sales_item() -> None:
    reservation_unit = ReservationUnitFactory.create()
    pricing_group = PricingGroupFactory.create()
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=pricing_group,
        begins=JAN_1,
    )
    base_tax_level = TaxLevelFactory.create(rates=[])
    TaxLevelRateFactory.create(tax_level=base_tax_level, begins=JAN_1, percentage=Decimal(10))
    base_sales_item = SalesItemFactory.create(tax_level=base_tax_level)
    base = PriceComponentFactory.create(
        pricing_group=pricing_group,
        valid_from=JAN_1,
        amount=Decimal(10),
        price_unit=PriceUnit.PER_HOUR,
        tax_level=base_tax_level,
        sales_item=base_sales_item,
    )
    surcharge_tax_level = TaxLevelFactory.create(rates=[])
    TaxLevelRateFactory.create(tax_level=surcharge_tax_level, begins=JAN_1, percentage=Decimal("25.5"))
    surcharge_sales_item = SalesItemFactory.create(tax_level=surcharge_tax_level)
    surcharge = PriceComponentFactory.create(
        pricing_group=pricing_group,
        kind=PriceComponentKind.SURCHARGE,
        valid_from=JAN_1,
        amount=Decimal(4),
        price_unit=PriceUnit.PER_HOUR,
        tax_level=surcharge_tax_level,
        sales_item=surcharge_sales_item,
    )

    result = build_price_lines(
        reservation_unit=reservation_unit,
        price_option=None,
        begin=Instant(local_datetime(2026, 3, 10, 10)),
        end=Instant(local_datetime(2026, 3, 10, 12)),
    )

    assert [line.price_component for line in result.lines] == [base, surcharge]
    assert [line.amount for line in result.lines] == [Decimal("20.00"), Decimal("8.00")]
    assert [line.tax_level for line in result.lines] == [base_tax_level, surcharge_tax_level]
    assert [line.tax_percentage for line in result.lines] == [Decimal(10), Decimal("25.5")]
    assert [line.sales_item for line in result.lines] == [base_sales_item, surcharge_sales_item]
    assert result.calculation.total == Decimal("28.00")


def test_build_price_lines__description_from_price_option() -> None:
    reservation_unit = ReservationUnitFactory.create()
    unit_group = UnitGroupFactory.create()
    pricing_group = PricingGroupFactory.create(unit_group=unit_group)
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=pricing_group,
        begins=JAN_1,
    )
    option = PriceOptionFactory.create(
        unit_group=unit_group,
        name_fi="Aikuiset",
        name_en="Adults",
        name_sv="Vuxna",
    )
    other_option = PriceOptionFactory.create(unit_group=unit_group)
    PriceComponentFactory.create(pricing_group=pricing_group, valid_from=JAN_1, price_option=option)
    PriceComponentFactory.create(pricing_group=pricing_group, valid_from=JAN_1, price_option=other_option)

    result = build_price_lines(
        reservation_unit=reservation_unit,
        price_option=option,
        begin=Instant(local_datetime(2026, 2, 1, 10)),
        end=Instant(local_datetime(2026, 2, 1, 11)),
    )

    assert len(result.lines) == 1
    assert result.lines[0].description_fi == "Aikuiset"
    assert result.lines[0].description_en == "Adults"
    assert result.lines[0].description_sv == "Vuxna"


def test_build_price_lines__material_price_description_from_price_component() -> None:
    reservation_unit = ReservationUnitFactory.create()
    pricing_group = PricingGroupFactory.create()
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=pricing_group,
        begins=JAN_1,
    )
    PriceComponentFactory.create(
        pricing_group=pricing_group,
        valid_from=JAN_1,
        material_price_description_fi="Materiaalit",
        material_price_description_en="Materials",
        material_price_description_sv="Material",
    )

    result = build_price_lines(
        reservation_unit=reservation_unit,
        price_option=None,
        begin=Instant(local_datetime(2026, 2, 1, 10)),
        end=Instant(local_datetime(2026, 2, 1, 11)),
    )

    assert len(result.lines) == 1
    assert result.lines[0].material_price_description_fi == "Materiaalit"
    assert result.lines[0].material_price_description_en == "Materials"
    assert result.lines[0].material_price_description_sv == "Material"


def test_build_price_lines__discount_flag_from_price_component() -> None:
    reservation_unit = ReservationUnitFactory.create()
    pricing_group = PricingGroupFactory.create()
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=pricing_group,
        begins=JAN_1,
    )
    PriceComponentFactory.create(pricing_group=pricing_group, valid_from=JAN_1, can_apply_for_discount=True)

    result = build_price_lines(
        reservation_unit=reservation_unit,
        price_option=None,
        begin=Instant(local_datetime(2026, 2, 1, 10)),
        end=Instant(local_datetime(2026, 2, 1, 11)),
    )

    assert len(result.lines) == 1
    assert result.lines[0].can_apply_for_discount is True


def test_build_price_lines__no_pricing_group() -> None:
    reservation_unit = ReservationUnitFactory.create()

    msg = "Reservation unit has no pricing group on 2026-02-01."
    with pytest.raises(PriceCalculationError, match=exact(msg)):
        build_price_lines(
            reservation_unit=reservation_unit,
            price_option=None,
            begin=Instant(local_datetime(2026, 2, 1, 10)),
            end=Instant(local_datetime(2026, 2, 1, 11)),
        )


@freeze_time("2026-02-15T12:00:00+02:00")
def test_build_price_lines__tax_level_without_rate_today() -> None:
    reservation_unit = ReservationUnitFactory.create()
    pricing_group = PricingGroupFactory.create()
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=pricing_group,
        begins=JAN_1,
    )
    tax_level = TaxLevelFactory.create(name="Future", rates=[])
    TaxLevelRateFactory.create(tax_level=tax_level, begins=datetime.date(2100, 1, 1), percentage=Decimal(24))
    PriceComponentFactory.create(pricing_group=pricing_group, valid_from=JAN_1, tax_level=tax_level)

    msg = "Tax level 'Future' has no rate on 2026-02-15."
    with pytest.raises(PriceCalculationError, match=exact(msg)):
        build_price_lines(
            reservation_unit=reservation_unit,
            price_option=None,
            begin=Instant(local_datetime(2026, 3, 10, 10)),
            end=Instant(local_datetime(2026, 3, 10, 11)),
        )


@freeze_time("2026-02-15T12:00:00+02:00")
def test_build_price_lines_with_data__makes_no_queries(django_assert_num_queries: DjangoAssertNumQueries) -> None:
    reservation_unit = ReservationUnitFactory.create()
    pricing_group = PricingGroupFactory.create()
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=pricing_group,
        begins=JAN_1,
    )
    tax_level = create_tax_level_with_rate_change()
    sales_item = SalesItemFactory.create(tax_level=tax_level)
    PriceComponentFactory.create(
        pricing_group=pricing_group,
        valid_from=JAN_1,
        amount=Decimal(10),
        tax_level=tax_level,
        sales_item=sales_item,
    )

    pricing_data = load_pricing_data(reservation_unit_pks=[reservation_unit.pk])

    with django_assert_num_queries(0):
        result = build_price_lines_with_data(
            pricing_data=pricing_data,
            reservation_unit=reservation_unit,
            price_option=None,
            begin=Instant(local_datetime(2026, 3, 10, 10)),
            end=Instant(local_datetime(2026, 3, 10, 11)),
        )
        line = result.lines[0]
        assert line.sales_item == sales_item
        assert line.tax_level == tax_level

    assert line.tax_percentage == Decimal(24)


# ── Set reservation price lines ──


def test_set_reservation_price_lines__saves_lines_and_price() -> None:
    reservation_unit = ReservationUnitFactory.create()
    pricing_group = PricingGroupFactory.create()
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=pricing_group,
        begins=JAN_1,
    )
    component = PriceComponentFactory.create(
        pricing_group=pricing_group,
        valid_from=JAN_1,
        amount=Decimal(10),
        price_unit=PriceUnit.PER_HOUR,
    )
    reservation = ReservationFactory.create(
        reservation_unit=reservation_unit,
        begins_at=local_datetime(2026, 2, 1, 10),
        ends_at=local_datetime(2026, 2, 1, 12),
    )

    set_reservation_price_lines(reservation=reservation, price_option=None)

    reservation = Reservation.objects.get(pk=reservation.pk)
    assert reservation.total_price == Decimal("20.00")
    assert reservation.total_price_without_overrides == Decimal("20.00")

    lines = list(reservation.price_lines.all())
    assert len(lines) == 1
    assert lines[0].price_component == component
    assert lines[0].quantity == Decimal(2)
    assert lines[0].amount == Decimal("20.00")


def test_set_reservation_price_lines__replaces_old_lines() -> None:
    reservation_unit = ReservationUnitFactory.create()
    pricing_group = PricingGroupFactory.create()
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=pricing_group,
        begins=JAN_1,
    )
    PriceComponentFactory.create(
        pricing_group=pricing_group,
        valid_from=JAN_1,
        amount=Decimal(10),
        price_unit=PriceUnit.PER_HOUR,
    )
    reservation = ReservationFactory.create(
        reservation_unit=reservation_unit,
        begins_at=local_datetime(2026, 2, 1, 10),
        ends_at=local_datetime(2026, 2, 1, 11),
    )
    old_line = ReservationPriceLineFactory.create(
        reservation=reservation,
        amount=Decimal(50),
        override_amount=Decimal(0),
    )

    set_reservation_price_lines(reservation=reservation, price_option=None)

    assert ReservationPriceLine.objects.filter(pk=old_line.pk).exists() is False

    reservation = Reservation.objects.get(pk=reservation.pk)
    assert reservation.total_price == Decimal("10.00")
    assert reservation.total_price_without_overrides == Decimal("10.00")

    lines = list(reservation.price_lines.all())
    assert len(lines) == 1
    assert lines[0].override_amount is None


def test_set_reservation_price_lines__nothing_changes_on_calculation_error() -> None:
    reservation_unit = ReservationUnitFactory.create()
    reservation = ReservationFactory.create(
        reservation_unit=reservation_unit,
        begins_at=local_datetime(2026, 2, 1, 10),
        ends_at=local_datetime(2026, 2, 1, 11),
    )
    old_line = ReservationPriceLineFactory.create(reservation=reservation, amount=Decimal(30))

    with pytest.raises(PriceCalculationError, match=exact("Reservation unit has no pricing group on 2026-02-01.")):
        set_reservation_price_lines(reservation=reservation, price_option=None)

    assert ReservationPriceLine.objects.filter(pk=old_line.pk).exists() is True

    reservation = Reservation.objects.get(pk=reservation.pk)
    assert reservation.total_price == Decimal(30)
    assert reservation.total_price_without_overrides == Decimal(30)


@pytest.mark.usefixtures("price_line_audit_logging")
def test_set_reservation_price_lines__writes_audit_log() -> None:
    reservation_unit = ReservationUnitFactory.create()
    pricing_group = PricingGroupFactory.create()
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=pricing_group,
        begins=JAN_1,
    )
    PriceComponentFactory.create(
        pricing_group=pricing_group,
        valid_from=JAN_1,
        amount=Decimal(10),
        price_unit=PriceUnit.PER_HOUR,
    )
    reservation = ReservationFactory.create(
        reservation_unit=reservation_unit,
        begins_at=local_datetime(2026, 2, 1, 10),
        ends_at=local_datetime(2026, 2, 1, 11),
    )
    old_line = ReservationPriceLineFactory.create(reservation=reservation, amount=Decimal(50))

    set_reservation_price_lines(reservation=reservation, price_option=None)

    new_line = reservation.price_lines.get()

    new_line_entries = LogEntry.objects.get_for_object(new_line)
    assert list(new_line_entries.values_list("action", flat=True)) == [LogEntry.Action.CREATE]
    assert new_line_entries.get().changes["amount"] == ["None", "10.00"]

    old_line_entries = LogEntry.objects.get_for_object(old_line).order_by("pk")
    assert list(old_line_entries.values_list("action", flat=True)) == [
        LogEntry.Action.CREATE,
        LogEntry.Action.DELETE,
    ]


# ── Set price line taxes ──


def test_set_price_line_taxes__rate_on_the_given_date() -> None:
    tax_level = create_tax_level_with_rate_change()
    reservation = ReservationFactory.create()
    line = ReservationPriceLineFactory.create(
        reservation=reservation,
        tax_level=tax_level,
        tax_percentage=Decimal(24),
        amount=Decimal(10),
    )

    set_price_line_taxes(reservation=reservation, on_date=MAR_1)

    line.refresh_from_db()
    assert line.tax_percentage == Decimal("25.5")
    assert line.amount == Decimal(10)


@pytest.mark.usefixtures("price_line_audit_logging")
def test_set_price_line_taxes__writes_audit_log() -> None:
    tax_level = create_tax_level_with_rate_change()
    reservation = ReservationFactory.create()
    line = ReservationPriceLineFactory.create(
        reservation=reservation,
        tax_level=tax_level,
        tax_percentage=Decimal(24),
        amount=Decimal(10),
    )

    set_price_line_taxes(reservation=reservation, on_date=MAR_1)

    entries = LogEntry.objects.get_for_object(line).filter(action=LogEntry.Action.UPDATE)
    assert list(entries.values_list("changes", flat=True)) == [{"tax_percentage": ["24.00", "25.50"]}]


def test_set_price_line_taxes__reservation_without_lines() -> None:
    reservation = ReservationFactory.create()

    set_price_line_taxes(reservation=reservation, on_date=MAR_1)

    assert not ReservationPriceLine.objects.exists()


@freeze_time("2026-03-01T12:00:00+02:00")
@mock.patch("tilavarauspalvelu.models.reservation.actions.create_mock_verkkokauppa_order")
def test_create_order_in_verkkokauppa__sets_price_line_taxes_on_the_order_date(
    create_mock_order: mock.MagicMock,
    settings: Settings,
) -> None:
    settings.MOCK_VERKKOKAUPPA_API_ENABLED = True
    tax_level = create_tax_level_with_rate_change()
    reservation = ReservationFactory.create()
    line = ReservationPriceLineFactory.create(reservation=reservation, tax_level=tax_level, tax_percentage=Decimal(24))

    reservation.actions.create_order_in_verkkokauppa()

    assert create_mock_order.called is True

    line.refresh_from_db()
    assert line.tax_percentage == Decimal("25.5")


def test_create_order_in_verkkokauppa__paid_price_line_has_no_payment_product(settings: Settings) -> None:
    settings.MOCK_VERKKOKAUPPA_API_ENABLED = False
    reservation = ReservationFactory.create()
    ReservationPriceLineFactory.create(reservation=reservation, amount=Decimal(10))

    with pytest.raises(MissingValueError, match=exact("A paid price line of an order has a payment product.")):
        reservation.actions.create_order_in_verkkokauppa()

    line = ReservationPriceLine.objects.get(reservation=reservation)
    assert line.payment_product is None
