from typing import TYPE_CHECKING

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

from tests.factories import ApplicationFactory, ReservationFactory, ReservationUnitFactory

if TYPE_CHECKING:
    from django.db.migrations.state import StateApps
    from pytest_django import Settings

BEFORE_MIGRATION = ("tilavarauspalvelu", "0198_sales_item_unique_material_and_main_ledger_account")
AFTER_MIGRATION = ("tilavarauspalvelu", "0199_plain_text_fields_without_nh3")

ESCAPED_TEXT = "Tytöt &amp; pojat &lt;18v&gt;&nbsp;kirjoita &amp;lt;"
PLAIN_TEXT = "Tytöt & pojat <18v>\u00a0kirjoita &lt;"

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


# ── Unescape ──


def test_plain_text_fields_without_nh3__application() -> None:
    application = ApplicationFactory.create_in_status_draft()

    apps = migrate_to(BEFORE_MIGRATION)
    Application = apps.get_model("tilavarauspalvelu", "Application")
    Application.objects.filter(pk=application.pk).update(
        additional_information=ESCAPED_TEXT,
        organisation_core_business=ESCAPED_TEXT,
        working_memo="",
    )

    apps = migrate_to(AFTER_MIGRATION)

    Application = apps.get_model("tilavarauspalvelu", "Application")
    applications = Application.objects.filter(pk=application.pk)
    assert list(applications.values_list("additional_information", "organisation_core_business", "working_memo")) == [
        (PLAIN_TEXT, PLAIN_TEXT, ""),
    ]


def test_plain_text_fields_without_nh3__reservation() -> None:
    reservation = ReservationFactory.create()
    other_reservation = ReservationFactory.create()

    apps = migrate_to(BEFORE_MIGRATION)
    Reservation = apps.get_model("tilavarauspalvelu", "Reservation")
    Reservation.objects.filter(pk=reservation.pk).update(
        cancel_details=ESCAPED_TEXT,
        free_of_charge_reason=ESCAPED_TEXT,
        handling_details=ESCAPED_TEXT,
        working_memo=ESCAPED_TEXT,
    )
    Reservation.objects.filter(pk=other_reservation.pk).update(
        cancel_details="",
        free_of_charge_reason=None,
        handling_details="",
        working_memo="Tytöt &amp; pojat",
    )

    apps = migrate_to(AFTER_MIGRATION)

    Reservation = apps.get_model("tilavarauspalvelu", "Reservation")
    reservations = Reservation.objects.order_by("pk").values_list(
        "cancel_details",
        "free_of_charge_reason",
        "handling_details",
        "working_memo",
    )
    assert list(reservations) == [
        (PLAIN_TEXT, PLAIN_TEXT, PLAIN_TEXT, PLAIN_TEXT),
        ("", None, "", "Tytöt & pojat"),
    ]


def test_plain_text_fields_without_nh3__reservation_unit() -> None:
    reservation_unit = ReservationUnitFactory.create()

    apps = migrate_to(BEFORE_MIGRATION)
    ReservationUnit = apps.get_model("tilavarauspalvelu", "ReservationUnit")
    ReservationUnit.objects.filter(pk=reservation_unit.pk).update(contact_information=ESCAPED_TEXT)

    apps = migrate_to(AFTER_MIGRATION)

    ReservationUnit = apps.get_model("tilavarauspalvelu", "ReservationUnit")
    reservation_units = ReservationUnit.objects.filter(pk=reservation_unit.pk)
    assert list(reservation_units.values_list("contact_information", flat=True)) == [PLAIN_TEXT]


def test_plain_text_fields_without_nh3__value_not_escaped_by_nh3_is_not_changed(settings: Settings) -> None:
    settings.AUDIT_LOGGING_ENABLED = True

    reservation = ReservationFactory.create()

    apps = migrate_to(BEFORE_MIGRATION)
    Reservation = apps.get_model("tilavarauspalvelu", "Reservation")
    Reservation.objects.filter(pk=reservation.pk).update(handling_details="AT&T &copy2")

    apps = migrate_to(AFTER_MIGRATION)

    Reservation = apps.get_model("tilavarauspalvelu", "Reservation")
    reservations = Reservation.objects.filter(pk=reservation.pk)
    assert list(reservations.values_list("handling_details", flat=True)) == ["AT&T &copy2"]

    LogEntry = apps.get_model("auditlog", "LogEntry")
    log_entries = LogEntry.objects.filter(additional_data__source="0199_plain_text_fields_without_nh3")
    assert log_entries.exists() is False


