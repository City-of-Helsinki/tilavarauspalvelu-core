import contextlib
import datetime
import io
import uuid
from typing import TYPE_CHECKING, Any

import pytest
from auditlog.models import LogEntry
from auditlog.registry import auditlog
from django.apps import apps
from django.contrib.admin.models import CHANGE
from django.contrib.admin.models import LogEntry as AdminLogEntry
from django.contrib.contenttypes.models import ContentType
from django.core.management import call_command
from django.db import models
from django.test import override_settings
from freezegun import freeze_time
from helusers.models import OIDCBackChannelLogoutEvent
from social_django.models import UserSocialAuth

from tilavarauspalvelu.constants import (
    ANONYMIZED,
    ANONYMIZED_FIRST_NAME,
    ANONYMIZED_LAST_NAME,
    ANONYMIZED_USER_USERNAME,
    SENSITIVE_APPLICATION,
    SENSITIVE_RESERVATION,
)
from tilavarauspalvelu.enums import (
    ApplicationStatusChoice,
    OrderStatus,
    ReservationNotification,
    ReservationTypeChoice,
    ReserveeType,
    UserRoleChoice,
)
from tilavarauspalvelu.exceptions import AnonymizedUserError
from tilavarauspalvelu.models import (
    Application,
    ApplicationSection,
    GeneralRole,
    PaymentOrder,
    PersonalInfoViewLog,
    Reservation,
    ReservationSeries,
    ReservationStatistic,
    UnitRole,
    User,
)
from tilavarauspalvelu.models.user.actions import UserActions
from tilavarauspalvelu.services.personal_data import (
    ANONYMIZED_MODELS,
    DELETED_MODELS,
    MODELS_WITHOUT_PERSONAL_DATA,
    SHORT_LIVED_MODELS,
)
from utils.date_utils import local_datetime

from tests.factories import (
    ApplicationFactory,
    ApplicationSectionFactory,
    GeneralRoleFactory,
    PaymentOrderFactory,
    ReservationFactory,
    UnitRoleFactory,
    UserFactory,
    UserSocialAuthFactory,
)
from tests.factories.application import ApplicationBuilder
from tests.helpers import patch_method

if TYPE_CHECKING:
    from collections.abc import Generator

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


# ── Helpers ──


def create_user_to_anonymize() -> User:
    return UserFactory.create(
        username="anonym",
        first_name="anony",
        last_name="mous",
        email="anony.mous@foo.com",
        reservation_notification=ReservationNotification.ALL,
        profile_id="mouse",
    )


def create_log_entry(*, instance: models.Model, changes: dict[str, Any], actor: User | None = None) -> LogEntry:
    return LogEntry.objects.create(
        content_type=ContentType.objects.get_for_model(instance),
        object_pk=str(instance.pk),
        object_id=instance.pk,
        object_repr=str(instance),
        action=LogEntry.Action.CREATE,
        changes=changes,
        changes_text="changes",
        serialized_data={"name": "anony mous"},
        actor=actor,
        actor_email="" if actor is None else actor.email,
        remote_addr="192.168.0.1",
        remote_port=12345,
    )


@contextlib.contextmanager
def audit_logging(*registered_models: type[models.Model]) -> Generator[None]:
    """Register the models for audit logging, as in an environment where it is enabled."""
    for model in registered_models:
        auditlog.register(model)
    try:
        yield
    finally:
        for model in registered_models:
            auditlog.unregister(model)


# ── Classification ──


def test_anonymization__every_model_is_classified_once() -> None:
    groups: list[set[type[models.Model]]] = [
        set(ANONYMIZED_MODELS),
        set(DELETED_MODELS),
        set(SHORT_LIVED_MODELS),
        set(MODELS_WITHOUT_PERSONAL_DATA),
    ]
    all_models = set(apps.get_models(include_auto_created=True))

    classified_models = [model for group in groups for model in group]
    missing_models = {model._meta.label for model in all_models - set(classified_models)}
    unknown_models = {model._meta.label for model in set(classified_models) - all_models}
    duplicate_models = {model._meta.label for model in classified_models if classified_models.count(model) > 1}

    assert missing_models == set()
    assert unknown_models == set()
    assert duplicate_models == set()


@pytest.mark.parametrize("model", list(ANONYMIZED_MODELS), ids=lambda model: model._meta.label)
def test_anonymization__every_field_of_anonymized_models_is_classified(model: type[models.Model]) -> None:
    fields = ANONYMIZED_MODELS[model]
    concrete_fields = {field.name for field in model._meta.concrete_fields}

    assert fields.personal_fields & fields.other_fields == set()
    assert concrete_fields - fields.personal_fields - fields.other_fields == set()
    assert (fields.personal_fields | fields.other_fields) - concrete_fields == set()


