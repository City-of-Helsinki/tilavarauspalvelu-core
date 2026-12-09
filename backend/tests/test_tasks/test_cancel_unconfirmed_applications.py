import datetime
import uuid
from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
from freezegun import freeze_time

from tilavarauspalvelu.enums import (
    AccessType,
    ApplicationSubscriptionStatus,
    ReservationCancelReasonChoice,
    ReservationStateChoice,
)
from tilavarauspalvelu.integrations.keyless_entry import PindoraService
from tilavarauspalvelu.integrations.keyless_entry.exceptions import PindoraAPIError, PindoraNotFoundError
from tilavarauspalvelu.integrations.sentry import SentryLogger
from tilavarauspalvelu.integrations.verkkokauppa.order.exceptions import CancelOrderError
from tilavarauspalvelu.integrations.verkkokauppa.order.types import WebShopOrderStatus
from tilavarauspalvelu.integrations.verkkokauppa.verkkokauppa_api_client import VerkkokauppaAPIClient
from tilavarauspalvelu.models import ApplicationSection, ApplicationSubscription, Reservation
from tilavarauspalvelu.tasks import cancel_unconfirmed_applications_task
from utils.date_utils import local_datetime

from tests.factories import (
    ApplicationSectionFactory,
    ApplicationSubscriptionFactory,
    OrderFactory,
    ReservationFactory,
    ReservationSeriesFactory,
)
from tests.factories.application import ApplicationBuilder
from tests.helpers import as_mock, patch_method

if TYPE_CHECKING:
    from django.core.mail import EmailMultiAlternatives
    from pytest_django import Settings

    from tilavarauspalvelu.models import Application

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


# ── Helpers ──


NOW = local_datetime(2024, 1, 1, 12)
DEADLINE_PASSED = local_datetime(2024, 1, 1, 11)
DEADLINE_NOT_PASSED = local_datetime(2024, 1, 1, 13)
FUTURE_RESERVATION_BEGINS_AT = local_datetime(2024, 2, 1, 10)


def create_application_with_reservation(
    *,
    confirmation_deadline: datetime.datetime | None,
    amount: Decimal = Decimal(10),
    begins_at: datetime.datetime = FUTURE_RESERVATION_BEGINS_AT,
    access_type: AccessType = AccessType.UNRESTRICTED,
) -> Application:
    application = (
        ApplicationBuilder()
        .results_sent(sections=False)
        .create(application_round__confirmation_deadline=confirmation_deadline)
    )
    section = ApplicationSectionFactory.create(application=application)
    series = ReservationSeriesFactory.create(allocated_time_slot__reservation_unit_option__application_section=section)
    ReservationFactory.create(
        reservation_series=series,
        state=ReservationStateChoice.CONFIRMED,
        begins_at=begins_at,
        ends_at=begins_at + datetime.timedelta(hours=1),
        price_lines__amount=amount,
        access_type=access_type,
    )
    return application


def get_reservation(application: Application) -> Reservation:
    return Reservation.objects.get(
        reservation_series__allocated_time_slot__reservation_unit_option__application_section__application=application,
    )


# ── Cancellation after the deadline ──


@patch_method(VerkkokauppaAPIClient.cancel_order)
@freeze_time(NOW)
def test_cancel_unconfirmed_applications__draft_subscription(
    outbox: list[EmailMultiAlternatives], settings: Settings
) -> None:
    settings.SEND_EMAILS = True

    application = create_application_with_reservation(confirmation_deadline=DEADLINE_PASSED)
    subscription = ApplicationSubscriptionFactory.create(application=application)

    as_mock(VerkkokauppaAPIClient.cancel_order).return_value = OrderFactory.create(
        status=WebShopOrderStatus.CANCELLED,
    )

    cancel_unconfirmed_applications_task()

    as_mock(VerkkokauppaAPIClient.cancel_order).assert_called_once_with(
        order_uuid=subscription.remote_id,
        user_uuid=application.user.uuid,
    )

    subscription = ApplicationSubscription.objects.get(pk=subscription.pk)
    assert subscription.status == ApplicationSubscriptionStatus.CANCELLED

    reservation = get_reservation(application)
    assert reservation.state == ReservationStateChoice.CANCELLED
    assert reservation.cancel_reason == ReservationCancelReasonChoice.NOT_CONFIRMED

    assert len(outbox) == 1
    assert outbox[0].subject == "Your application has been cancelled"


