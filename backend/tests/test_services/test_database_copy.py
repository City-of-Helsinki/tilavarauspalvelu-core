import datetime
import io
import uuid
from typing import TYPE_CHECKING, Any

import pytest
from auditlog.models import LogEntry
from django.contrib.admin.models import CHANGE
from django.contrib.admin.models import LogEntry as AdminLogEntry
from django.contrib.contenttypes.models import ContentType
from django.core.management import CommandError, call_command
from django.db import connection, models
from django_celery_results.models import TaskResult
from helusers.models import OIDCBackChannelLogoutEvent
from social_django.models import UserSocialAuth

from tilavarauspalvelu.constants import ANONYMIZED, ANONYMIZED_USER_USERNAME
from tilavarauspalvelu.enums import ReservationTypeChoice, ReserveeType, UserRoleChoice
from tilavarauspalvelu.models import (
    Application,
    GeneralRole,
    PaymentOrder,
    PersonalInfoViewLog,
    Reservation,
    ReservationSeries,
    ReservationStatistic,
    UnitRole,
    User,
)
from tilavarauspalvelu.services.database_copy import (
    COPY_FIRST_NAME,
    COPY_USERNAME_PREFIX,
    EMPTIED_MODELS,
    KEPT_USER_MODELS,
    KEPT_USER_RELATION_MODELS,
)
from tilavarauspalvelu.services.personal_data import ANONYMIZED_MODELS, DELETED_MODELS, SHORT_LIVED_MODELS

from tests.factories import (
    ApplicationFactory,
    ApplicationSectionFactory,
    EmailMessageFactory,
    GeneralRoleFactory,
    PaymentOrderFactory,
    ReservationFactory,
    UnitRoleFactory,
    UserFactory,
    UserSocialAuthFactory,
)
from tests.helpers import exact

if TYPE_CHECKING:
    from pytest_django import Settings

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


# ── Helpers ──


@pytest.fixture
def scrub_enabled(settings: Settings) -> None:
    settings.DATABASE_COPY_SCRUB_ENABLED = True


def scrub_database_copy(*args: str) -> str:
    stdout = io.StringIO()
    call_command("scrub_database_copy", "--database-name", connection.settings_dict["NAME"], *args, stdout=stdout)
    return stdout.getvalue()


def personal_values(instance: models.Model, *, field_names: frozenset[str]) -> dict[str, Any]:
    values: dict[str, Any] = {}
    for field_name in field_names:
        field = instance._meta.get_field(field_name)
        assert isinstance(field, models.Field)
        values[f"{instance._meta.label}.{field_name}"] = field.value_from_object(instance)
    return values


# ── Classification ──


def test_database_copy__every_deleted_model_is_kept_or_emptied() -> None:
    groups: list[set[type[models.Model]]] = [
        set(KEPT_USER_MODELS),
        set(KEPT_USER_RELATION_MODELS),
        set(EMPTIED_MODELS & DELETED_MODELS),
    ]

    classified_models = [model for group in groups for model in group]

    assert set(classified_models) == set(DELETED_MODELS)
    assert len(classified_models) == len(set(classified_models))
    assert SHORT_LIVED_MODELS <= EMPTIED_MODELS


@pytest.mark.parametrize("model", list(KEPT_USER_MODELS), ids=lambda model: model._meta.label)
def test_database_copy__every_field_of_kept_user_models_is_classified(model: type[models.Model]) -> None:
    fields = KEPT_USER_MODELS[model]
    concrete_fields = {field.name for field in model._meta.concrete_fields}

    assert fields.personal_fields & fields.other_fields == set()
    assert concrete_fields - fields.personal_fields - fields.other_fields == set()
    assert (fields.personal_fields | fields.other_fields) - concrete_fields == set()


# ── Scrub ──


