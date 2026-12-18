import datetime

import pytest
from rest_framework.exceptions import ErrorDetail, ValidationError

from tilavarauspalvelu.enums import PaymentType
from tilavarauspalvelu.models import ReservationUnit, ReservationUnitPricingGroup
from tilavarauspalvelu.services.pricing.schedule import ScheduledPricingGroup, save_pricing_group_schedule
from tilavarauspalvelu.typing import error_codes
from utils.date_utils import local_date

from tests.factories import (
    PriceComponentFactory,
    PricingGroupFactory,
    ReservationUnitFactory,
    UnitFactory,
    UnitGroupFactory,
)

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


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
    with pytest.raises(ValidationError) as error:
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
