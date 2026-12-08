from typing import TYPE_CHECKING

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

from tests.factories import PriceComponentFactory, ReservationPriceLineFactory

if TYPE_CHECKING:
    from django.db.migrations.state import StateApps

BEFORE_MIGRATION = ("tilavarauspalvelu", "0202_unit_group_price_option_pricing_flags")
AFTER_MIGRATION = ("tilavarauspalvelu", "0203_reservation_price_line_can_apply_for_discount")

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


# ── Helpers ──


def migrate_to(target: tuple[str, str]) -> StateApps:
    """Migrate the database to the given migration and return the models of that state."""
    # A schema change fails while the test transaction has pending checks for foreign keys.
    with connection.cursor() as cursor:
        cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")

    executor = MigrationExecutor(connection)
    executor.migrate([target])
    executor.loader.build_graph()
    return executor.loader.project_state([target]).apps


# ── Forward ──


def test_reservation_price_line_can_apply_for_discount__copies_flag_from_component() -> None:
    discount_component = PriceComponentFactory.create(can_apply_for_discount=True)
    other_component = PriceComponentFactory.create(can_apply_for_discount=False)
    discount_line = ReservationPriceLineFactory.create(price_component=discount_component)
    other_line = ReservationPriceLineFactory.create(price_component=other_component)
    line_without_component = ReservationPriceLineFactory.create(price_component=None)

    migrate_to(BEFORE_MIGRATION)
    apps = migrate_to(AFTER_MIGRATION)

    ReservationPriceLine = apps.get_model("tilavarauspalvelu", "ReservationPriceLine")
    price_lines = ReservationPriceLine.objects.order_by("pk").values_list("pk", "can_apply_for_discount")
    assert list(price_lines) == [
        (discount_line.pk, True),
        (other_line.pk, False),
        (line_without_component.pk, False),
    ]
