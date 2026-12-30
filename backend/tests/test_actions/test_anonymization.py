import datetime
import uuid
from typing import TYPE_CHECKING

import pytest
from auditlog.models import LogEntry
from social_django.models import UserSocialAuth

from tilavarauspalvelu.enums import ApplicationStatusChoice, OrderStatus, ReservationNotification
from tilavarauspalvelu.models import GeneralRole, UnitRole, User
from tilavarauspalvelu.models.user.actions import (
    ANONYMIZED,
    ANONYMIZED_FIRST_NAME,
    ANONYMIZED_LAST_NAME,
    SENSITIVE_APPLICATION,
    SENSITIVE_RESERVATION,
)
from utils.date_utils import local_datetime

from tests.factories import (
    ApplicationFactory,
    ApplicationSectionFactory,
    GeneralRoleFactory,
    PaymentOrderFactory,
    ReservationFactory,
    UnitFactory,
    UnitRoleFactory,
    UserFactory,
    UserSocialAuthFactory,
)
from tests.factories.application import ApplicationBuilder
from tests.helpers import freeze_time

if TYPE_CHECKING:
    from pytest_django import Settings

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


def test_anonymization__user() -> None:
    mr_anonymous = UserFactory.create_superuser(
        username="anonym",
        first_name="anony",
        last_name="mous",
        email="anony.mous@foo.com",
        reservation_notification=ReservationNotification.ALL,
        profile_id="mouse",
    )
    UserSocialAuthFactory.create(user=mr_anonymous)

    # Add general role
    GeneralRoleFactory.create(user=mr_anonymous)

    # Add unit role
    unit = UnitFactory.create(name="Role testing unit")
    unit_role = UnitRoleFactory.create(user=mr_anonymous)
    unit_role.units.add(unit)

    old_user_uuid = mr_anonymous.uuid

    mr_anonymous.actions.anonymize_user()
    mr_anonymous.refresh_from_db()

    assert mr_anonymous.username == f"anonymized-{mr_anonymous.uuid}"
    assert mr_anonymous.first_name == ANONYMIZED_FIRST_NAME
    assert mr_anonymous.last_name == ANONYMIZED_LAST_NAME
    assert mr_anonymous.email == f"{mr_anonymous.first_name}.{mr_anonymous.last_name}@anonymized.net"
    assert mr_anonymous.uuid != old_user_uuid
    assert mr_anonymous.reservation_notification == ReservationNotification.NONE
    assert mr_anonymous.is_active is False
    assert mr_anonymous.is_superuser is False
    assert mr_anonymous.is_staff is False
    assert mr_anonymous.profile_id == ""

    assert GeneralRole.objects.filter(user=mr_anonymous).count() == 0
    assert UnitRole.objects.filter(user=mr_anonymous).count() == 0
    assert UserSocialAuth.objects.filter(user=mr_anonymous).count() == 0


def test_anonymization__application() -> None:
    mr_anonymous = UserFactory.create_superuser(
        username="anonym",
        first_name="anony",
        last_name="mous",
        email="anony.mous@foo.com",
        reservation_notification=ReservationNotification.ALL,
    )
    application = ApplicationFactory.create(user=mr_anonymous)
    app_section = ApplicationSectionFactory.create(application=application)
    other_application = ApplicationFactory.create()

    LogEntry.objects.log_create(application, force_log=True, action=LogEntry.Action.CREATE)
    LogEntry.objects.log_create(app_section, force_log=True, action=LogEntry.Action.CREATE)
    LogEntry.objects.log_create(other_application, force_log=True, action=LogEntry.Action.CREATE)

    mr_anonymous.actions.anonymize_user_applications()
    app_section.refresh_from_db()

    # Section
    assert app_section.name == SENSITIVE_APPLICATION
    assert app_section.multiple_reservations_per_day_wish == SENSITIVE_APPLICATION

    # Actual application
    application.refresh_from_db()
    assert application.additional_information == SENSITIVE_APPLICATION
    assert application.working_memo == SENSITIVE_APPLICATION

    # Application billing address
    assert application.billing_post_code == "99999"
    assert application.billing_street_address == ANONYMIZED
    assert application.billing_city == ANONYMIZED

    # Contact person
    assert application.contact_person_first_name == mr_anonymous.first_name
    assert application.contact_person_last_name == mr_anonymous.last_name
    assert application.contact_person_email == mr_anonymous.email
    assert application.contact_person_phone_number == ""

    # Organisation data should not be anonymized
    assert application.organisation_name != ANONYMIZED
    assert application.organisation_identifier != "1234567-2"
    assert application.organisation_email != mr_anonymous.email
    assert application.organisation_core_business != ANONYMIZED

    # Organisation address should not be anonymized
    assert application.organisation_post_code != "99999"
    assert application.organisation_street_address != ANONYMIZED
    assert application.organisation_city != ANONYMIZED

    # Audit log entries contain the original personal data
    assert LogEntry.objects.get_for_object(application).count() == 0
    assert LogEntry.objects.get_for_object(app_section).count() == 0
    assert LogEntry.objects.get_for_object(other_application).count() == 1