@patch_method(VerkkokauppaAPIClient.cancel_order)
@freeze_time(NOW)
def test_cancel_unconfirmed_applications__no_subscription(
    outbox: list[EmailMultiAlternatives], settings: Settings
) -> None:
    settings.SEND_EMAILS = True

    application = create_application_with_reservation(confirmation_deadline=DEADLINE_PASSED)

    cancel_unconfirmed_applications_task()

    assert as_mock(VerkkokauppaAPIClient.cancel_order).called is False

    reservation = get_reservation(application)
    assert reservation.state == ReservationStateChoice.CANCELLED
    assert reservation.cancel_reason == ReservationCancelReasonChoice.NOT_CONFIRMED

    assert len(outbox) == 1


@patch_method(VerkkokauppaAPIClient.cancel_order)
@freeze_time(NOW)
def test_cancel_unconfirmed_applications__cancelled_subscription(
    outbox: list[EmailMultiAlternatives], settings: Settings
) -> None:
    settings.SEND_EMAILS = True

    application = create_application_with_reservation(confirmation_deadline=DEADLINE_PASSED)
    ApplicationSubscriptionFactory.create(application=application, status=ApplicationSubscriptionStatus.CANCELLED)

    cancel_unconfirmed_applications_task()

    assert as_mock(VerkkokauppaAPIClient.cancel_order).called is False

    reservation = get_reservation(application)
    assert reservation.state == ReservationStateChoice.CANCELLED

    assert len(outbox) == 1


@patch_method(VerkkokauppaAPIClient.cancel_order)
@freeze_time(NOW)
def test_cancel_unconfirmed_applications__mock_webshop(settings: Settings) -> None:
    settings.MOCK_VERKKOKAUPPA_API_ENABLED = True

    application = create_application_with_reservation(confirmation_deadline=DEADLINE_PASSED)
    subscription = ApplicationSubscriptionFactory.create(application=application)

    cancel_unconfirmed_applications_task()

    assert as_mock(VerkkokauppaAPIClient.cancel_order).called is False

    subscription = ApplicationSubscription.objects.get(pk=subscription.pk)
    assert subscription.status == ApplicationSubscriptionStatus.CANCELLED


@patch_method(VerkkokauppaAPIClient.cancel_order, return_value=None)
@freeze_time(NOW)
def test_cancel_unconfirmed_applications__order_not_found_in_webshop() -> None:
    application = create_application_with_reservation(confirmation_deadline=DEADLINE_PASSED)
    subscription = ApplicationSubscriptionFactory.create(application=application)

    cancel_unconfirmed_applications_task()

    subscription = ApplicationSubscription.objects.get(pk=subscription.pk)
    assert subscription.status == ApplicationSubscriptionStatus.CANCELLED


@freeze_time(NOW)
def test_cancel_unconfirmed_applications__past_reservation_is_not_cancelled() -> None:
    application = create_application_with_reservation(
        confirmation_deadline=DEADLINE_PASSED,
        begins_at=local_datetime(2024, 1, 1, 10),
    )

    cancel_unconfirmed_applications_task()

    reservation = get_reservation(application)
    assert reservation.state == ReservationStateChoice.CONFIRMED


# ── No cancellation ──


@patch_method(VerkkokauppaAPIClient.cancel_order)
@freeze_time(NOW)
def test_cancel_unconfirmed_applications__deadline_not_passed(
    outbox: list[EmailMultiAlternatives], settings: Settings
) -> None:
    settings.SEND_EMAILS = True

    application = create_application_with_reservation(confirmation_deadline=DEADLINE_NOT_PASSED)
    subscription = ApplicationSubscriptionFactory.create(application=application)

    cancel_unconfirmed_applications_task()

    assert as_mock(VerkkokauppaAPIClient.cancel_order).called is False

    subscription = ApplicationSubscription.objects.get(pk=subscription.pk)
    assert subscription.status == ApplicationSubscriptionStatus.DRAFT

    reservation = get_reservation(application)
    assert reservation.state == ReservationStateChoice.CONFIRMED

    assert len(outbox) == 0


@freeze_time(NOW)
def test_cancel_unconfirmed_applications__no_deadline(outbox: list[EmailMultiAlternatives], settings: Settings) -> None:
    settings.SEND_EMAILS = True

    application = create_application_with_reservation(confirmation_deadline=None)

    cancel_unconfirmed_applications_task()

    reservation = get_reservation(application)
    assert reservation.state == ReservationStateChoice.CONFIRMED

    assert len(outbox) == 0