def test_anonymization__every_relation_to_user_is_handled() -> None:
    unhandled_relations: set[str] = set()

    for model in apps.get_models(include_auto_created=True):
        for field in model._meta.concrete_fields:
            if field.related_model is not User:
                continue

            assert field.remote_field is not None
            on_delete = field.remote_field.on_delete
            if on_delete is models.SET_NULL:
                continue
            if on_delete is models.CASCADE and model in DELETED_MODELS:
                continue
            if model in ANONYMIZED_MODELS and field.name in ANONYMIZED_MODELS[model].personal_fields:
                continue

            unhandled_relations.add(f"{model._meta.label}.{field.name}")

    assert unhandled_relations == set()


# ── Anonymize ──


def test_anonymization__every_personal_field_changes() -> None:
    user = create_user_to_anonymize()

    reservation = ReservationFactory.create(
        user=user,
        reservee_type=ReserveeType.COMPANY,
        reservee_identifier="1234567-8",
        reservee_organisation_name="Anony Oy",
        reservee_address_zip="00100",
        working_memo="Memo",
        free_of_charge_reason="Reason",
        cancel_details="Details",
        handling_details="Details",
        reservation_series__user=user,
        reservation_series__name="Series",
        reservation_series__description="Series description",
    )
    application = ApplicationFactory.create(
        user=user,
        additional_information="Information",
        working_memo="Memo",
        organisation_name="Anony ry",
        organisation_email="anony@foo.com",
        organisation_identifier="1234567-8",
        organisation_core_business="Business",
        organisation_street_address="Street 1",
        organisation_post_code="00100",
        organisation_city="Helsinki",
    )
    application_section = ApplicationSectionFactory.create(
        application=application,
        name="Section",
        multiple_reservations_per_day_wish="Wish",
        sport_other="Kabaddi",
        league_level="Division 3",
    )
    payment_order = PaymentOrderFactory.create(
        reservation=reservation,
        reservation_user_uuid=user.uuid,
        checkout_url=f"https://checkout.example.com/order?user={user.uuid}",
        receipt_url=f"https://checkout.example.com/order/receipt?user={user.uuid}",
    )
    statistic = ReservationStatistic.for_reservation(reservation, save=True)
    view_log = PersonalInfoViewLog.objects.create(
        user=user,
        viewer_user=user,
        viewer_username=user.username,
        viewer_user_email=user.email,
        viewer_user_full_name=user.get_full_name(),
        field="date_of_birth",
    )
    log_entry = create_log_entry(instance=reservation, changes={"user": ["None", str(user.pk)]}, actor=user)
    admin_log_entry = AdminLogEntry.objects.create(
        user=user,
        content_type=ContentType.objects.get_for_model(User),
        object_id=str(user.pk),
        object_repr=str(user),
        action_flag=CHANGE,
        change_message='[{"added": {"name": "unit role", "object": "Unit Role for anony mous"}}]',
    )

    assert reservation.reservation_series is not None

    instances: list[models.Model] = [
        reservation,
        reservation.reservation_series,
        application,
        application_section,
        payment_order,
        statistic,
        view_log,
        log_entry,
        admin_log_entry,
    ]
    assert {type(instance) for instance in instances} == set(ANONYMIZED_MODELS)

    values_before: dict[str, Any] = {}
    for instance in instances:
        for field_name in ANONYMIZED_MODELS[type(instance)].personal_fields:
            field = instance._meta.get_field(field_name)
            assert isinstance(field, models.Field)
            values_before[f"{instance._meta.label}.{field_name}"] = field.value_from_object(instance)

    user.actions.anonymize()

    unchanged_fields: set[str] = set()
    for instance in instances:
        instance.refresh_from_db()
        for field_name in ANONYMIZED_MODELS[type(instance)].personal_fields:
            key = f"{instance._meta.label}.{field_name}"
            field = instance._meta.get_field(field_name)
            assert isinstance(field, models.Field)
            if field.value_from_object(instance) == values_before[key]:
                unchanged_fields.add(key)

    assert unchanged_fields == set()


def test_anonymization__user_is_deleted() -> None:
    user = create_user_to_anonymize()
    UserSocialAuthFactory.create(user=user)
    GeneralRoleFactory.create(user=user)
    UnitRoleFactory.create(user=user)
    OIDCBackChannelLogoutEvent.objects.create(iss="issuer", sub=str(user.uuid), sid="session")

    user.actions.anonymize()

    assert User.objects.filter(pk=user.pk).exists() is False
    assert GeneralRole.objects.exists() is False
    assert UnitRole.objects.exists() is False
    assert UserSocialAuth.objects.exists() is False
    assert OIDCBackChannelLogoutEvent.objects.exists() is False