# ── Audit log ──


def test_plain_text_fields_without_nh3__audit_log__reservation(settings: Settings) -> None:
    settings.AUDIT_LOGGING_ENABLED = True

    reservation = ReservationFactory.create(name="Sauna", type="NORMAL")
    ReservationFactory.create()

    apps = migrate_to(BEFORE_MIGRATION)
    Reservation = apps.get_model("tilavarauspalvelu", "Reservation")
    Reservation.objects.filter(pk=reservation.pk).update(handling_details=ESCAPED_TEXT, working_memo="")

    apps = migrate_to(AFTER_MIGRATION)

    LogEntry = apps.get_model("auditlog", "LogEntry")
    log_entries = LogEntry.objects.filter(additional_data__source="0199_plain_text_fields_without_nh3")
    assert list(log_entries.values_list("object_id", "object_repr", "action", "changes")) == [
        (
            reservation.pk,
            "reservation Sauna (NORMAL)",
            1,
            {"handling_details": [ESCAPED_TEXT, PLAIN_TEXT]},
        ),
    ]


def test_plain_text_fields_without_nh3__audit_log__application(settings: Settings) -> None:
    settings.AUDIT_LOGGING_ENABLED = True

    application = ApplicationFactory.create_in_status_draft()
    assert application.user is not None
    assert application.user.last_login is not None

    apps = migrate_to(BEFORE_MIGRATION)
    Application = apps.get_model("tilavarauspalvelu", "Application")
    Application.objects.filter(pk=application.pk).update(
        additional_information="",
        organisation_core_business="",
        working_memo=ESCAPED_TEXT,
    )

    apps = migrate_to(AFTER_MIGRATION)

    LogEntry = apps.get_model("auditlog", "LogEntry")
    log_entries = LogEntry.objects.filter(additional_data__source="0199_plain_text_fields_without_nh3")
    assert list(log_entries.values_list("object_id", "object_repr", "action", "changes")) == [
        (
            application.pk,
            str(application),
            1,
            {"working_memo": [ESCAPED_TEXT, PLAIN_TEXT]},
        ),
    ]


def test_plain_text_fields_without_nh3__audit_log__reservation_unit(settings: Settings) -> None:
    settings.AUDIT_LOGGING_ENABLED = True

    reservation_unit = ReservationUnitFactory.create()

    apps = migrate_to(BEFORE_MIGRATION)
    ReservationUnit = apps.get_model("tilavarauspalvelu", "ReservationUnit")
    ReservationUnit.objects.filter(pk=reservation_unit.pk).update(contact_information=ESCAPED_TEXT)

    apps = migrate_to(AFTER_MIGRATION)

    LogEntry = apps.get_model("auditlog", "LogEntry")
    log_entries = LogEntry.objects.filter(additional_data__source="0199_plain_text_fields_without_nh3")
    assert list(log_entries.values_list("object_id", "object_repr", "action", "changes")) == [
        (
            reservation_unit.pk,
            str(reservation_unit),
            1,
            {"contact_information": [ESCAPED_TEXT, PLAIN_TEXT]},
        ),
    ]


def test_plain_text_fields_without_nh3__no_audit_log_when_disabled(settings: Settings) -> None:
    settings.AUDIT_LOGGING_ENABLED = False

    reservation = ReservationFactory.create()

    apps = migrate_to(BEFORE_MIGRATION)
    Reservation = apps.get_model("tilavarauspalvelu", "Reservation")
    Reservation.objects.filter(pk=reservation.pk).update(handling_details=ESCAPED_TEXT)

    apps = migrate_to(AFTER_MIGRATION)

    LogEntry = apps.get_model("auditlog", "LogEntry")
    log_entries = LogEntry.objects.filter(additional_data__source="0199_plain_text_fields_without_nh3")
    assert log_entries.exists() is False