@patch_method(VerkkokauppaAPIClient.cancel_order)
@freeze_time(NOW)
def test_cancel_unconfirmed_applications__confirmed_subscription(
    outbox: list[EmailMultiAlternatives], settings: Settings
) -> None:
    settings.SEND_EMAILS = True

    application = create_application_with_reservation(confirmation_deadline=DEADLINE_PASSED)
    subscription = ApplicationSubscriptionFactory.create(
        application=application,
        status=ApplicationSubscriptionStatus.CONFIRMED,
        subscription_id=uuid.uuid4(),
        confirmed_at=DEADLINE_PASSED,
    )

    cancel_unconfirmed_applications_task()

    assert as_mock(VerkkokauppaAPIClient.cancel_order).called is False

    subscription = ApplicationSubscription.objects.get(pk=subscription.pk)
    assert subscription.status == ApplicationSubscriptionStatus.CONFIRMED

    reservation = get_reservation(application)
    assert reservation.state == ReservationStateChoice.CONFIRMED

    assert len(outbox) == 0


@freeze_time(NOW)
def test_cancel_unconfirmed_applications__free_application(
    outbox: list[EmailMultiAlternatives], settings: Settings
) -> None:
    settings.SEND_EMAILS = True

    application = create_application_with_reservation(confirmation_deadline=DEADLINE_PASSED, amount=Decimal(0))

    cancel_unconfirmed_applications_task()

    reservation = get_reservation(application)
    assert reservation.state == ReservationStateChoice.CONFIRMED

    assert len(outbox) == 0


# ── Second run ──


@patch_method(VerkkokauppaAPIClient.cancel_order)
@freeze_time(NOW)
def test_cancel_unconfirmed_applications__second_run_does_nothing(
    outbox: list[EmailMultiAlternatives], settings: Settings
) -> None:
    settings.SEND_EMAILS = True

    application = create_application_with_reservation(confirmation_deadline=DEADLINE_PASSED)
    ApplicationSubscriptionFactory.create(application=application)

    as_mock(VerkkokauppaAPIClient.cancel_order).return_value = OrderFactory.create(
        status=WebShopOrderStatus.CANCELLED,
    )

    cancel_unconfirmed_applications_task()
    cancel_unconfirmed_applications_task()

    assert as_mock(VerkkokauppaAPIClient.cancel_order).call_count == 1
    assert len(outbox) == 1


# ── Access codes ──


@patch_method(PindoraService.reschedule_access_code)
@freeze_time(NOW)
def test_cancel_unconfirmed_applications__access_code__rescheduled() -> None:
    application = create_application_with_reservation(
        confirmation_deadline=DEADLINE_PASSED,
        access_type=AccessType.ACCESS_CODE,
    )
    section = ApplicationSection.objects.get(application=application)

    cancel_unconfirmed_applications_task()

    reservation = get_reservation(application)
    assert reservation.state == ReservationStateChoice.CANCELLED

    as_mock(PindoraService.reschedule_access_code).assert_called_once_with(section)


@patch_method(PindoraService.reschedule_access_code)
@freeze_time(NOW)
def test_cancel_unconfirmed_applications__access_code__no_access_code() -> None:
    application = create_application_with_reservation(confirmation_deadline=DEADLINE_PASSED)

    cancel_unconfirmed_applications_task()

    reservation = get_reservation(application)
    assert reservation.state == ReservationStateChoice.CANCELLED

    assert as_mock(PindoraService.reschedule_access_code).called is False


@patch_method(PindoraService.reschedule_access_code, side_effect=PindoraNotFoundError("Not found"))
@patch_method(SentryLogger.log_exception)
@freeze_time(NOW)
def test_cancel_unconfirmed_applications__access_code__not_found_in_pindora(
    outbox: list[EmailMultiAlternatives],
    settings: Settings,
) -> None:
    settings.SEND_EMAILS = True

    application = create_application_with_reservation(
        confirmation_deadline=DEADLINE_PASSED,
        access_type=AccessType.ACCESS_CODE,
    )

    cancel_unconfirmed_applications_task()

    reservation = get_reservation(application)
    assert reservation.state == ReservationStateChoice.CANCELLED

    assert as_mock(SentryLogger.log_exception).called is False
    assert len(outbox) == 1


