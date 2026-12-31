import datetime
from typing import TYPE_CHECKING

import pytest
from auditlog.models import LogEntry
from auditlog.registry import auditlog
from rest_framework.exceptions import ErrorDetail, ValidationError

from tilavarauspalvelu.enums import PaymentType
from tilavarauspalvelu.models import PricingGroup, ReservationUnit, ReservationUnitPricingGroup
from tilavarauspalvelu.services.pricing.schedule import ScheduledPricingGroup, save_pricing_group_schedule
from tilavarauspalvelu.typing import error_codes
from utils.date_utils import local_date

from tests.factories import (
    PriceComponentFactory,
    PricingGroupFactory,
    ReservationUnitFactory,
    ReservationUnitPricingGroupFactory,
    UnitFactory,
    UnitGroupFactory,
)

if TYPE_CHECKING:
    from collections.abc import Generator

    from pytest_django import Settings

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


# ── Helpers ──


@pytest.fixture
def pricing_group_audit_logging(settings: Settings) -> Generator[None]:
    """Register pricing groups and their rows for audit logging, and unregister them after the test."""
    settings.AUDIT_LOGGING_ENABLED = True
    auditlog.register(PricingGroup)
    auditlog.register(ReservationUnitPricingGroup)
    try:
        yield
    finally:
        auditlog.unregister(ReservationUnitPricingGroup)
        auditlog.unregister(PricingGroup)


# ── Removed rows ──


@pytest.mark.usefixtures("pricing_group_audit_logging")
def test_save_pricing_group_schedule__removed_row_and_unused_own_group_get_audit_log_entries() -> None:
    reservation_unit = ReservationUnitFactory.create_paid_on_site(unit=UnitFactory.create())
    future_own_group = PricingGroupFactory.create(unit_group=None)
    future_row = ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=future_own_group,
        begins=local_date() + datetime.timedelta(days=30),
    )

    save_pricing_group_schedule(reservation_unit=reservation_unit, scheduled_pricing_groups=[])

    assert not ReservationUnitPricingGroup.objects.filter(pk=future_row.pk).exists()
    assert not PricingGroup.objects.filter(pk=future_own_group.pk).exists()

    row_entries = LogEntry.objects.get_for_object(future_row).filter(action=LogEntry.Action.DELETE)
    assert row_entries.count() == 1
    group_entries = LogEntry.objects.get_for_object(future_own_group).filter(action=LogEntry.Action.DELETE)
    assert group_entries.count() == 1


# ── Sales items ──


def test_save_pricing_group_schedule__uses_saved_payment_type() -> None:
    reservation_unit = ReservationUnitFactory.create_paid_on_site(unit=UnitFactory.create(), name="Sauna")
    shared_group = PricingGroupFactory.create(unit_group=UnitGroupFactory.create(units=[reservation_unit.unit]))
    component = PriceComponentFactory.create(
        pricing_group=shared_group,
        valid_from=datetime.date(2021, 1, 1),
        sales_item=None,
    )

    loaded_reservation_unit = ReservationUnit.objects.get(pk=reservation_unit.pk)
    ReservationUnit.objects.filter(pk=reservation_unit.pk).update(payment_type=PaymentType.ONLINE)

    scheduled_pricing_group = ScheduledPricingGroup(
        pricing_group=shared_group,
        begins=local_date() + datetime.timedelta(days=30),
    )
    with pytest.raises(ValidationError) as error:  # noqa: PT011
        save_pricing_group_schedule(
            reservation_unit=loaded_reservation_unit,
            scheduled_pricing_groups=[scheduled_pricing_group],
        )

    assert error.value.detail == [
        ErrorDetail(
            (
                "Paid prices need a sales item, because these reservation units are paid online: Sauna. "
                f"Price components: {component.pk} from 2021-01-01."
            ),
            code=error_codes.PRICE_COMPONENT_SALES_ITEM_MISSING,
        )
    ]
    assert ReservationUnitPricingGroup.objects.filter(reservation_unit=reservation_unit).count() == 1
