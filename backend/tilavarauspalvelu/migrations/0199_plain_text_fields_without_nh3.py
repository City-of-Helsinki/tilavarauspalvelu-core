from __future__ import annotations

from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import migrations, models
from django.utils.translation import gettext

BATCH_SIZE = 1_000

# Marks the audit log entries that this migration writes, so that a reader can tell them apart
# from changes made in the service.
AUDIT_LOG_ADDITIONAL_DATA = {
    "source": "0199_plain_text_fields_without_nh3",
    "reason": "The migration changed the rows with a bulk write, which makes no audit log entry.",
    "ticket": "TILA-4722",
}

APPLICATION_FIELDS = ["additional_information", "organisation_core_business", "working_memo"]
RESERVATION_FIELDS = ["cancel_details", "free_of_charge_reason", "handling_details", "working_memo"]
RESERVATION_UNIT_FIELDS = ["contact_information"]


def unescape_nh3_text(value: str) -> str:
    """
    Undo the escapes that NH3 adds to plain text.
    'html.unescape' would also decode text such as '&copy2' in values that NH3 did not clean.
    """
    return (
        value
        .replace("&lt;", "<")
        .replace("&gt;", ">")
        .replace("&nbsp;", "\u00a0")
        .replace("&amp;", "&")
    )


def unescape_application_fields(apps, schema_editor):
    Application = apps.get_model("tilavarauspalvelu", "Application")
    LogEntry = apps.get_model("auditlog", "LogEntry")
    ContentType = apps.get_model("contenttypes", "ContentType")

    content_type, _ = ContentType.objects.get_or_create(app_label="tilavarauspalvelu", model="application")

    applications = (
        Application.objects
        .filter(
            models.Q(additional_information__contains="&")
            | models.Q(organisation_core_business__contains="&")
            | models.Q(working_memo__contains="&")
        )
        .select_related("user")
        .order_by("pk")
        .only(
            "pk",
            "created_at",
            "user__first_name",
            "user__last_name",
            "user__email",
            "user__last_login",
            *APPLICATION_FIELDS,
        )
        .iterator(chunk_size=BATCH_SIZE)
    )

    changed_applications: list = []
    log_entries: list = []
    for application in applications:
        changes: dict[str, list[str]] = {}

        old_value = application.additional_information
        new_value = unescape_nh3_text(old_value)
        if new_value != old_value:
            application.additional_information = new_value
            changes["additional_information"] = [old_value, new_value]

        old_value = application.organisation_core_business
        new_value = unescape_nh3_text(old_value)
        if new_value != old_value:
            application.organisation_core_business = new_value
            changes["organisation_core_business"] = [old_value, new_value]

        old_value = application.working_memo
        new_value = unescape_nh3_text(old_value)
        if new_value != old_value:
            application.working_memo = new_value
            changes["working_memo"] = [old_value, new_value]

        if not changes:
            continue

        # Same text as 'Application.__str__' and 'User.__str__', which the historical models do not have.
        user_text = "None"
        if application.user is not None:
            user = application.user
            user_text = f"{user.last_name} {user.first_name} ({user.email})" if user.first_name and user.last_name else user.email
            if application.user.last_login is not None:
                last_login = application.user.last_login.astimezone(ZoneInfo(settings.TIME_ZONE))
                user_text += f" - {last_login.strftime('%d.%m.%Y %H:%M')}"

        log_entry = LogEntry(
            content_type=content_type,
            object_pk=str(application.pk),
            object_id=application.pk,
            object_repr=f"{user_text} ({application.created_at.date()})",
            action=1,  # LogEntry.Action.UPDATE
            additional_data=AUDIT_LOG_ADDITIONAL_DATA,
            changes=changes,
        )
        changed_applications.append(application)
        log_entries.append(log_entry)

        if len(changed_applications) >= BATCH_SIZE:
            Application.objects.bulk_update(changed_applications, fields=APPLICATION_FIELDS)
            if settings.AUDIT_LOGGING_ENABLED:
                LogEntry.objects.bulk_create(log_entries)
            changed_applications = []
            log_entries = []

    Application.objects.bulk_update(changed_applications, fields=APPLICATION_FIELDS)
    if settings.AUDIT_LOGGING_ENABLED:
        LogEntry.objects.bulk_create(log_entries)


