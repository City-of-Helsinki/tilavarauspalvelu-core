import datetime
import uuid
from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
from freezegun import freeze_time

from tilavarauspalvelu.enums import ApplicationSubscriptionStatus, Language, ReservationStateChoice
from tilavarauspalvelu.exceptions import (
    ApplicationDoesNotRequireConfirmationError,
    ApplicationSubscriptionCancelledError,
)
from tilavarauspalvelu.integrations.sentry import SentryLogger
from tilavarauspalvelu.models import ApplicationSubscription
from utils.date_utils import local_datetime

from tests.factories import (
    ApplicationSectionFactory,
    ApplicationSubscriptionFactory,
    ReservationFactory,
    ReservationSeriesFactory,
)
from tests.factories.application import ApplicationBuilder
from tests.helpers import as_mock, exact, patch_method

if TYPE_CHECKING:
    from django.core.mail import EmailMultiAlternatives
    from pytest_django import DjangoCaptureOnCommitCallbacks, Settings

    from tilavarauspalvelu.models import Application

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


# ── Helpers ──


def create_application_with_price(*, amount: Decimal) -> Application:
    application = ApplicationBuilder().results_sent(sections=False).create()
    section = ApplicationSectionFactory.create(application=application)
    series = ReservationSeriesFactory.create(allocated_time_slot__reservation_unit_option__application_section=section)
    ReservationFactory.create(
        reservation_series=series,
        state=ReservationStateChoice.CONFIRMED,
        price_lines__amount=amount,
    )
    return application


# ── Confirm ──


@freeze_time("2024-01-01T12:00:00+02:00")
def test_application_subscription__confirm__sends_email_in_preferred_language_of_user(
    settings: Settings,
    outbox: list[EmailMultiAlternatives],
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
) -> None:
    settings.SEND_EMAILS = True

    application = create_application_with_price(amount=Decimal(10))
    application.user.preferred_language = Language.EN
    application.user.save(update_fields=["preferred_language"])
    subscription = ApplicationSubscriptionFactory.create(application=application, language=Language.FI)
    subscription_id = uuid.uuid4()

    with django_capture_on_commit_callbacks(execute=True):
        subscription.actions.confirm(subscription_id=subscription_id)

    subscription = ApplicationSubscription.objects.get(pk=subscription.pk)
    assert subscription.status == ApplicationSubscriptionStatus.CONFIRMED
    assert subscription.subscription_id == subscription_id
    assert subscription.confirmed_at == local_datetime()

    assert len(outbox) == 1
    assert outbox[0].subject == "Your application has been confirmed"


@patch_method(SentryLogger.log_message)
def test_application_subscription__confirm__second_call_does_nothing(
    settings: Settings,
    outbox: list[EmailMultiAlternatives],
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
) -> None:
    settings.SEND_EMAILS = True

    application = create_application_with_price(amount=Decimal(10))
    subscription_id = uuid.uuid4()
    confirmed_at = local_datetime() - datetime.timedelta(hours=1)
    subscription = ApplicationSubscriptionFactory.create(
        application=application,
        status=ApplicationSubscriptionStatus.CONFIRMED,
        subscription_id=subscription_id,
        confirmed_at=confirmed_at,
    )

    with django_capture_on_commit_callbacks(execute=True):
        subscription.actions.confirm(subscription_id=subscription_id)

    subscription = ApplicationSubscription.objects.get(pk=subscription.pk)
    assert subscription.status == ApplicationSubscriptionStatus.CONFIRMED
    assert subscription.subscription_id == subscription_id
    assert subscription.confirmed_at == confirmed_at

    assert len(outbox) == 0

    assert as_mock(SentryLogger.log_message).call_count == 0


@patch_method(SentryLogger.log_message)
def test_application_subscription__confirm__second_call_with_another_subscription_id(
    settings: Settings,
    outbox: list[EmailMultiAlternatives],
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
) -> None:
    settings.SEND_EMAILS = True

    application = create_application_with_price(amount=Decimal(10))
    first_subscription_id = uuid.uuid4()
    confirmed_at = local_datetime() - datetime.timedelta(hours=1)
    subscription = ApplicationSubscriptionFactory.create(
        application=application,
        status=ApplicationSubscriptionStatus.CONFIRMED,
        subscription_id=first_subscription_id,
        confirmed_at=confirmed_at,
    )

    with django_capture_on_commit_callbacks(execute=True):
        subscription.actions.confirm(subscription_id=uuid.uuid4())

    subscription = ApplicationSubscription.objects.get(pk=subscription.pk)
    assert subscription.status == ApplicationSubscriptionStatus.CONFIRMED
    assert subscription.subscription_id == first_subscription_id
    assert subscription.confirmed_at == confirmed_at

    assert len(outbox) == 0

    msg = "Verkkokauppa: Another subscription was created for a confirmed application subscription."
    assert as_mock(SentryLogger.log_message).call_count == 1
    assert as_mock(SentryLogger.log_message).call_args.args[0] == msg
    details = as_mock(SentryLogger.log_message).call_args.kwargs["details"]
    assert details["confirmed_subscription_id"] == str(first_subscription_id)


@patch_method(SentryLogger.log_message)
def test_application_subscription__confirm__free_application(
    settings: Settings,
    outbox: list[EmailMultiAlternatives],
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
) -> None:
    settings.SEND_EMAILS = True

    application = create_application_with_price(amount=Decimal(0))
    subscription = ApplicationSubscriptionFactory.create(application=application)

    msg = "Verkkokauppa: Subscription was created for an application that does not require confirmation."
    with (
        django_capture_on_commit_callbacks(execute=True),
        pytest.raises(ApplicationDoesNotRequireConfirmationError, match=exact(msg)),
    ):
        subscription.actions.confirm(subscription_id=uuid.uuid4())

    subscription = ApplicationSubscription.objects.get(pk=subscription.pk)
    assert subscription.status == ApplicationSubscriptionStatus.DRAFT
    assert subscription.subscription_id is None
    assert subscription.confirmed_at is None

    assert len(outbox) == 0

    assert as_mock(SentryLogger.log_message).call_count == 1
    assert as_mock(SentryLogger.log_message).call_args.args[0] == msg


@patch_method(SentryLogger.log_message)
def test_application_subscription__confirm__cancelled_subscription(
    settings: Settings,
    outbox: list[EmailMultiAlternatives],
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
) -> None:
    settings.SEND_EMAILS = True

    application = create_application_with_price(amount=Decimal(10))
    subscription = ApplicationSubscriptionFactory.create(
        application=application,
        status=ApplicationSubscriptionStatus.CANCELLED,
    )

    msg = "Verkkokauppa: Subscription was created for a cancelled application subscription."
    with (
        django_capture_on_commit_callbacks(execute=True),
        pytest.raises(ApplicationSubscriptionCancelledError, match=exact(msg)),
    ):
        subscription.actions.confirm(subscription_id=uuid.uuid4())

    subscription = ApplicationSubscription.objects.get(pk=subscription.pk)
    assert subscription.status == ApplicationSubscriptionStatus.CANCELLED
    assert subscription.subscription_id is None
    assert subscription.confirmed_at is None

    assert len(outbox) == 0

    assert as_mock(SentryLogger.log_message).call_count == 1
    assert as_mock(SentryLogger.log_message).call_args.args[0] == msg