@patch_method(PindoraService.reschedule_access_code, side_effect=PindoraAPIError("Pindora error"))
@patch_method(SentryLogger.log_exception)
@freeze_time(NOW)
def test_cancel_unconfirmed_applications__access_code__pindora_error(
    outbox: list[EmailMultiAlternatives],
    settings: Settings,
) -> None:
    settings.SEND_EMAILS = True

    application = create_application_with_reservation(
        confirmation_deadline=DEADLINE_PASSED,
        access_type=AccessType.ACCESS_CODE,
    )
    section = ApplicationSection.objects.get(application=application)

    cancel_unconfirmed_applications_task()

    reservation = get_reservation(application)
    assert reservation.state == ReservationStateChoice.CANCELLED

    assert as_mock(SentryLogger.log_exception).call_count == 1
    assert as_mock(SentryLogger.log_exception).call_args.kwargs == {
        "details": "Pindora: Failed to reschedule the access code of a cancelled unconfirmed application.",
        "application_section": section.pk,
    }
    assert len(outbox) == 1


# ── Webshop errors ──


@patch_method(VerkkokauppaAPIClient.cancel_order)
@patch_method(SentryLogger.log_message)
@freeze_time(NOW)
def test_cancel_unconfirmed_applications__webshop_error(
    outbox: list[EmailMultiAlternatives], settings: Settings
) -> None:
    settings.SEND_EMAILS = True

    application = create_application_with_reservation(confirmation_deadline=DEADLINE_PASSED)
    subscription = ApplicationSubscriptionFactory.create(application=application)

    as_mock(VerkkokauppaAPIClient.cancel_order).side_effect = CancelOrderError("Order cancellation failed")

    cancel_unconfirmed_applications_task()

    subscription = ApplicationSubscription.objects.get(pk=subscription.pk)
    assert subscription.status == ApplicationSubscriptionStatus.DRAFT

    reservation = get_reservation(application)
    assert reservation.state == ReservationStateChoice.CANCELLED

    assert len(outbox) == 1

    assert as_mock(SentryLogger.log_message).call_count == 1
    assert as_mock(SentryLogger.log_message).call_args.args[0] == (
        "Verkkokauppa: Failed to cancel the order of an application subscription."
    )


@patch_method(VerkkokauppaAPIClient.cancel_order)
@patch_method(SentryLogger.log_message)
@freeze_time(NOW)
def test_cancel_unconfirmed_applications__webshop_error__next_run_cancels_order(
    outbox: list[EmailMultiAlternatives], settings: Settings
) -> None:
    settings.SEND_EMAILS = True

    application = create_application_with_reservation(confirmation_deadline=DEADLINE_PASSED)
    subscription = ApplicationSubscriptionFactory.create(application=application)

    as_mock(VerkkokauppaAPIClient.cancel_order).side_effect = CancelOrderError("Order cancellation failed")
    cancel_unconfirmed_applications_task()

    as_mock(VerkkokauppaAPIClient.cancel_order).side_effect = None
    as_mock(VerkkokauppaAPIClient.cancel_order).return_value = OrderFactory.create(
        status=WebShopOrderStatus.CANCELLED,
    )
    cancel_unconfirmed_applications_task()

    assert as_mock(VerkkokauppaAPIClient.cancel_order).call_count == 2

    subscription = ApplicationSubscription.objects.get(pk=subscription.pk)
    assert subscription.status == ApplicationSubscriptionStatus.CANCELLED

    assert len(outbox) == 1


@patch_method(VerkkokauppaAPIClient.cancel_order)
@patch_method(SentryLogger.log_message)
@freeze_time(NOW)
def test_cancel_unconfirmed_applications__webshop_did_not_cancel_order() -> None:
    application = create_application_with_reservation(confirmation_deadline=DEADLINE_PASSED)
    subscription = ApplicationSubscriptionFactory.create(application=application)

    as_mock(VerkkokauppaAPIClient.cancel_order).return_value = OrderFactory.create(
        status=WebShopOrderStatus.CONFIRMED,
    )

    cancel_unconfirmed_applications_task()

    subscription = ApplicationSubscription.objects.get(pk=subscription.pk)
    assert subscription.status == ApplicationSubscriptionStatus.DRAFT

    reservation = get_reservation(application)
    assert reservation.state == ReservationStateChoice.CANCELLED

    assert as_mock(SentryLogger.log_message).call_count == 1
    assert as_mock(SentryLogger.log_message).call_args.args[0] == (
        "Verkkokauppa: The order of an application subscription was not cancelled."
    )