def test_anonymization__reservation() -> None:
    mr_anonymous = UserFactory.create_superuser(
        username="anonym",
        first_name="anony",
        last_name="mous",
        email="anony.mous@foo.com",
        reservation_notification=ReservationNotification.ALL,
    )
    reservation = ReservationFactory.create(
        user=mr_anonymous,
        reservee_address_zip="0100",
        free_of_charge_reason="Test reason",
        cancel_details="Test cancel details",
        handling_details="Test handling details",
        reservation_series__name="foo",
        reservation_series__description="bar",
    )

    LogEntry.objects.log_create(reservation, force_log=True, action=LogEntry.Action.CREATE)
    LogEntry.objects.log_create(reservation.reservation_series, force_log=True, action=LogEntry.Action.CREATE)

    mr_anonymous.actions.anonymize_user_reservations()
    reservation.refresh_from_db()

    assert reservation.name == ANONYMIZED
    assert reservation.description == ANONYMIZED
    assert reservation.reservee_first_name == mr_anonymous.first_name
    assert reservation.reservee_last_name == mr_anonymous.last_name
    assert reservation.reservee_email == mr_anonymous.email
    assert reservation.reservee_phone == ""
    assert reservation.reservee_address_zip == "99999"

    # Reservee_id and organisation name should not be anonymized
    assert reservation.reservee_identifier != "1234567-2"
    assert reservation.reservee_organisation_name != ANONYMIZED

    assert reservation.working_memo == ""
    assert reservation.free_of_charge_reason == SENSITIVE_RESERVATION
    assert reservation.cancel_details == SENSITIVE_RESERVATION
    assert reservation.handling_details == SENSITIVE_RESERVATION

    assert reservation.reservation_series is not None
    assert reservation.reservation_series.name == ANONYMIZED
    assert reservation.reservation_series.description == ANONYMIZED

    # Check that auditlog entries are removed also
    assert LogEntry.objects.get_for_object(reservation).count() == 0
    assert LogEntry.objects.get_for_object(reservation.reservation_series).count() == 0


@freeze_time("2024-01-01T00:00:00Z")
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


@freeze_time("2024-01-01T00:00:00Z")
def test_anonymization__anonymize_inactive_users(settings: Settings) -> None:
    settings.ANONYMIZE_USER_IF_LAST_LOGIN_IS_OLDER_THAN_DAYS = 10
    now = local_datetime()

    user_1 = UserFactory.create(first_name="foo", last_login=now - datetime.timedelta(days=11))
    user_2 = UserFactory.create(first_name="bar", last_login=now - datetime.timedelta(days=11))
    user_3 = UserFactory.create(first_name="baz", last_login=now - datetime.timedelta(days=10))
    user_4 = UserFactory.create(first_name="bax", last_login=None, date_joined=now - datetime.timedelta(days=11))

    # User 2 cannot be anonymized, since it has open reservations
    ReservationFactory.create(user=user_2, begins_at=now, ends_at=now + datetime.timedelta(days=1))

    User.objects.anonymize_inactive_users()

    user_1.refresh_from_db()
    user_2.refresh_from_db()
    user_3.refresh_from_db()
    user_4.refresh_from_db()

    assert user_1.first_name == ANONYMIZED_FIRST_NAME
    assert user_2.first_name == "bar"
    assert user_3.first_name == "baz"
    assert user_4.first_name == ANONYMIZED_FIRST_NAME