@pytest.mark.usefixtures("scrub_enabled")
def test_database_copy__every_personal_field_changes() -> None:
    user = UserFactory.create(email="user@example.com", department_name="Department", profile_id="profile")

    reservation = ReservationFactory.create(
        user=user,
        reservee_type=ReserveeType.COMPANY,
        reservee_identifier="1234567-8",
        reservee_organisation_name="Company Oy",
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
        organisation_name="Association ry",
        organisation_email="association@example.com",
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

    assert reservation.reservation_series is not None

    instances: list[models.Model] = [
        reservation,
        reservation.reservation_series,
        application,
        application_section,
        payment_order,
        statistic,
    ]
    assert {type(instance) for instance in instances} == set(ANONYMIZED_MODELS) - EMPTIED_MODELS

    # The copy keeps the relations to the users, and scrubs the user rows instead.
    personal_fields = {
        type(instance): frozenset(
            field_name
            for field_name in ANONYMIZED_MODELS[type(instance)].personal_fields
            if instance._meta.get_field(field_name).related_model is not User
        )
        for instance in instances
    }
    personal_fields[User] = KEPT_USER_MODELS[User].personal_fields

    values_before: dict[str, Any] = {}
    for instance in [*instances, user]:
        values_before |= personal_values(instance, field_names=personal_fields[type(instance)])

    scrub_database_copy()

    values_after: dict[str, Any] = {}
    for instance in [*instances, user]:
        instance.refresh_from_db()
        values_after |= personal_values(instance, field_names=personal_fields[type(instance)])

    unchanged_fields = {key for key, value in values_after.items() if values_before[key] == value}
    assert unchanged_fields == set()


@pytest.mark.usefixtures("scrub_enabled")
def test_database_copy__emptied_models_have_no_rows() -> None:
    user = UserFactory.create()
    reservation = ReservationFactory.create(user=user)

    UserSocialAuthFactory.create(user=user)
    OIDCBackChannelLogoutEvent.objects.create(iss="issuer", sub=str(user.uuid), sid="session")
    EmailMessageFactory.create()
    TaskResult.objects.create(task_id="task", status="FAILURE", result='{"exc_message": "user@example.com"}')
    PersonalInfoViewLog.objects.create(
        user=user,
        viewer_user=user,
        viewer_username=user.username,
        viewer_user_email=user.email,
        viewer_user_full_name=user.get_full_name(),
        field="date_of_birth",
    )
    LogEntry.objects.create(
        content_type=ContentType.objects.get_for_model(reservation),
        object_pk=str(reservation.pk),
        object_id=reservation.pk,
        object_repr=str(reservation),
        action=LogEntry.Action.CREATE,
        actor=user,
    )
    AdminLogEntry.objects.create(
        user=user,
        content_type=ContentType.objects.get_for_model(User),
        object_id=str(user.pk),
        object_repr=str(user),
        action_flag=CHANGE,
    )

    scrub_database_copy()

    models_with_rows = {model._meta.label for model in EMPTIED_MODELS if model._default_manager.exists()}
    assert models_with_rows == set()


@pytest.mark.usefixtures("scrub_enabled")
@pytest.mark.parametrize("reservation_type", ReservationTypeChoice.should_not_anonymize)
def test_database_copy__staff_reservation_is_scrubbed(reservation_type: str) -> None:
    reservation = ReservationFactory.create(type=reservation_type, name="Staff", working_memo="Memo")

    scrub_database_copy()

    reservation = Reservation.objects.get(pk=reservation.pk)
    assert reservation.name == ANONYMIZED
    assert reservation.working_memo == ""


@pytest.mark.usefixtures("scrub_enabled")
def test_database_copy__users_and_roles_are_kept() -> None:
    customer = UserFactory.create(date_of_birth=datetime.date(1990, 5, 17))
    unit_role_user = UserFactory.create()
    general_role_user = UserFactory.create()
    superuser = UserFactory.create(is_superuser=True)
    unit_role = UnitRoleFactory.create(user=unit_role_user, role=UserRoleChoice.HANDLER)
    general_role = GeneralRoleFactory.create(user=general_role_user, role=UserRoleChoice.ADMIN)
    first_reservation = ReservationFactory.create(user=customer)
    second_reservation = ReservationFactory.create(user=customer)

    scrub_database_copy()

    customer_after = User.objects.get(pk=customer.pk)
    assert customer_after.username == f"{COPY_USERNAME_PREFIX}{customer.pk}"
    assert customer_after.first_name == COPY_FIRST_NAME
    assert customer_after.last_name == str(customer.pk)
    assert customer_after.email == ""
    assert customer_after.has_usable_password() is False
    assert customer_after.date_of_birth == datetime.date(1990, 1, 1)
    assert customer_after.uuid != customer.uuid

    assert Reservation.objects.get(pk=first_reservation.pk).user_id == customer.pk
    assert Reservation.objects.get(pk=second_reservation.pk).user_id == customer.pk

    assert User.objects.get(pk=unit_role_user.pk).uuid == unit_role_user.uuid
    assert User.objects.get(pk=general_role_user.pk).uuid == general_role_user.uuid
    assert User.objects.get(pk=superuser.pk).uuid == superuser.uuid

    unit_role = UnitRole.objects.get(pk=unit_role.pk)
    assert unit_role.user_id == unit_role_user.pk
    assert unit_role.role == UserRoleChoice.HANDLER

    general_role = GeneralRole.objects.get(pk=general_role.pk)
    assert general_role.user_id == general_role_user.pk
    assert general_role.role == UserRoleChoice.ADMIN


@pytest.mark.usefixtures("scrub_enabled")
def test_database_copy__anonymized_user_is_not_changed() -> None:
    anonymized_user = User.objects.get_anonymized_user()

    scrub_database_copy()

    anonymized_user_after = User.objects.get(pk=anonymized_user.pk)
    assert anonymized_user_after.username == ANONYMIZED_USER_USERNAME
    assert anonymized_user_after.uuid == anonymized_user.uuid
    assert anonymized_user_after.tvp_uuid == anonymized_user.tvp_uuid


@pytest.mark.usefixtures("scrub_enabled")
def test_database_copy__new_ids_match_between_tables() -> None:
    user = UserFactory.create()
    first_reservation = ReservationFactory.create(user=user, reservation_series__user=user)
    second_reservation = ReservationFactory.create(user=user)
    ReservationStatistic.for_reservation(first_reservation, save=True)
    ReservationStatistic.for_reservation(second_reservation, save=True)

    scrub_database_copy()

    user = User.objects.get(pk=user.pk)
    first_reservation = Reservation.objects.get(pk=first_reservation.pk)
    first_statistic = ReservationStatistic.objects.get(reservation=first_reservation)
    second_statistic = ReservationStatistic.objects.get(reservation=second_reservation)
    reservation_series = ReservationSeries.objects.get(reservations=first_reservation)

    assert first_statistic.reservee_uuid == str(user.tvp_uuid)
    assert second_statistic.reservee_uuid == str(user.tvp_uuid)
    assert first_statistic.reservation_uuid == str(first_reservation.ext_uuid)
    assert first_statistic.recurrence_uuid == str(reservation_series.ext_uuid)


@pytest.mark.usefixtures("scrub_enabled")
def test_database_copy__empty_values_stay_empty() -> None:
    user = UserFactory.create(profile_id="", date_of_birth=None)
    reservation = ReservationFactory.create(user=user, reservee_identifier="")
    application = ApplicationFactory.create(user=user, organisation_identifier="")
    payment_order = PaymentOrderFactory.create(reservation=reservation, remote_id=None, refund_id=None, payment_id="")
    statistic = ReservationStatistic.for_reservation(reservation, save=True)
    ReservationStatistic.objects.filter(pk=statistic.pk).update(reservee_uuid="", recurrence_uuid="")

    scrub_database_copy()

    user = User.objects.get(pk=user.pk)
    assert user.profile_id == ""
    assert user.date_of_birth is None

    assert Reservation.objects.get(pk=reservation.pk).reservee_identifier == ""
    assert Application.objects.get(pk=application.pk).organisation_identifier == ""

    payment_order = PaymentOrder.objects.get(pk=payment_order.pk)
    assert payment_order.remote_id is None
    assert payment_order.refund_id is None
    assert payment_order.payment_id == ""

    statistic = ReservationStatistic.objects.get(pk=statistic.pk)
    assert statistic.reservee_uuid == ""
    assert statistic.recurrence_uuid == ""


@pytest.mark.usefixtures("scrub_enabled")
def test_database_copy__payment_order_ids_change() -> None:
    remote_id = uuid.uuid4()
    refund_id = uuid.uuid4()
    payment_order = PaymentOrderFactory.create(
        remote_id=remote_id,
        refund_id=refund_id,
        payment_id="payment",
        checkout_url="https://example.com/checkout",
        receipt_url="https://example.com/receipt",
    )

    scrub_database_copy()

    payment_order = PaymentOrder.objects.get(pk=payment_order.pk)
    assert payment_order.remote_id not in {None, remote_id}
    assert payment_order.refund_id not in {None, refund_id}
    assert payment_order.payment_id not in {"", "payment"}
    assert payment_order.checkout_url == ""
    assert payment_order.receipt_url == ""


# ── Command ──


def test_database_copy__command__not_enabled() -> None:
    user = UserFactory.create(first_name="Original")

    msg = "DATABASE_COPY_SCRUB_ENABLED is not set. Set it only for the job that scrubs a database copy."
    with pytest.raises(CommandError, match=exact(msg)):
        scrub_database_copy()

    assert User.objects.get(pk=user.pk).first_name == "Original"


@pytest.mark.usefixtures("scrub_enabled")
def test_database_copy__command__wrong_database_name() -> None:
    user = UserFactory.create(first_name="Original")
    database_name = connection.settings_dict["NAME"]

    msg = f"The given database name does not match the database of the current settings: {database_name}"
    with pytest.raises(CommandError, match=exact(msg)):
        call_command("scrub_database_copy", "--database-name", "production", stdout=io.StringIO())

    assert User.objects.get(pk=user.pk).first_name == "Original"


@pytest.mark.usefixtures("scrub_enabled")
def test_database_copy__command__dry_run() -> None:
    user = UserFactory.create(first_name="Original")
    UserSocialAuthFactory.create(user=user)

    output = scrub_database_copy("--dry-run")

    assert "tilavarauspalvelu.User: 1 rows" in output.splitlines()
    assert "Dry run. Rolled back." in output.splitlines()
    assert User.objects.get(pk=user.pk).first_name == "Original"
    assert UserSocialAuth.objects.count() == 1


@pytest.mark.usefixtures("scrub_enabled")
def test_database_copy__command__output() -> None:
    UserFactory.create()
    ReservationFactory.create()

    output = scrub_database_copy()

    lines = output.splitlines()
    assert lines[-1] == "Done."
    assert {line.split(":")[0] for line in lines[:-1]} == {
        *(model._meta.label for model in EMPTIED_MODELS),
        "tilavarauspalvelu.Application",
        "tilavarauspalvelu.ApplicationSection",
        "tilavarauspalvelu.PaymentOrder",
        "tilavarauspalvelu.Reservation",
        "tilavarauspalvelu.ReservationSeries",
        "tilavarauspalvelu.ReservationStatistic",
        "tilavarauspalvelu.User",
    }
