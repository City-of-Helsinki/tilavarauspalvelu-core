import datetime
import itertools
from decimal import Decimal
from typing import Any

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from graphene_django_extensions.testing.utils import parametrize_helper

from tilavarauspalvelu.enums import (
    AccessType,
    AuthenticationType,
    PaymentType,
    PriceUnit,
    ReservationKind,
    ReservationStartInterval,
)
from tilavarauspalvelu.models import ReservationUnit, Space
from tilavarauspalvelu.services.export import ReservationUnitExporter
from utils.date_utils import DEFAULT_TIMEZONE, local_datetime_string, local_timedelta_string

from tests.factories import ReservationUnitFactory, SpaceFactory

from .helpers import Missing, MissingParams, mock_csv_writer

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


def test_reservation_unit_export__multiple() -> None:
    # given:
    # - There are two "complete"/"full" reservation units in the system
    reservation_units = ReservationUnitFactory.create_batch(
        2,
        reservation_begins_at=datetime.datetime(2022, 1, 1, tzinfo=DEFAULT_TIMEZONE),
        reservation_ends_at=datetime.datetime(2022, 2, 1, tzinfo=DEFAULT_TIMEZONE),
        spaces__name="Space",
        resources__name="Resource",
        intended_uses__name="Purpose",
        equipments__name="Equipment",
        payment_terms__name="Payment terms",
        cancellation_terms__name="Cancellation terms",
        service_specific_terms__name="Service specific terms",
        pricing_terms__name="Pricing terms",
        cancellation_rule__name="Cancellation rule",
        reservation_unit_type__name="Normal",
        own_price__amount=Decimal(20),
        payment_type=PaymentType.ONLINE,
        own_price__material_price_description="Material price description",
        access_types__access_type=AccessType.UNRESTRICTED,
    )

    # when:
    # - The exporter is run for all reservation units
    exporter = ReservationUnitExporter()
    with mock_csv_writer() as mock_writer:
        exporter.write_csv()

    # then:
    # - the writes contain the expected data
    writes = mock_writer.get_writes()

    assert len(writes) == 3, writes

    headers = [list(row.as_row()) for row in exporter.get_header_rows()]
    assert writes[0] == headers[0]

    index = itertools.count()
    row_2 = writes[1]
    reservation_unit_1: ReservationUnit = reservation_units[0]
    interval = ReservationStartInterval(reservation_unit_1.reservation_start_interval)

    # asserts on individual lines since it's easier to debug
    assert row_2[next(index)] == reservation_unit_1.id
    assert row_2[next(index)] == reservation_unit_1.name
    assert row_2[next(index)] == reservation_unit_1.name_fi
    assert row_2[next(index)] == reservation_unit_1.name_en
    assert row_2[next(index)] == reservation_unit_1.name_sv
    assert row_2[next(index)] == reservation_unit_1.description
    assert row_2[next(index)] == reservation_unit_1.description_fi
    assert row_2[next(index)] == reservation_unit_1.description_en
    assert row_2[next(index)] == reservation_unit_1.description_sv
    assert row_2[next(index)] == "Normal"
    assert row_2[next(index)] == reservation_unit_1.notes_when_applying
    assert row_2[next(index)] == reservation_unit_1.notes_when_applying_fi
    assert row_2[next(index)] == reservation_unit_1.notes_when_applying_en
    assert row_2[next(index)] == reservation_unit_1.notes_when_applying_sv
    assert row_2[next(index)] == "Service specific terms"
    assert row_2[next(index)] == (reservation_unit_1.unit.tprek_id or "")
    assert row_2[next(index)] == (reservation_unit_1.unit.name or "")
    assert row_2[next(index)] == reservation_unit_1.contact_information
    assert row_2[next(index)] == reservation_unit_1.is_draft
    assert row_2[next(index)] == reservation_unit_1.publish_begins_at
    assert row_2[next(index)] == reservation_unit_1.publish_ends_at
    assert row_2[next(index)] == "Space"
    assert row_2[next(index)] == "Resource"
    assert row_2[next(index)] == "Payment terms"
    assert row_2[next(index)] == "Cancellation terms"
    assert row_2[next(index)] == "Pricing terms"
    assert row_2[next(index)] == "Cancellation rule"
    assert row_2[next(index)] == PriceUnit.PER_HOUR
    assert row_2[next(index)] == Decimal(20)
    assert row_2[next(index)] == Decimal(20)
    assert row_2[next(index)] == "25.50%"
    assert row_2[next(index)] == "Material price description"
    assert row_2[next(index)] == local_datetime_string(datetime.datetime(2022, 1, 1, tzinfo=DEFAULT_TIMEZONE))
    assert row_2[next(index)] == local_datetime_string(datetime.datetime(2022, 2, 1, tzinfo=DEFAULT_TIMEZONE))
    assert row_2[next(index)] == reservation_unit_1.reservation_form
    assert row_2[next(index)] == reservation_unit_1.require_reservation_handling
    assert row_2[next(index)] == AuthenticationType(reservation_unit_1.authentication).label
    assert row_2[next(index)] == ReservationKind(reservation_unit_1.reservation_kind).label
    assert row_2[next(index)] == AccessType.UNRESTRICTED.label
    assert row_2[next(index)] == PaymentType.ONLINE.label
    assert row_2[next(index)] is False
    assert row_2[next(index)] == reservation_unit_1.reservation_pending_instructions_fi
    assert row_2[next(index)] == reservation_unit_1.reservation_pending_instructions_sv
    assert row_2[next(index)] == reservation_unit_1.reservation_pending_instructions_en
    assert row_2[next(index)] == reservation_unit_1.reservation_confirmed_instructions_fi
    assert row_2[next(index)] == reservation_unit_1.reservation_confirmed_instructions_sv
    assert row_2[next(index)] == reservation_unit_1.reservation_confirmed_instructions_en
    assert row_2[next(index)] == reservation_unit_1.reservation_cancelled_instructions_fi
    assert row_2[next(index)] == reservation_unit_1.reservation_cancelled_instructions_sv
    assert row_2[next(index)] == reservation_unit_1.reservation_cancelled_instructions_en
    assert row_2[next(index)] == reservation_unit_1.max_reservation_duration
    assert row_2[next(index)] == reservation_unit_1.min_reservation_duration
    assert row_2[next(index)] == reservation_unit_1.max_persons
    assert row_2[next(index)] == reservation_unit_1.min_persons
    assert row_2[next(index)] == reservation_unit_1.surface_area
    assert row_2[next(index)] == (local_timedelta_string(reservation_unit_1.buffer_time_before) or None)
    assert row_2[next(index)] == (local_timedelta_string(reservation_unit_1.buffer_time_after) or None)
    assert row_2[next(index)] == reservation_unit_1.origin_hauki_resource_id
    assert row_2[next(index)] == local_timedelta_string(interval.as_timedelta)
    assert row_2[next(index)] == reservation_unit_1.reservations_max_days_before
    assert row_2[next(index)] == reservation_unit_1.reservations_min_days_before
    assert row_2[next(index)] == reservation_unit_1.max_reservations_per_user
    assert row_2[next(index)] == reservation_unit_1.is_archived
    assert row_2[next(index)] == "Purpose"
    assert row_2[next(index)] == "Equipment"
    assert row_2[next(index)] == reservation_unit_1.publishing_state
    assert row_2[next(index)] == reservation_unit_1.reservation_state
    assert row_2[next(index)] == local_datetime_string(reservation_unit_1.updated_at)

    # No need to test the second item so thoroughly
    assert writes[2][0] == reservation_units[1].id