def unescape_reservation_fields(apps, schema_editor):
    Reservation = apps.get_model("tilavarauspalvelu", "Reservation")
    LogEntry = apps.get_model("auditlog", "LogEntry")
    ContentType = apps.get_model("contenttypes", "ContentType")

    content_type, _ = ContentType.objects.get_or_create(app_label="tilavarauspalvelu", model="reservation")

    reservations = (
        Reservation.objects
        .filter(
            models.Q(cancel_details__contains="&")
            | models.Q(free_of_charge_reason__contains="&")
            | models.Q(handling_details__contains="&")
            | models.Q(working_memo__contains="&")
        )
        .order_by("pk")
        .only("pk", "name", "type", *RESERVATION_FIELDS)
        .iterator(chunk_size=BATCH_SIZE)
    )

    # Same text as 'Reservation.__str__', which the historical model does not have.
    reservation_text = gettext("reservation")

    changed_reservations: list = []
    log_entries: list = []
    for reservation in reservations:
        changes: dict[str, list[str]] = {}

        old_value = reservation.cancel_details
        new_value = unescape_nh3_text(old_value)
        if new_value != old_value:
            reservation.cancel_details = new_value
            changes["cancel_details"] = [old_value, new_value]

        old_value = reservation.free_of_charge_reason
        if old_value is not None:
            new_value = unescape_nh3_text(old_value)
            if new_value != old_value:
                reservation.free_of_charge_reason = new_value
                changes["free_of_charge_reason"] = [old_value, new_value]

        old_value = reservation.handling_details
        new_value = unescape_nh3_text(old_value)
        if new_value != old_value:
            reservation.handling_details = new_value
            changes["handling_details"] = [old_value, new_value]

        old_value = reservation.working_memo
        new_value = unescape_nh3_text(old_value)
        if new_value != old_value:
            reservation.working_memo = new_value
            changes["working_memo"] = [old_value, new_value]

        if not changes:
            continue

        log_entry = LogEntry(
            content_type=content_type,
            object_pk=str(reservation.pk),
            object_id=reservation.pk,
            object_repr=f"{reservation_text} {reservation.name} ({reservation.type})",
            action=1,  # LogEntry.Action.UPDATE
            additional_data=AUDIT_LOG_ADDITIONAL_DATA,
            changes=changes,
        )
        changed_reservations.append(reservation)
        log_entries.append(log_entry)

        if len(changed_reservations) >= BATCH_SIZE:
            Reservation.objects.bulk_update(changed_reservations, fields=RESERVATION_FIELDS)
            if settings.AUDIT_LOGGING_ENABLED:
                LogEntry.objects.bulk_create(log_entries)
            changed_reservations = []
            log_entries = []

    Reservation.objects.bulk_update(changed_reservations, fields=RESERVATION_FIELDS)
    if settings.AUDIT_LOGGING_ENABLED:
        LogEntry.objects.bulk_create(log_entries)


def unescape_reservation_unit_fields(apps, schema_editor):
    ReservationUnit = apps.get_model("tilavarauspalvelu", "ReservationUnit")
    LogEntry = apps.get_model("auditlog", "LogEntry")
    ContentType = apps.get_model("contenttypes", "ContentType")

    content_type, _ = ContentType.objects.get_or_create(app_label="tilavarauspalvelu", model="reservationunit")

    reservation_units = (
        ReservationUnit.objects
        .filter(contact_information__contains="&")
        .select_related("unit")
        .order_by("pk")
        .only("pk", "name", "unit__name", *RESERVATION_UNIT_FIELDS)
    )

    changed_reservation_units: list = []
    log_entries: list = []
    for reservation_unit in reservation_units:
        old_value = reservation_unit.contact_information
        new_value = unescape_nh3_text(old_value)
        if new_value == old_value:
            continue

        reservation_unit.contact_information = new_value

        # Same text as 'ReservationUnit.__str__', which the historical model does not have.
        unit_name = reservation_unit.unit.name if reservation_unit.unit is not None else ""

        log_entry = LogEntry(
            content_type=content_type,
            object_pk=str(reservation_unit.pk),
            object_id=reservation_unit.pk,
            object_repr=f"{reservation_unit.name}, {unit_name}",
            action=1,  # LogEntry.Action.UPDATE
            additional_data=AUDIT_LOG_ADDITIONAL_DATA,
            changes={"contact_information": [old_value, new_value]},
        )
        changed_reservation_units.append(reservation_unit)
        log_entries.append(log_entry)

    ReservationUnit.objects.bulk_update(changed_reservation_units, fields=RESERVATION_UNIT_FIELDS)
    if settings.AUDIT_LOGGING_ENABLED:
        LogEntry.objects.bulk_create(log_entries)


class Migration(migrations.Migration):
    dependencies = [
        ("tilavarauspalvelu", "0198_sales_item_unique_material_and_main_ledger_account"),
        ("auditlog", "0017_add_actor_email"),
        ("contenttypes", "0002_remove_content_type_name"),
    ]

    operations = [
        migrations.AlterField(
            model_name="application",
            name="additional_information",
            field=models.TextField(blank=True, default=""),
        ),
        migrations.AlterField(
            model_name="application",
            name="organisation_core_business",
            field=models.TextField(blank=True, default=""),
        ),
        migrations.AlterField(
            model_name="application",
            name="working_memo",
            field=models.TextField(blank=True, default=""),
        ),
        migrations.AlterField(
            model_name="reservation",
            name="cancel_details",
            field=models.TextField(blank=True, default=""),
        ),
        migrations.AlterField(
            model_name="reservation",
            name="free_of_charge_reason",
            field=models.TextField(blank=True, null=True),
        ),
        migrations.AlterField(
            model_name="reservation",
            name="handling_details",
            field=models.TextField(blank=True, default=""),
        ),
        migrations.AlterField(
            model_name="reservation",
            name="working_memo",
            field=models.TextField(blank=True, default=""),
        ),
        migrations.AlterField(
            model_name="reservationunit",
            name="contact_information",
            field=models.CharField(blank=True, default="", max_length=1000),
        ),
        # The reverse keeps the plain values. The NH3 fields escape them again on the next save.
        migrations.RunPython(
            code=unescape_application_fields,
            reverse_code=migrations.RunPython.noop,
        ),
        migrations.RunPython(
            code=unescape_reservation_fields,
            reverse_code=migrations.RunPython.noop,
        ),
        migrations.RunPython(
            code=unescape_reservation_unit_fields,
            reverse_code=migrations.RunPython.noop,
        ),
    ]
