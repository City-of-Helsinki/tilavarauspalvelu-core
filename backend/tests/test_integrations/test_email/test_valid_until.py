from smtplib import SMTPException
from typing import TYPE_CHECKING

import pytest
from django.core.mail import EmailMultiAlternatives

from tilavarauspalvelu.enums import ReservationCancelReasonChoice
from tilavarauspalvelu.integrations.email.main import EmailService
from tilavarauspalvelu.models import EmailMessage
from utils.date_utils import local_datetime

from tests.factories import ApplicationFactory, ApplicationRoundFactory, UserFactory
from tests.helpers import freeze_time, patch_method
from tests.test_graphql_api.test_reservation_series.helpers import create_reservation_series

if TYPE_CHECKING:
    from pytest_django import Settings

pytestmark = [
    pytest.mark.django_db,
]


# ── Validity over a daylight saving time change ──


# An email that cannot be sent is saved with its validity time.
# Summer time begins on 2026-03-29, so each validity time is after the change.
@freeze_time(local_datetime(2026, 3, 28, 12))
@patch_method(EmailMultiAlternatives.send, side_effect=SMTPException())
def test_email_valid_until__application_round_in_allocation__same_local_time(settings: Settings) -> None:
    settings.SEND_EMAILS = True
    settings.SEASONAL_BOOKING_ALLOCATION_EMAIL_VALID_DAYS = 14
    ApplicationFactory.create_in_status_in_allocation(in_allocation_notification_sent_at=None)

    EmailService.send_seasonal_booking_application_round_in_allocation_emails()

    assert EmailMessage.objects.get().valid_until == local_datetime(2026, 4, 11, 12)


@freeze_time(local_datetime(2026, 3, 28, 12))
@patch_method(EmailMultiAlternatives.send, side_effect=SMTPException())
def test_email_valid_until__application_round_handled__same_local_time(settings: Settings) -> None:
    settings.SEND_EMAILS = True
    settings.SEASONAL_BOOKING_HANDLED_EMAIL_VALID_DAYS = 30
    application_round = ApplicationRoundFactory.create_in_status_results_sent()
    ApplicationFactory.create_in_status_handled(application_round=application_round)

    EmailService.send_seasonal_booking_application_round_handled_emails()

    assert EmailMessage.objects.get().valid_until == local_datetime(2026, 4, 27, 12)


@freeze_time(local_datetime(2026, 3, 28, 12))
@patch_method(EmailMultiAlternatives.send, side_effect=SMTPException())
def test_email_valid_until__seasonal_booking_cancelled_all__same_local_time(settings: Settings) -> None:
    settings.SEND_EMAILS = True
    settings.SEASONAL_BOOKING_CANCEL_ALL_EMAIL_VALID_DAYS = 1
    application = ApplicationFactory.create_in_status_results_sent()
    application_section = application.application_sections.get()
    create_reservation_series(
        user=application.user,
        allocated_time_slot__reservation_unit_option__application_section=application_section,
        reservations__cancel_reason=ReservationCancelReasonChoice.CHANGE_OF_PLANS,
    )

    EmailService.send_seasonal_booking_cancelled_all_email(application_section=application_section)

    assert EmailMessage.objects.get().valid_until == local_datetime(2026, 3, 29, 12)


@freeze_time(local_datetime(2026, 3, 28, 12))
@patch_method(EmailMultiAlternatives.send, side_effect=SMTPException())
def test_email_valid_until__user_permissions_deactivation__same_local_time(settings: Settings) -> None:
    settings.SEND_EMAILS = True
    settings.PERMISSIONS_VALID_FROM_LAST_LOGIN_DAYS = 10
    settings.PERMISSION_NOTIFICATION_BEFORE_DAYS = 5
    UserFactory.create_superuser(email="user@email.com", last_login=local_datetime(2026, 3, 1, 12))

    EmailService.send_user_permissions_deactivation_emails()

    assert EmailMessage.objects.get().valid_until == local_datetime(2026, 4, 2, 12)


@freeze_time(local_datetime(2026, 3, 28, 12))
@patch_method(EmailMultiAlternatives.send, side_effect=SMTPException())
def test_email_valid_until__user_anonymization__same_local_time(settings: Settings) -> None:
    settings.SEND_EMAILS = True
    settings.ANONYMIZE_USER_IF_LAST_LOGIN_IS_OLDER_THAN_DAYS = 10
    settings.ANONYMIZATION_NOTIFICATION_BEFORE_DAYS = 5
    UserFactory.create(email="user@email.com", last_login=local_datetime(2026, 3, 1, 12))

    EmailService.send_user_anonymization_emails()

    assert EmailMessage.objects.get().valid_until == local_datetime(2026, 4, 2, 12)