@pytest.mark.parametrize(
    **parametrize_helper(
        {
            "Missing Spaces": MissingParams(
                missing=Missing(deleted=["spaces__name"]),
                column_value_mapping={"Spaces": ""},
            ),
            "Missing Resources": MissingParams(
                missing=Missing(deleted=["resources__name"]),
                column_value_mapping={"Resources": ""},
            ),
            "Missing Intended Uses": MissingParams(
                missing=Missing(deleted=["intended_uses__name"]),
                column_value_mapping={"Intended Uses": ""},
            ),
            "Missing Equipments": MissingParams(
                missing=Missing(deleted=["equipments__name"]),
                column_value_mapping={"Equipments": ""},
            ),
            "Missing Payment terms": MissingParams(
                missing=Missing(deleted=["payment_terms__name"]),
                column_value_mapping={"Payment terms": ""},
            ),
            "Missing Cancellation terms": MissingParams(
                missing=Missing(deleted=["cancellation_terms__name"]),
                column_value_mapping={"Cancellation terms": ""},
            ),
            "Missing Service-specific terms": MissingParams(
                missing=Missing(deleted=["service_specific_terms__name"]),
                column_value_mapping={"Service-specific terms": ""},
            ),
            "Missing Pricing terms": MissingParams(
                missing=Missing(deleted=["pricing_terms__name"]),
                column_value_mapping={"Pricing terms": ""},
            ),
            "Missing Cancellation rule": MissingParams(
                missing=Missing(deleted=["cancellation_rule__name"]),
                column_value_mapping={"Cancellation rule": ""},
            ),
            "Missing Pricing": MissingParams(
                missing=Missing(deleted=["own_price__amount"]),
                column_value_mapping={
                    "Price unit": "",
                    "Lowest price": "",
                    "Highest price": "",
                    "Tax percentage": "",
                },
            ),
            "Missing Reservation begins": MissingParams(
                missing=Missing(deleted=["reservation_begins_at"]),
                column_value_mapping={"Reservation begins": None},
            ),
            "Missing Reservation ends": MissingParams(
                missing=Missing(deleted=["reservation_ends_at"]),
                column_value_mapping={"Reservation ends": None},
            ),
            "Missing Reservation unit type": MissingParams(
                missing=Missing(null=["reservation_unit_type"]),
                column_value_mapping={"Type": ""},
            ),
            "Missing Access type": MissingParams(
                missing=Missing(deleted=["access_types__access_type"]),
                column_value_mapping={"Access type": ""},
            ),
        },
    ),
)
def test_reservation_unit_export__missing_relations(column_value_mapping: dict[str, Any], missing: Missing) -> None:
    # given:
    # - There is one reservation unit with the given missing data in the system
    data = {
        "reservation_begins_at": datetime.datetime(2022, 1, 1, tzinfo=DEFAULT_TIMEZONE),
        "reservation_ends_at": datetime.datetime(2022, 2, 1, tzinfo=DEFAULT_TIMEZONE),
        "spaces__name": "Space",
        "resources__name": "Resource",
        "intended_uses__name": "Intended use",
        "equipments__name": "Equipment",
        "payment_terms__name": "Payment terms",
        "cancellation_terms__name": "Cancellation terms",
        "service_specific_terms__name": "Service specific terms",
        "pricing_terms__name": "Pricing terms",
        "cancellation_rule__name": "Cancellation rule",
        "own_price__amount": Decimal(20),
        "access_types__access_type": AccessType.UNRESTRICTED,
    }
    missing.remove_from_data(data)
    ReservationUnitFactory.create(**data)

    # when:
    # - The exporter is run for all reservation units
    exporter = ReservationUnitExporter()
    with mock_csv_writer() as mock_writer:
        exporter.write_csv()

    # then:
    # - the writes contain the expected data
    writes = mock_writer.get_writes()

    assert len(writes) == 2, writes
    for column, expected_value in column_value_mapping.items():
        index = writes[0].index(column)
        assert writes[1][index] == expected_value