def test_anonymization__kept_rows_move_to_anonymized_user() -> None:
    user = create_user_to_anonymize()

    reservation = ReservationFactory.create(user=user, reservation_series__user=user)
    staff_reservation = ReservationFactory.create(user=user, type=ReservationTypeChoice.STAFF, name="Staff")
    application = ApplicationFactory.create(user=user)

    user.actions.anonymize()

    anonymized_user = User.objects.get(username=ANONYMIZED_USER_USERNAME)
    assert anonymized_user.first_name == ANONYMIZED_FIRST_NAME
    assert anonymized_user.last_name == ANONYMIZED_LAST_NAME
    assert anonymized_user.email == ""
    assert anonymized_user.is_active is False
    assert anonymized_user.reservation_notification == ReservationNotification.NONE

    assert Reservation.objects.get(pk=reservation.pk).user == anonymized_user
    assert ReservationSeries.objects.get(reservations=reservation).user == anonymized_user
    assert Application.objects.get(pk=application.pk).user == anonymized_user

    staff_reservation = Reservation.objects.get(pk=staff_reservation.pk)
    assert staff_reservation.user == anonymized_user
    assert staff_reservation.name == "Staff"


def test_anonymization__two_users_share_the_anonymized_user() -> None:
    first_user = UserFactory.create(first_name="first")
    second_user = UserFactory.create(first_name="second")
    first_reservation = ReservationFactory.create(user=first_user)
    second_reservation = ReservationFactory.create(user=second_user)

    first_user.actions.anonymize()
    second_user.actions.anonymize()

    first_reservation = Reservation.objects.get(pk=first_reservation.pk)
    second_reservation = Reservation.objects.get(pk=second_reservation.pk)
    assert first_reservation.user_id == second_reservation.user_id
    assert User.objects.filter(username=ANONYMIZED_USER_USERNAME).count() == 1


def test_anonymization__reservation() -> None:
    user = create_user_to_anonymize()
    reservation = ReservationFactory.create(
        user=user,
        reservee_address_zip="0100",
        reservee_identifier="1234567-8",
        free_of_charge_reason="Test reason",
        cancel_details="Test cancel details",
        handling_details="Test handling details",
        working_memo="Test memo",
        reservation_series__name="foo",
        reservation_series__description="bar",
    )
    reservation_without_identifier = ReservationFactory.create(user=user, reservee_identifier="")

    user.actions.anonymize()

    reservation = Reservation.objects.get(pk=reservation.pk)
    assert reservation.name == ANONYMIZED
    assert reservation.description == ANONYMIZED
    assert reservation.reservee_first_name == ANONYMIZED_FIRST_NAME
    assert reservation.reservee_last_name == ANONYMIZED_LAST_NAME
    assert reservation.reservee_email is None
    assert reservation.reservee_phone == ""
    assert reservation.reservee_address_zip == "99999"
    assert reservation.reservee_identifier == ANONYMIZED
    assert reservation.reservee_organisation_name == ANONYMIZED
    assert reservation.working_memo == ""
    assert reservation.free_of_charge_reason == SENSITIVE_RESERVATION
    assert reservation.cancel_details == SENSITIVE_RESERVATION
    assert reservation.handling_details == SENSITIVE_RESERVATION

    assert reservation.reservation_series is not None
    assert reservation.reservation_series.name == ANONYMIZED
    assert reservation.reservation_series.description == ANONYMIZED

    reservation_without_identifier = Reservation.objects.get(pk=reservation_without_identifier.pk)
    assert reservation_without_identifier.reservee_identifier == ""


@pytest.mark.parametrize("reservation_type", ReservationTypeChoice.should_not_anonymize)
def test_anonymization__reservation__staff_reservation_content_is_kept(reservation_type: str) -> None:
    user = create_user_to_anonymize()
    reservation = ReservationFactory.create(user=user, type=reservation_type, name="Staff", working_memo="Memo")

    user.actions.anonymize()

    reservation = Reservation.objects.get(pk=reservation.pk)
    assert reservation.name == "Staff"
    assert reservation.working_memo == "Memo"


