from typing import TYPE_CHECKING

import pytest
from auditlog.models import LogEntry
from freezegun import freeze_time

from tilavarauspalvelu.enums import AccessType, ReservationStateChoice
from tilavarauspalvelu.integrations.email.main import EmailService
from tilavarauspalvelu.integrations.keyless_entry import PindoraService
from tilavarauspalvelu.integrations.keyless_entry.exceptions import PindoraAPIError, PindoraNotFoundError
from tilavarauspalvelu.models import ReservationStatistic
from utils.date_utils import local_datetime

from tests.factories import AllocatedTimeSlotFactory, ReservationDenyReasonFactory
from tests.helpers import as_mock, patch_method

from .helpers import DENY_SERIES_MUTATION, create_reservation_series

if TYPE_CHECKING:
    from collections.abc import Iterable

    from django.core.mail import EmailMultiAlternatives
    from pytest_django import DjangoCaptureOnCommitCallbacks, Settings

    from tilavarauspalvelu.models import Reservation

    from tests.helpers import GraphQLClient

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


@patch_method(EmailService.send_seasonal_booking_denied_series_email)
@freeze_time(local_datetime(year=2024, month=1, day=1))
def test_reservation_series__deny_series(graphql: GraphQLClient) -> None:
    reason = ReservationDenyReasonFactory.create()

    reservation_series = create_reservation_series()

    data = {
        "pk": reservation_series.pk,
        "denyReason": reason.pk,
        "handlingDetails": "Handling details",
    }

    graphql.login_with_superuser()
    response = graphql(DENY_SERIES_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    assert response.first_query_object == {"denied": 5, "future": 5}
    assert reservation_series.reservations.count() == 9

    future_reservations: Iterable[Reservation] = reservation_series.reservations.filter(begins_at__gt=local_datetime())
    past_reservations: Iterable[Reservation] = reservation_series.reservations.filter(begins_at__lte=local_datetime())

    assert all(reservation.state == ReservationStateChoice.DENIED for reservation in future_reservations)
    assert all(reservation.deny_reason == reason for reservation in future_reservations)
    assert all(reservation.handling_details == "Handling details" for reservation in future_reservations)
    assert all(reservation.handled_at == local_datetime() for reservation in future_reservations)

    assert all(reservation.state != ReservationStateChoice.DENIED for reservation in past_reservations)
    assert all(reservation.deny_reason != reason for reservation in past_reservations)
    assert all(reservation.handling_details != "Handling details" for reservation in past_reservations)
    assert all(reservation.handled_at is None for reservation in past_reservations)

    assert as_mock(EmailService.send_seasonal_booking_denied_series_email).called is False


@freeze_time(local_datetime(year=2024, month=1, day=1))
def test_reservation_series__deny_series__update_statistics(
    graphql: GraphQLClient,
    settings: Settings,
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
) -> None:
    settings.SAVE_RESERVATION_STATISTICS = True

    reason = ReservationDenyReasonFactory.create()

    reservation_series = create_reservation_series()
    reservation_series.reservations.upsert_statistics()

    data = {
        "pk": reservation_series.pk,
        "denyReason": reason.pk,
    }

    graphql.login_with_superuser()
    with django_capture_on_commit_callbacks(execute=True):
        response = graphql(DENY_SERIES_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    future_statistics = ReservationStatistic.objects.filter(begin__gt=local_datetime())
    past_statistics = ReservationStatistic.objects.filter(begin__lte=local_datetime())

    assert [statistic.state for statistic in future_statistics] == [ReservationStateChoice.DENIED] * 5
    assert [statistic.deny_reason for statistic in future_statistics] == [reason.pk] * 5

    assert [statistic.state for statistic in past_statistics] == [ReservationStateChoice.CONFIRMED] * 4


@pytest.mark.usefixtures("reservation_audit_logging")
@freeze_time(local_datetime(year=2024, month=1, day=1))
def test_reservation_series__deny_series__writes_audit_log(graphql: GraphQLClient) -> None:
    reason = ReservationDenyReasonFactory.create()
    reservation_series = create_reservation_series()
    denied_pks = reservation_series.reservations.filter(begins_at__gt=local_datetime()).values_list("pk", flat=True)

    graphql.login_with_superuser()
    data = {"pk": reservation_series.pk, "denyReason": reason.pk}
    response = graphql(DENY_SERIES_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    entries = LogEntry.objects.filter(action=LogEntry.Action.UPDATE)
    assert set(entries.values_list("object_id", flat=True)) == set(denied_pks)
    assert [entry.changes_dict for entry in entries] == [{"state": ["CONFIRMED", "DENIED"]}] * 5


@freeze_time(local_datetime(year=2024, month=1, day=1))
def test_reservation_series__deny_series__dont_need_handling_details(graphql: GraphQLClient) -> None:
    reason = ReservationDenyReasonFactory.create()

    reservation_series = create_reservation_series()

    data = {
        "pk": reservation_series.pk,
        "denyReason": reason.pk,
    }

    graphql.login_with_superuser()
    response = graphql(DENY_SERIES_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    assert response.first_query_object == {"denied": 5, "future": 5}


@freeze_time(local_datetime(year=2024, month=1, day=1))
def test_reservation_series__deny_series__reason_missing(graphql: GraphQLClient) -> None:
    reservation_series = create_reservation_series()

    data = {
        "pk": reservation_series.pk,
        "denyReason": 1,
        "handlingDetails": "Handling details",
    }

    graphql.login_with_superuser()
    response = graphql(DENY_SERIES_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages("denyReason") == ["Deny reason with pk 1 does not exist."]


@freeze_time(local_datetime(year=2024, month=1, day=1))
def test_reservation_series__deny_series__only_deny_certain_states(graphql: GraphQLClient) -> None:
    reason = ReservationDenyReasonFactory.create()

    reservation_series = create_reservation_series()

    last_reservation = reservation_series.reservations.order_by("begins_at").last()
    assert last_reservation is not None
    last_reservation.state = ReservationStateChoice.WAITING_FOR_PAYMENT
    last_reservation.save()

    data = {
        "pk": reservation_series.pk,
        "denyReason": reason.pk,
        "handlingDetails": "Handling details",
    }

    graphql.login_with_superuser()
    response = graphql(DENY_SERIES_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    # Last reservation is denied since it's waiting for payment
    assert response.first_query_object == {"denied": 4, "future": 5}


@patch_method(PindoraService.reschedule_access_code)
@freeze_time(local_datetime(year=2024, month=1, day=1))
def test_reservation_series__deny_series__has_access_codes(graphql: GraphQLClient) -> None:
    reason = ReservationDenyReasonFactory.create()

    reservation_series = create_reservation_series(
        reservations__access_type=AccessType.ACCESS_CODE,
    )

    data = {
        "pk": reservation_series.pk,
        "denyReason": reason.pk,
        "handlingDetails": "Handling details",
    }

    graphql.login_with_superuser()
    response = graphql(DENY_SERIES_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    assert as_mock(PindoraService.reschedule_access_code).called is True


@patch_method(PindoraService.reschedule_access_code, side_effect=PindoraNotFoundError("Not Found"))
@freeze_time(local_datetime(year=2024, month=1, day=1))
def test_reservation_series__deny_series__has_access_codes__pindora_not_found(graphql: GraphQLClient) -> None:
    reason = ReservationDenyReasonFactory.create()

    reservation_series = create_reservation_series(
        reservations__access_type=AccessType.ACCESS_CODE,
    )

    data = {
        "pk": reservation_series.pk,
        "denyReason": reason.pk,
        "handlingDetails": "Handling details",
    }

    graphql.login_with_superuser()
    response = graphql(DENY_SERIES_MUTATION, input_data=data)

    # Mutation didn't fail on missing access code.
    assert response.has_errors is False, response.errors

    assert as_mock(PindoraService.reschedule_access_code).called is True

    # Future reservations were still denied.
    future_reservations: Iterable[Reservation] = reservation_series.reservations.filter(begins_at__gt=local_datetime())
    assert all(reservation.state == ReservationStateChoice.DENIED for reservation in future_reservations)


@patch_method(PindoraService.reschedule_access_code, side_effect=PindoraAPIError("Failed"))
@freeze_time(local_datetime(year=2024, month=1, day=1))
def test_reservation_series__deny_series__has_access_codes__pindora_call_fails(graphql: GraphQLClient) -> None:
    reason = ReservationDenyReasonFactory.create()

    reservation_series = create_reservation_series(
        reservations__access_type=AccessType.ACCESS_CODE,
    )

    data = {
        "pk": reservation_series.pk,
        "denyReason": reason.pk,
        "handlingDetails": "Handling details",
    }

    graphql.login_with_superuser()
    response = graphql(DENY_SERIES_MUTATION, input_data=data)

    # Mutation failed due to unexpected Pindora error.
    # Don't allow denying to avoid accidentally leaving valid access codes
    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == ["Failed"]

    assert as_mock(PindoraService.reschedule_access_code).called is True

    # Future reservation were not denied.
    future_reservations: Iterable[Reservation] = reservation_series.reservations.filter(begins_at__gt=local_datetime())
    assert all(reservation.state != ReservationStateChoice.DENIED for reservation in future_reservations)


@patch_method(EmailService.send_seasonal_booking_denied_series_email)
@freeze_time(local_datetime(year=2024, month=1, day=1))
def test_reservation_series__deny_series__in_seasonal_booking(graphql: GraphQLClient) -> None:
    reason = ReservationDenyReasonFactory.create()

    allocation = AllocatedTimeSlotFactory.create()
    reservation_series = create_reservation_series(allocated_time_slot=allocation)

    data = {
        "pk": reservation_series.pk,
        "denyReason": reason.pk,
        "handlingDetails": "Handling details",
    }

    graphql.login_with_superuser()
    response = graphql(DENY_SERIES_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    assert as_mock(EmailService.send_seasonal_booking_denied_series_email).called is True


@freeze_time(local_datetime(year=2024, month=1, day=1))
def test_reservation_series__deny_series__in_seasonal_booking__no_reservations_to_deny(
    graphql: GraphQLClient, settings: Settings, outbox: list[EmailMultiAlternatives]
) -> None:
    settings.SEND_EMAILS = True

    reason = ReservationDenyReasonFactory.create()

    allocation = AllocatedTimeSlotFactory.create()
    reservation_series = create_reservation_series(
        allocated_time_slot=allocation,
        reservations__state=ReservationStateChoice.CANCELLED,
    )

    data = {
        "pk": reservation_series.pk,
        "denyReason": reason.pk,
        "handlingDetails": "Handling details",
    }

    graphql.login_with_superuser()
    response = graphql(DENY_SERIES_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors
    assert response.first_query_object == {"denied": 0, "future": 5}

    assert len(outbox) == 0


@freeze_time(local_datetime(year=2024, month=1, day=1))
def test_reservation_series__deny_series__in_seasonal_booking__already_denied(
    graphql: GraphQLClient, settings: Settings, outbox: list[EmailMultiAlternatives]
) -> None:
    settings.SEND_EMAILS = True

    reason = ReservationDenyReasonFactory.create()

    allocation = AllocatedTimeSlotFactory.create()
    reservation_series = create_reservation_series(
        allocated_time_slot=allocation,
        user__email="user@email.com",
        reservations__state=ReservationStateChoice.DENIED,
        reservations__deny_reason=reason,
    )

    data = {
        "pk": reservation_series.pk,
        "denyReason": reason.pk,
        "handlingDetails": "Handling details",
    }

    graphql.login_with_superuser()
    response = graphql(DENY_SERIES_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors
    assert response.first_query_object == {"denied": 5, "future": 5}

    assert len(outbox) == 0