def test_reservation_unit_export__subset() -> None:
    # given:
    # - There are 5 reservation units in the system
    ReservationUnitFactory.create_batch(5)

    # when:
    # - The exporter is run for the first 3 reservation units
    exporter = ReservationUnitExporter(queryset=ReservationUnit.objects.all()[:3])
    with mock_csv_writer() as mock_writer:
        exporter.write_csv()

    # then:
    # - the writes contain only 3 rows (+header)
    writes = mock_writer.get_writes()
    assert len(writes) == 4, writes


def test_reservation_unit_export__query_count_does_not_grow_with_reservation_units() -> None:
    ReservationUnitFactory.create(
        own_price__amount=Decimal(20),
        access_types__access_type=AccessType.UNRESTRICTED,
    )

    with CaptureQueriesContext(connection) as one_reservation_unit, mock_csv_writer():
        ReservationUnitExporter().write_csv()

    ReservationUnitFactory.create_batch(
        3,
        own_price__amount=Decimal(20),
        access_types__access_type=AccessType.UNRESTRICTED,
    )

    with CaptureQueriesContext(connection) as four_reservation_units, mock_csv_writer():
        ReservationUnitExporter().write_csv()

    assert len(four_reservation_units.captured_queries) == len(one_reservation_unit.captured_queries)


def test_reservation_unit_export__missing_description_translation_is_exported_as_empty_value() -> None:
    ReservationUnitFactory.create(description_sv=None)

    exporter = ReservationUnitExporter()
    with mock_csv_writer() as mock_writer:
        exporter.write_csv()

    writes = mock_writer.get_writes()
    assert len(writes) == 2, writes
    assert writes[1][writes[0].index("Description_sv")] == ""


def test_reservation_unit_export__contact_information_is_exported_as_saved() -> None:
    text = "Tytöt & pojat <18v> <b>ei lihavoitu</b>"
    ReservationUnitFactory.create(contact_information=text)

    exporter = ReservationUnitExporter()
    with mock_csv_writer() as mock_writer:
        exporter.write_csv()

    writes = mock_writer.get_writes()
    assert len(writes) == 2, writes
    assert writes[1][writes[0].index("Contact information")] == text


def test_reservation_unit_export__related_names_fall_back_to_other_languages() -> None:
    english_only_space = SpaceFactory.create()
    nameless_space = SpaceFactory.create()
    Space.objects.filter(pk=english_only_space.pk).update(name_fi=None, name_en="Hall", name_sv=None)
    Space.objects.filter(pk=nameless_space.pk).update(name_fi=None, name_en=None, name_sv=None)

    ReservationUnitFactory.create(spaces=[english_only_space, nameless_space])

    exporter = ReservationUnitExporter()
    with mock_csv_writer() as mock_writer:
        exporter.write_csv()

    writes = mock_writer.get_writes()
    assert len(writes) == 2, writes
    assert writes[1][writes[0].index("Spaces")] == "Hall"