def test_anonymization__application() -> None:
    user = create_user_to_anonymize()
    application = ApplicationFactory.create(user=user, organisation_identifier="1234567-8")
    application_section = ApplicationSectionFactory.create(application=application)
    application_without_identifier = ApplicationFactory.create(user=user, organisation_identifier="")

    user.actions.anonymize()

    application_section = ApplicationSection.objects.get(pk=application_section.pk)
    assert application_section.name == SENSITIVE_APPLICATION
    assert application_section.multiple_reservations_per_day_wish == SENSITIVE_APPLICATION

    application = Application.objects.get(pk=application.pk)
    assert application.additional_information == SENSITIVE_APPLICATION
    assert application.working_memo == SENSITIVE_APPLICATION
    assert application.contact_person_first_name == ANONYMIZED_FIRST_NAME
    assert application.contact_person_last_name == ANONYMIZED_LAST_NAME
    assert application.contact_person_email is None
    assert application.contact_person_phone_number == ""
    assert application.billing_street_address == ANONYMIZED
    assert application.billing_post_code == "99999"
    assert application.billing_city == ANONYMIZED
    assert application.organisation_name == ANONYMIZED
    assert application.organisation_email is None
    assert application.organisation_identifier == ANONYMIZED
    assert application.organisation_core_business == SENSITIVE_APPLICATION
    assert application.organisation_street_address == ANONYMIZED
    assert application.organisation_post_code == "99999"
    assert application.organisation_city == ANONYMIZED

    application_without_identifier = Application.objects.get(pk=application_without_identifier.pk)
    assert application_without_identifier.organisation_identifier == ""


def test_anonymization__application__updated_at_is_set() -> None:
    user = create_user_to_anonymize()
    with freeze_time("2024-01-01"):
        application = ApplicationFactory.create(user=user)

    with freeze_time("2024-02-01"):
        user.actions.anonymize()
        anonymized_at = local_datetime()

    application = Application.objects.get(pk=application.pk)
    assert application.updated_at == anonymized_at


def test_anonymization__payment_order() -> None:
    user = create_user_to_anonymize()
    payment_order = PaymentOrderFactory.create(
        reservation__user=user,
        reservation_user_uuid=user.uuid,
        checkout_url=f"https://checkout.example.com/order?user={user.uuid}",
        receipt_url=f"https://checkout.example.com/order/receipt?user={user.uuid}",
    )

    user.actions.anonymize()

    payment_order = PaymentOrder.objects.get(pk=payment_order.pk)
    assert payment_order.reservation_user_uuid is None
    assert payment_order.checkout_url == ""
    assert payment_order.receipt_url == ""


def test_anonymization__reservation_statistic() -> None:
    user = create_user_to_anonymize()
    reservation = ReservationFactory.create(
        user=user,
        reservee_type=ReserveeType.COMPANY,
        reservee_identifier="1234567-8",
        reservee_organisation_name="Anony Oy",
    )
    ReservationStatistic.for_reservation(reservation, save=True)
    reservation_without_statistic = ReservationFactory.create(user=user)

    user.actions.anonymize()

    statistic = ReservationStatistic.objects.get(reservation=reservation)
    assert statistic.reservee_uuid == ""
    assert statistic.reservee_language == ""
    assert statistic.reservee_id == ANONYMIZED
    assert statistic.reservee_organisation_name == ANONYMIZED
    assert statistic.reservee_address_zip == ""
    assert statistic.reservee_is_unregistered_association is False

    assert ReservationStatistic.objects.filter(reservation=reservation_without_statistic).exists() is False


def test_anonymization__reservation_statistic__without_reservation() -> None:
    user = create_user_to_anonymize()
    reservation = ReservationFactory.create(
        user=user,
        reservee_type=ReserveeType.COMPANY,
        reservee_identifier="1234567-8",
        reservee_organisation_name="Anony Oy",
    )
    statistic = ReservationStatistic.for_reservation(reservation, save=True)
    reservation.delete()

    user.actions.anonymize()

    statistic = ReservationStatistic.objects.get(pk=statistic.pk)
    assert statistic.reservation is None
    assert statistic.reservee_uuid == ""
    assert statistic.reservee_language == ""
    assert statistic.reservee_id == ANONYMIZED
    assert statistic.reservee_organisation_name == ANONYMIZED
    assert statistic.reservee_address_zip == ""


def test_anonymization__reservation_statistic__without_reservation__updated_at_is_set() -> None:
    user = create_user_to_anonymize()
    with freeze_time("2024-01-01"):
        reservation = ReservationFactory.create(user=user)
        statistic = ReservationStatistic.for_reservation(reservation, save=True)
    reservation.delete()

    with freeze_time("2024-02-01"):
        user.actions.anonymize()
        anonymized_at = local_datetime()

    statistic = ReservationStatistic.objects.get(pk=statistic.pk)
    assert statistic.updated_at == anonymized_at


def test_anonymization__personal_info_view_log() -> None:
    user = create_user_to_anonymize()
    other_user = UserFactory.create(first_name="other")
    viewed_log = PersonalInfoViewLog.objects.create(
        user=user,
        viewer_user=other_user,
        viewer_username=other_user.username,
        viewer_user_email=other_user.email,
        viewer_user_full_name=other_user.get_full_name(),
        field="date_of_birth",
    )
    viewer_log = PersonalInfoViewLog.objects.create(
        user=other_user,
        viewer_user=user,
        viewer_username=user.username,
        viewer_user_email=user.email,
        viewer_user_full_name=user.get_full_name(),
        field="date_of_birth",
    )

    user.actions.anonymize()

    viewed_log = PersonalInfoViewLog.objects.get(pk=viewed_log.pk)
    assert viewed_log.user is None
    assert viewed_log.viewer_user == other_user
    assert viewed_log.viewer_username == other_user.username

    viewer_log = PersonalInfoViewLog.objects.get(pk=viewer_log.pk)
    assert viewer_log.user == other_user
    assert viewer_log.viewer_user is None
    assert viewer_log.viewer_username == ANONYMIZED
    assert viewer_log.viewer_user_email == ""
    assert viewer_log.viewer_user_full_name == ANONYMIZED


# ── Audit logs ──


def test_anonymization__audit_log__personal_data_is_removed_from_object_logs() -> None:
    user = create_user_to_anonymize()
    reservation = ReservationFactory.create(user=user)
    log_entry = create_log_entry(
        instance=reservation,
        changes={"user": ["None", str(user.pk)], "reservee_email": ["", "a@b.com"], "state": ["CREATED", "CONFIRMED"]},
    )

    user.actions.anonymize()

    log_entry = LogEntry.objects.get(pk=log_entry.pk)
    assert log_entry.changes == {"state": ["CREATED", "CONFIRMED"]}
    assert log_entry.object_repr == ANONYMIZED
    assert log_entry.changes_text == ""
    assert log_entry.serialized_data is None


def test_anonymization__audit_log__staff_reservation_logs_keep_content() -> None:
    user = create_user_to_anonymize()
    reservation = ReservationFactory.create(user=user, type=ReservationTypeChoice.STAFF)
    log_entry = create_log_entry(
        instance=reservation,
        changes={"user": ["None", str(user.pk)], "name": ["", "Staff"]},
    )

    user.actions.anonymize()

    log_entry = LogEntry.objects.get(pk=log_entry.pk)
    assert log_entry.changes == {"name": ["", "Staff"]}


def test_anonymization__audit_log__real_reservation_logs() -> None:
    user = create_user_to_anonymize()

    with audit_logging(Reservation):
        reservation = ReservationFactory.create(user=user, reservee_email="anony.mous@foo.com")
        log_entry = LogEntry.objects.get_for_object(reservation).get()
        assert isinstance(log_entry.changes, dict)
        keys_before = set(log_entry.changes)

        user.actions.anonymize()

    log_entry = LogEntry.objects.get(pk=log_entry.pk)
    assert isinstance(log_entry.changes, dict)
    assert set(log_entry.changes) == keys_before - ANONYMIZED_MODELS[Reservation].personal_fields
    assert log_entry.object_repr == ANONYMIZED


def test_anonymization__audit_log__role_logs__deleted_role() -> None:
    user = create_user_to_anonymize()
    other_user = UserFactory.create(first_name="other")

    with audit_logging(UnitRole):
        unit_role = UnitRoleFactory.create(user=user)
        other_unit_role = UnitRoleFactory.create(user=other_user)
        unit_role_pk = unit_role.pk
        unit_role.delete()

        user.actions.anonymize()

    unit_role_log_entries = LogEntry.objects.filter(
        content_type=ContentType.objects.get_for_model(UnitRole),
        object_id=unit_role_pk,
    )
    assert unit_role_log_entries.count() == 2
    for log_entry in unit_role_log_entries:
        assert log_entry.object_repr == ANONYMIZED
        assert isinstance(log_entry.changes, dict)
        assert "user" not in log_entry.changes

    other_log_entry = LogEntry.objects.get_for_object(other_unit_role).get()
    assert other_log_entry.object_repr == str(other_unit_role)


def test_anonymization__audit_log__role_logs__current_role_without_creation_log() -> None:
    user = create_user_to_anonymize()

    with audit_logging(UnitRole):
        unit_role = UnitRoleFactory.create(user=user, role=UserRoleChoice.ADMIN)
        LogEntry.objects.get_for_object(unit_role).delete()

        unit_role.role = UserRoleChoice.VIEWER
        unit_role.save()
        update_log_entry = LogEntry.objects.get_for_object(unit_role).get()

        user.actions.anonymize()

    update_log_entry = LogEntry.objects.get(pk=update_log_entry.pk)
    assert update_log_entry.object_repr == ANONYMIZED
    assert update_log_entry.changes == {"role": ["ADMIN", "VIEWER"]}


def test_anonymization__audit_log__role_logs__same_pk_in_other_role_model() -> None:
    user = create_user_to_anonymize()
    other_user = UserFactory.create(first_name="other")
    unit_role = UnitRoleFactory.create(user=user)
    other_general_role = GeneralRoleFactory.create(pk=unit_role.pk, user=other_user)
    other_log_entry = create_log_entry(instance=other_general_role, changes={"role": ["None", "ADMIN"]})

    user.actions.anonymize()

    other_log_entry = LogEntry.objects.get(pk=other_log_entry.pk)
    assert other_log_entry.object_repr == str(other_general_role)
    assert other_log_entry.changes == {"role": ["None", "ADMIN"]}


def test_anonymization__audit_log__role_logs__assigner_is_removed() -> None:
    user = create_user_to_anonymize()
    other_user = UserFactory.create(first_name="other")

    with audit_logging(UnitRole):
        other_unit_role = UnitRoleFactory.create(user=other_user, assigner=user)
        log_entry = LogEntry.objects.get_for_object(other_unit_role).get()
        assert isinstance(log_entry.changes, dict)
        keys_before = set(log_entry.changes)

        user.actions.anonymize()

    log_entry = LogEntry.objects.get(pk=log_entry.pk)
    assert isinstance(log_entry.changes, dict)
    assert set(log_entry.changes) == keys_before - {"assigner"}
    assert log_entry.object_repr == str(other_unit_role)


def test_anonymization__audit_log__actor_data_is_removed() -> None:
    user = create_user_to_anonymize()
    other_reservation = ReservationFactory.create()
    log_entry = create_log_entry(instance=other_reservation, changes={"state": ["CREATED", "CONFIRMED"]}, actor=user)

    user.actions.anonymize()

    log_entry = LogEntry.objects.get(pk=log_entry.pk)
    assert log_entry.actor == User.objects.get(username=ANONYMIZED_USER_USERNAME)
    assert log_entry.actor_email == ""
    assert log_entry.remote_addr is None
    assert log_entry.remote_port is None
    assert log_entry.object_repr == str(other_reservation)


def test_anonymization__audit_log__admin_log_entries() -> None:
    user = create_user_to_anonymize()
    other_user = UserFactory.create(first_name="other")
    log_entry_about_user = AdminLogEntry.objects.create(
        user=other_user,
        content_type=ContentType.objects.get_for_model(User),
        object_id=str(user.pk),
        object_repr=str(user),
        action_flag=CHANGE,
    )
    log_entry_by_user = AdminLogEntry.objects.create(
        user=user,
        content_type=ContentType.objects.get_for_model(User),
        object_id=str(other_user.pk),
        object_repr=str(other_user),
        action_flag=CHANGE,
    )
    reservation = ReservationFactory.create(user=user, name="Anony's birthday")
    log_entry_about_reservation = AdminLogEntry.objects.create(
        user=other_user,
        content_type=ContentType.objects.get_for_model(Reservation),
        object_id=str(reservation.pk),
        object_repr=str(reservation),
        action_flag=CHANGE,
        change_message='[{"changed": {"fields": ["Name"]}}]',
    )

    user.actions.anonymize()

    log_entry_about_user = AdminLogEntry.objects.get(pk=log_entry_about_user.pk)
    assert log_entry_about_user.object_repr == ANONYMIZED
    assert log_entry_about_user.change_message == ""

    log_entry_about_reservation = AdminLogEntry.objects.get(pk=log_entry_about_reservation.pk)
    assert log_entry_about_reservation.object_repr == ANONYMIZED
    assert log_entry_about_reservation.change_message == ""

    log_entry_by_user = AdminLogEntry.objects.get(pk=log_entry_by_user.pk)
    assert log_entry_by_user.user == User.objects.get(username=ANONYMIZED_USER_USERNAME)
    assert log_entry_by_user.object_repr == str(other_user)


def test_anonymization__audit_log__admin_log_entries__roles() -> None:
    user = create_user_to_anonymize()
    other_user = UserFactory.create(first_name="other")
    unit_role = UnitRoleFactory.create(user=user)
    general_role = GeneralRoleFactory.create(user=user)
    unit_role_log_entry = AdminLogEntry.objects.create(
        user=other_user,
        content_type=ContentType.objects.get_for_model(UnitRole),
        object_id=str(unit_role.pk),
        object_repr=str(unit_role),
        action_flag=CHANGE,
    )
    general_role_log_entry = AdminLogEntry.objects.create(
        user=other_user,
        content_type=ContentType.objects.get_for_model(GeneralRole),
        object_id=str(general_role.pk),
        object_repr=str(general_role),
        action_flag=CHANGE,
    )

    user.actions.anonymize()

    unit_role_log_entry = AdminLogEntry.objects.get(pk=unit_role_log_entry.pk)
    assert unit_role_log_entry.object_repr == ANONYMIZED

    general_role_log_entry = AdminLogEntry.objects.get(pk=general_role_log_entry.pk)
    assert general_role_log_entry.object_repr == ANONYMIZED


def test_anonymization__audit_log__anonymization_is_logged_without_values() -> None:
    user = create_user_to_anonymize()
    reservation = ReservationFactory.create(user=user)
    unit_role = UnitRoleFactory.create(user=user)

    user.actions.anonymize()

    reservation_log_entry = LogEntry.objects.get_for_object(reservation).get()
    assert reservation_log_entry.action == LogEntry.Action.UPDATE
    assert reservation_log_entry.object_repr == ANONYMIZED
    assert reservation_log_entry.changes is None
    assert reservation_log_entry.actor is None
    assert reservation_log_entry.additional_data == {
        "reason": "gdpr_anonymization",
        "anonymized_fields": sorted(ANONYMIZED_MODELS[Reservation].personal_fields),
    }

    unit_role_log_entry = LogEntry.objects.get_for_object(unit_role).get()
    assert unit_role_log_entry.action == LogEntry.Action.DELETE
    assert unit_role_log_entry.additional_data == {"reason": "gdpr_anonymization", "anonymized_fields": []}


def test_anonymization__anonymized_user_cannot_be_anonymized() -> None:
    anonymized_user = User.objects.get_anonymized_user()

    with pytest.raises(AnonymizedUserError):
        anonymized_user.actions.anonymize()

    assert User.objects.filter(pk=anonymized_user.pk).exists() is True


# ── Can anonymize ──


@freeze_time("2024-01-01")
def test_anonymization__can_anonymize__open_reservations() -> None:
    user = UserFactory.create(first_name="foo")

    now = local_datetime()
    ReservationFactory.create(user=user, begins_at=now, ends_at=now + datetime.timedelta(days=1))

    can_anonymize = user.actions.can_anonymize()

    assert can_anonymize.has_open_reservations is True
    assert can_anonymize.has_open_applications is False
    assert can_anonymize.has_open_payments is False


@pytest.mark.parametrize(
    "status",
    [ApplicationStatusChoice(status) for status in ApplicationStatusChoice.blocks_anonymization],
)
def test_anonymization__can_anonymize__open_applications(status: ApplicationStatusChoice) -> None:
    user = UserFactory.create(first_name="foo")

    ApplicationBuilder().with_status(status).create(user=user)

    can_anonymize = user.actions.can_anonymize()

    assert can_anonymize.has_open_reservations is False
    assert can_anonymize.has_open_applications is True
    assert can_anonymize.has_open_payments is False


def test_anonymization__can_anonymize__open_payments() -> None:
    user = UserFactory.create(first_name="foo")

    PaymentOrderFactory.create(
        reservation__user=user,
        reservation__begins_at=local_datetime(2022, 1, 1),
        reservation__ends_at=local_datetime(2022, 1, 2),
        remote_id=uuid.uuid4(),
        status=OrderStatus.DRAFT,
    )

    can_anonymize = user.actions.can_anonymize()

    assert can_anonymize.has_open_reservations is False
    assert can_anonymize.has_open_applications is False
    assert can_anonymize.has_open_payments is True


# ── Inactive users ──


@freeze_time("2024-01-01")
@override_settings(ANONYMIZE_USER_IF_LAST_LOGIN_IS_OLDER_THAN_DAYS=10)
def test_anonymization__anonymize_inactive_users() -> None:
    now = local_datetime()

    user_1 = UserFactory.create(first_name="foo", last_login=now - datetime.timedelta(days=11))
    user_2 = UserFactory.create(first_name="bar", last_login=now - datetime.timedelta(days=11))
    user_3 = UserFactory.create(first_name="baz", last_login=now - datetime.timedelta(days=10))
    user_4 = UserFactory.create(first_name="bax", last_login=None, date_joined=now - datetime.timedelta(days=11))

    # User 2 cannot be anonymized, since it has open reservations
    ReservationFactory.create(user=user_2, begins_at=now, ends_at=now + datetime.timedelta(days=1))

    User.objects.anonymize_inactive_users()

    assert User.objects.filter(pk=user_1.pk).exists() is False
    assert User.objects.filter(pk=user_2.pk).exists() is True
    assert User.objects.filter(pk=user_3.pk).exists() is True
    assert User.objects.filter(pk=user_4.pk).exists() is False


@freeze_time("2024-01-01")
@override_settings(ANONYMIZE_USER_IF_LAST_LOGIN_IS_OLDER_THAN_DAYS=10)
def test_anonymization__anonymize_inactive_users__skips_anonymized_user() -> None:
    anonymized_user = User.objects.get_anonymized_user()
    User.objects.filter(pk=anonymized_user.pk).update(date_joined=local_datetime() - datetime.timedelta(days=11))

    User.objects.anonymize_inactive_users()

    assert User.objects.filter(pk=anonymized_user.pk).exists() is True


# ── Reanonymize command ──


def test_anonymization__reanonymize_users_command() -> None:
    # The factory gets an existing user by name, so make the old user before the shared one.
    old_anonymized_user = UserFactory.create(
        username=f"anonymized-{uuid.uuid4()}",
        first_name=ANONYMIZED_FIRST_NAME,
        last_name=ANONYMIZED_LAST_NAME,
        email="ANON.ANONYMIZED@anonymized.net",
        is_active=False,
    )
    anonymized_user = User.objects.get_anonymized_user()
    reservation = ReservationFactory.create(
        user=old_anonymized_user,
        reservee_identifier="1234567-8",
        reservee_organisation_name="Anony Oy",
    )
    old_role_log_entry = LogEntry.objects.create(
        content_type=ContentType.objects.get_for_model(UnitRole),
        object_pk="999",
        object_id=999,
        object_repr="Unit Role 'ADMIN' for anony mous (anony.mous@foo.com)",
        action=LogEntry.Action.CREATE,
        changes={"user": ["None", str(old_anonymized_user.pk)]},
    )
    other_user = UserFactory.create(first_name="other")

    call_command("reanonymize_users", stdout=io.StringIO())

    assert User.objects.filter(pk=old_anonymized_user.pk).exists() is False
    assert User.objects.filter(pk=anonymized_user.pk).exists() is True
    assert User.objects.filter(pk=other_user.pk).exists() is True

    reservation = Reservation.objects.get(pk=reservation.pk)
    assert reservation.user == anonymized_user
    assert reservation.reservee_identifier == ANONYMIZED
    assert reservation.reservee_organisation_name == ANONYMIZED

    old_role_log_entry = LogEntry.objects.get(pk=old_role_log_entry.pk)
    assert old_role_log_entry.object_repr == ANONYMIZED
    assert old_role_log_entry.changes == {}


def test_anonymization__reanonymize_users_command__dry_run() -> None:
    old_anonymized_user = UserFactory.create(
        username=f"anonymized-{uuid.uuid4()}",
        first_name=ANONYMIZED_FIRST_NAME,
        last_name=ANONYMIZED_LAST_NAME,
    )
    output = io.StringIO()

    call_command("reanonymize_users", "--dry-run", stdout=output)

    assert output.getvalue() == "Found 1 anonymized users.\n"
    assert User.objects.filter(pk=old_anonymized_user.pk).exists() is True


def test_anonymization__reanonymize_users_command__continues_after_a_failing_user() -> None:
    first_user = UserFactory.create(
        username="anonymized-first", first_name=ANONYMIZED_FIRST_NAME, last_name=ANONYMIZED_LAST_NAME
    )
    second_user = UserFactory.create(username="anonymized-second", first_name="other", last_name="name")
    User.objects.filter(pk=second_user.pk).update(first_name=ANONYMIZED_FIRST_NAME, last_name=ANONYMIZED_LAST_NAME)
    output = io.StringIO()
    errors = io.StringIO()

    with patch_method(UserActions.anonymize, side_effect=RuntimeError("anony.mous@foo.com")):
        call_command("reanonymize_users", stdout=output, stderr=errors)

    assert errors.getvalue() == (
        f"Failed to anonymize user {first_user.pk}: RuntimeError\n"
        f"Failed to anonymize user {second_user.pk}: RuntimeError\n"
    )
    assert output.getvalue() == (
        f"Found 2 anonymized users.\nDone. Anonymized 0 of 2 users.\nFailed users: {first_user.pk}, {second_user.pk}\n"
    )
