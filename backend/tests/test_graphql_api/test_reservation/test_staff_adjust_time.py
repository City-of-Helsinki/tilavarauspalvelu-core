import datetime
from typing import TYPE_CHECKING, Any

import freezegun
import pytest

from tilavarauspalvelu.enums import AccessType, ReservationStartInterval, ReservationStateChoice, ReservationTypeChoice
from tilavarauspalvelu.integrations.keyless_entry import PindoraService
from tilavarauspalvelu.integrations.keyless_entry.exceptions import PindoraAPIError
from tilavarauspalvelu.models import Reservation, ReservationUnitHierarchy
from tilavarauspalvelu.models.reservation.actions import ReservationActions
from utils.date_utils import DEFAULT_TIMEZONE, local_datetime, next_hour

from tests.factories import (
    OriginHaukiResourceFactory,
    ReservableTimeSpanFactory,
    ReservationFactory,
    ReservationUnitFactory,
    SpaceFactory,
    UserFactory,
)
from tests.helpers import as_mock, patch_method

from .helpers import ADJUST_STAFF_MUTATION, get_staff_adjust_data

if TYPE_CHECKING:
    from django.core.mail import EmailMultiAlternatives
    from django.db.models import QuerySet
    from pytest_django import Settings

    from tests.helpers import GraphQLClient

pytestmark = [
    pytest.mark.django_db,
]


@pytest.mark.parametrize("reservation_type", [ReservationTypeChoice.NORMAL, ReservationTypeChoice.SEASONAL])
def test_reservation__staff_adjust_time__send_email_if_type_normal_or_seasonal(
    settings: Settings,
    graphql: GraphQLClient,
    reservation_type: ReservationTypeChoice,
    outbox: list[EmailMultiAlternatives],
) -> None:
    settings.SEND_EMAILS = True
    reservation = ReservationFactory.create_for_time_adjustment(type=reservation_type)

    graphql.login_with_superuser()
    data = get_staff_adjust_data(reservation)
    response = graphql(ADJUST_STAFF_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    assert len(outbox) == 1
    if reservation_type == ReservationTypeChoice.NORMAL:
        assert outbox[0].subject == "Your booking has been updated"
    else:
        assert outbox[0].subject == "The time of the space reservation included in your seasonal booking has changed"


def test_reservation__staff_adjust_time__dont_send_email_to_staff_type_reservations(
    settings: Settings, graphql: GraphQLClient, outbox: list[EmailMultiAlternatives]
) -> None:
    settings.SEND_EMAILS = True
    reservation = ReservationFactory.create_for_time_adjustment(type=ReservationTypeChoice.STAFF)

    graphql.login_with_superuser()
    data = get_staff_adjust_data(reservation)
    response = graphql(ADJUST_STAFF_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    assert len(outbox) == 0


def test_reservation__staff_adjust_time__buffer_change_success(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_time_adjustment()

    buffer_time_before = datetime.timedelta(minutes=15)
    buffer_time_after = datetime.timedelta(minutes=30)

    data = get_staff_adjust_data(
        reservation,
        bufferTimeBefore=int(buffer_time_before.total_seconds()),
        bufferTimeAfter=int(buffer_time_after.total_seconds()),
    )

    graphql.login_with_superuser()
    response = graphql(ADJUST_STAFF_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation.refresh_from_db()
    assert reservation.buffer_time_before == datetime.timedelta(minutes=15)
    assert reservation.buffer_time_after == datetime.timedelta(minutes=30)


def test_reservation__staff_adjust_time__wrong_state(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_time_adjustment(state=ReservationStateChoice.CANCELLED)

    graphql.login_with_superuser()
    data = get_staff_adjust_data(reservation)
    response = graphql(ADJUST_STAFF_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == ["Reservation cannot be rescheduled based on its state"]


def test_reservation__staff_adjust_time__end_before_begin(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_time_adjustment()

    end = next_hour(plus_hours=1)
    begin = end + datetime.timedelta(hours=1)

    graphql.login_with_superuser()
    data = get_staff_adjust_data(reservation, begins_at=begin, ends_at=end)
    response = graphql(ADJUST_STAFF_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == ["Reservation must end after it begins"]


def test_reservation__staff_adjust_time__end_same_as_begin(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_time_adjustment()
    original_ends_at = reservation.ends_at

    begin = next_hour(plus_hours=1)

    graphql.login_with_superuser()
    data = get_staff_adjust_data(reservation, begins_at=begin, ends_at=begin)
    response = graphql(ADJUST_STAFF_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == ["Reservation must end after it begins"]

    reservation.refresh_from_db()
    assert reservation.ends_at == original_ends_at.astimezone(datetime.UTC)


def test_reservation__staff_adjust_time__begin_date_in_the_past(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_time_adjustment()

    now = local_datetime()
    last_hour = now.replace(minute=0, second=0, microsecond=0)

    begin = last_hour - datetime.timedelta(days=2)
    end = last_hour + datetime.timedelta(hours=2)

    graphql.login_with_superuser()
    data = get_staff_adjust_data(reservation, begins_at=begin, ends_at=end)
    response = graphql(ADJUST_STAFF_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == ["Reservation cannot begin this much in the past."]


@freezegun.freeze_time(datetime.datetime(2021, 1, 5, hour=12, minute=15, tzinfo=DEFAULT_TIMEZONE))
def test_reservation__staff_adjust_time__begin_date_in_the_past__today(graphql: GraphQLClient) -> None:
    #
    # Allow staff members to move the reservation to earlier time today.
    #
    reservation = ReservationFactory.create_for_time_adjustment()

    now = local_datetime()
    last_hour = now.replace(minute=0, second=0, microsecond=0)

    begin = last_hour - datetime.timedelta(hours=1)
    end = begin + datetime.timedelta(hours=1)

    graphql.login_with_superuser()
    data = get_staff_adjust_data(reservation, begins_at=begin, ends_at=end)
    response = graphql(ADJUST_STAFF_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation.refresh_from_db()
    assert reservation.begins_at == begin.astimezone(datetime.UTC)
    assert reservation.ends_at == end.astimezone(datetime.UTC)


def test_reservation__staff_adjust_time__reservation_in_the_past(graphql: GraphQLClient) -> None:
    with freezegun.freeze_time(datetime.datetime(2021, 1, 5, hour=12, minute=15, tzinfo=DEFAULT_TIMEZONE)):
        reservation = ReservationFactory.create_for_time_adjustment()

    begin = next_hour(plus_hours=1)
    end = begin + datetime.timedelta(hours=1)

    graphql.login_with_superuser()
    data = get_staff_adjust_data(reservation, begins_at=begin, ends_at=end)
    response = graphql(ADJUST_STAFF_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == ["Reservation cannot be changed anymore."]


def test_reservation__staff_adjust_time__reservation_in_the_past__timezone_check(graphql: GraphQLClient) -> None:
    #
    # Regression test to check that the timezone is taken into account when checking reservation's date.
    # against the minimum allowed date.
    #
    # If the reservation begins at the beginning of the day, and it's saved in Helsinki timezone, but is
    # looked up in UTC during the check, then `.date()` would give you the wrong date (the day before).
    # This causes a false negative if the reservation is for the beginning of the current day.
    #
    creation_time = datetime.datetime(2021, 1, 5, hour=0, minute=15, tzinfo=DEFAULT_TIMEZONE)
    with freezegun.freeze_time(creation_time):
        begin = local_datetime()
        end = begin + datetime.timedelta(hours=1)
        reservation = ReservationFactory.create_for_time_adjustment(begins_at=begin, ends_at=end)

    modify_time = datetime.datetime(2021, 1, 5, hour=10, minute=15, tzinfo=DEFAULT_TIMEZONE)
    with freezegun.freeze_time(modify_time):
        new_begin = next_hour(plus_hours=10)
        new_end = new_begin + datetime.timedelta(hours=1)

        graphql.login_with_superuser()
        data = get_staff_adjust_data(reservation, begins_at=new_begin, ends_at=new_end)
        response = graphql(ADJUST_STAFF_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation.refresh_from_db()
    assert reservation.begins_at == new_begin.astimezone(datetime.UTC)
    assert reservation.ends_at == new_end.astimezone(datetime.UTC)


@freezegun.freeze_time(datetime.datetime(2021, 1, 5, hour=0, minute=15, tzinfo=DEFAULT_TIMEZONE))
def test_reservation__staff_adjust_time__begin_date_in_the_past__move_to_yesterday_on_first_hour_of_day(
    graphql: GraphQLClient,
) -> None:
    #
    # We allow changing the reservation time to the previous day if it's the first hour of the day.
    #
    reservation = ReservationFactory.create_for_time_adjustment()

    now = local_datetime()
    last_hour = now.replace(minute=0, second=0, microsecond=0)

    begin = last_hour - datetime.timedelta(days=1)
    end = last_hour + datetime.timedelta(hours=2)

    graphql.login_with_superuser()
    data = get_staff_adjust_data(reservation, begins_at=begin, ends_at=end)
    response = graphql(ADJUST_STAFF_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation.refresh_from_db()
    assert reservation.begins_at == begin.astimezone(datetime.UTC)
    assert reservation.ends_at == end.astimezone(datetime.UTC)


def test_reservation__staff_adjust_time__overlaps_with_another_reservation(graphql: GraphQLClient) -> None:
    begin = next_hour(plus_hours=1)
    end = begin + datetime.timedelta(hours=1)

    new_begin = end
    new_end = new_begin + datetime.timedelta(hours=1)

    blocking_begin = new_begin - datetime.timedelta(minutes=30)
    blocking_end = new_end - datetime.timedelta(minutes=30)

    reservation = ReservationFactory.create_for_time_adjustment(begins_at=begin, ends_at=end)
    ReservationFactory.create(
        begins_at=blocking_begin,
        ends_at=blocking_end,
        reservation_unit=reservation.reservation_unit,
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.NORMAL,
    )

    graphql.login_with_superuser()
    data = get_staff_adjust_data(reservation, begins_at=new_begin, ends_at=new_end)

    ReservationUnitHierarchy.refresh()

    response = graphql(ADJUST_STAFF_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == ["Reservation overlaps with existing reservations."]

    reservation.refresh_from_db()
    assert reservation.begins_at == begin.astimezone(datetime.UTC)
    assert reservation.ends_at == end.astimezone(datetime.UTC)


def test_reservation__staff_adjust_time__overlaps_with_reservation_before_due_to_its_buffer(
    graphql: GraphQLClient,
) -> None:
    now = local_datetime()
    last_hour = now.replace(minute=0, second=0, microsecond=0)

    blocking_begin = last_hour + datetime.timedelta(hours=1)
    blocking_end = blocking_begin + datetime.timedelta(hours=1)

    new_begin = blocking_end
    new_end = new_begin + datetime.timedelta(hours=1)

    begin = new_end
    end = begin + datetime.timedelta(hours=1)

    reservation = ReservationFactory.create_for_time_adjustment(begins_at=begin, ends_at=end)
    ReservationFactory.create(
        begins_at=blocking_begin,
        ends_at=blocking_end,
        reservation_unit=reservation.reservation_unit,
        buffer_time_after=datetime.timedelta(minutes=1),
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.NORMAL,
    )

    graphql.login_with_superuser()
    data = get_staff_adjust_data(reservation, begins_at=new_begin, ends_at=new_end)

    ReservationUnitHierarchy.refresh()

    response = graphql(ADJUST_STAFF_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == ["Reservation overlaps with existing reservations."]

    reservation.refresh_from_db()
    assert reservation.begins_at == begin.astimezone(datetime.UTC)
    assert reservation.ends_at == end.astimezone(datetime.UTC)


def test_reservation__staff_adjust_time__overlaps_with_reservation_after_due_to_its_buffer(
    graphql: GraphQLClient,
) -> None:
    now = local_datetime()
    last_hour = now.replace(minute=0, second=0, microsecond=0)

    begin = last_hour
    end = begin + datetime.timedelta(hours=1)

    new_begin = end
    new_end = new_begin + datetime.timedelta(hours=1)

    blocking_begin = new_end
    blocking_end = blocking_begin + datetime.timedelta(hours=1)

    reservation = ReservationFactory.create_for_time_adjustment(begins_at=begin, ends_at=end)
    ReservationFactory.create(
        begins_at=blocking_begin,
        ends_at=blocking_end,
        reservation_unit=reservation.reservation_unit,
        buffer_time_before=datetime.timedelta(minutes=1),
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.NORMAL,
    )

    graphql.login_with_superuser()
    data = get_staff_adjust_data(reservation, begins_at=new_begin, ends_at=new_end)

    ReservationUnitHierarchy.refresh()

    response = graphql(ADJUST_STAFF_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == ["Reservation overlaps with existing reservations."]

    reservation.refresh_from_db()
    assert reservation.begins_at == begin.astimezone(datetime.UTC)
    assert reservation.ends_at == end.astimezone(datetime.UTC)


def test_reservation__staff_adjust_time__overlaps_with_reservation_before_due_to_own_buffer(
    graphql: GraphQLClient,
) -> None:
    now = local_datetime()
    last_hour = now.replace(minute=0, second=0, microsecond=0)

    begin = last_hour + datetime.timedelta(hours=1)
    end = begin + datetime.timedelta(hours=1)

    blocking_begin = end
    blocking_end = blocking_begin + datetime.timedelta(hours=1)

    new_begin = blocking_end
    new_end = new_begin + datetime.timedelta(hours=1)

    reservation = ReservationFactory.create_for_time_adjustment(begins_at=begin, ends_at=end)
    ReservationFactory.create(
        begins_at=blocking_begin,
        ends_at=blocking_end,
        reservation_unit=reservation.reservation_unit,
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.NORMAL,
    )

    new_buffer_before = datetime.timedelta(minutes=1)

    graphql.login_with_superuser()
    data = get_staff_adjust_data(
        reservation,
        begins_at=new_begin,
        ends_at=new_end,
        bufferTimeBefore=int(new_buffer_before.total_seconds()),
    )

    ReservationUnitHierarchy.refresh()

    response = graphql(ADJUST_STAFF_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == ["Reservation overlaps with existing reservations."]

    reservation.refresh_from_db()
    assert reservation.begins_at == begin.astimezone(datetime.UTC)
    assert reservation.ends_at == end.astimezone(datetime.UTC)


def test_reservation__staff_adjust_time__overlaps_with_reservation_after_due_to_own_buffer(
    graphql: GraphQLClient,
) -> None:
    now = local_datetime()
    last_hour = now.replace(minute=0, second=0, microsecond=0)

    begin = last_hour + datetime.timedelta(hours=1)
    end = begin + datetime.timedelta(hours=1)

    new_begin = end
    new_end = new_begin + datetime.timedelta(hours=1)

    blocking_begin = new_end
    blocking_end = blocking_begin + datetime.timedelta(hours=1)

    reservation = ReservationFactory.create_for_time_adjustment(begins_at=begin, ends_at=end)
    ReservationFactory.create(
        begins_at=blocking_begin,
        ends_at=blocking_end,
        reservation_unit=reservation.reservation_unit,
        state=ReservationStateChoice.CONFIRMED,
        type=ReservationTypeChoice.NORMAL,
    )

    new_buffer_after = datetime.timedelta(minutes=1)

    graphql.login_with_superuser()
    data = get_staff_adjust_data(
        reservation,
        begins_at=new_begin,
        ends_at=new_end,
        bufferTimeAfter=int(new_buffer_after.total_seconds()),
    )

    ReservationUnitHierarchy.refresh()

    response = graphql(ADJUST_STAFF_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == ["Reservation overlaps with existing reservations."]

    reservation.refresh_from_db()
    assert reservation.begins_at == begin.astimezone(datetime.UTC)
    assert reservation.ends_at == end.astimezone(datetime.UTC)


def test_reservation__staff_adjust_time__reservation_start_time_not_in_interval(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_time_adjustment()

    now = local_datetime()
    last_hour = now.replace(minute=0, second=0, microsecond=0)
    begin = last_hour + datetime.timedelta(hours=1, minutes=1)
    end = begin + datetime.timedelta(hours=1)

    graphql.login_with_superuser()
    data = get_staff_adjust_data(reservation, begins_at=begin, ends_at=end)
    response = graphql(ADJUST_STAFF_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == [
        "Reservation start time does not match the reservation unit's allowed start interval.",
    ]


@pytest.mark.parametrize("interval", ReservationStartInterval.values)
def test_reservation__staff_adjust_time__reservation_start_interval_over_30_treated_as_30(
    graphql: GraphQLClient, interval: str
) -> None:
    reservation = ReservationFactory.create_for_time_adjustment(reservation_unit__reservation_start_interval=interval)

    now = local_datetime()
    last_hour = now.replace(minute=0, second=0, microsecond=0)
    begin = last_hour + datetime.timedelta(hours=1, minutes=30)
    end = begin + datetime.timedelta(hours=1)

    graphql.login_with_superuser()
    data = get_staff_adjust_data(reservation, begins_at=begin, ends_at=end)
    response = graphql(ADJUST_STAFF_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation.refresh_from_db()
    assert reservation.begins_at == begin.astimezone(datetime.UTC)
    assert reservation.ends_at == end.astimezone(datetime.UTC)


@freezegun.freeze_time("2021-01-01")
def test_reservation__staff_adjust_time__reservation_block_whole_day(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create(
        origin_hauki_resource=OriginHaukiResourceFactory.create(id=999),
        reservation_block_whole_day=True,
        spaces=[SpaceFactory.create()],
    )
    ReservableTimeSpanFactory.create(
        resource=reservation_unit.origin_hauki_resource,
        start_datetime=datetime.datetime(2023, 1, 1, 6, tzinfo=DEFAULT_TIMEZONE),
        end_datetime=datetime.datetime(2023, 1, 1, 22, tzinfo=DEFAULT_TIMEZONE),
    )
    reservation = ReservationFactory.create_for_reservation_unit(
        name="foo",
        reservation_unit=reservation_unit,
        begins_at=datetime.datetime(2023, 1, 1, 8, tzinfo=DEFAULT_TIMEZONE),
        ends_at=datetime.datetime(2023, 1, 1, 9, tzinfo=DEFAULT_TIMEZONE),
        state=ReservationStateChoice.CONFIRMED.value,
    )

    user = UserFactory.create_with_unit_role(units=[reservation_unit.unit])
    graphql.force_login(user)

    input_data = {
        "pk": reservation.pk,
        "beginsAt": datetime.datetime(2023, 1, 1, 12, tzinfo=DEFAULT_TIMEZONE).isoformat(),
        "endsAt": datetime.datetime(2023, 1, 1, 13, tzinfo=DEFAULT_TIMEZONE).isoformat(),
    }

    response = graphql(ADJUST_STAFF_MUTATION, input_data=input_data)
    assert response.has_errors is False, response.errors

    reservation = Reservation.objects.get(name="foo")
    assert reservation.begins_at == datetime.datetime(2023, 1, 1, 12, tzinfo=DEFAULT_TIMEZONE)
    assert reservation.ends_at == datetime.datetime(2023, 1, 1, 13, tzinfo=DEFAULT_TIMEZONE)
    assert reservation.buffer_time_before == datetime.timedelta(hours=12)
    assert reservation.buffer_time_after == datetime.timedelta(hours=11)


@freezegun.freeze_time("2021-01-01")
def test_reservation__staff_adjust_time__reservation_block_whole_day__ignore_given_buffers(
    graphql: GraphQLClient,
) -> None:
    reservation_unit = ReservationUnitFactory.create(
        origin_hauki_resource=OriginHaukiResourceFactory.create(id=999),
        reservation_block_whole_day=True,
        spaces=[SpaceFactory.create()],
    )
    ReservableTimeSpanFactory.create(
        resource=reservation_unit.origin_hauki_resource,
        start_datetime=datetime.datetime(2023, 1, 1, 6, tzinfo=DEFAULT_TIMEZONE),
        end_datetime=datetime.datetime(2023, 1, 1, 22, tzinfo=DEFAULT_TIMEZONE),
    )
    reservation = ReservationFactory.create_for_reservation_unit(
        name="foo",
        reservation_unit=reservation_unit,
        begins_at=datetime.datetime(2023, 1, 1, 8, tzinfo=DEFAULT_TIMEZONE),
        ends_at=datetime.datetime(2023, 1, 1, 9, tzinfo=DEFAULT_TIMEZONE),
        state=ReservationStateChoice.CONFIRMED.value,
    )

    user = UserFactory.create_with_unit_role(units=[reservation_unit.unit])
    graphql.force_login(user)

    input_data = {
        "pk": reservation.pk,
        "beginsAt": datetime.datetime(2023, 1, 1, 12, tzinfo=DEFAULT_TIMEZONE).isoformat(),
        "endsAt": datetime.datetime(2023, 1, 1, 13, tzinfo=DEFAULT_TIMEZONE).isoformat(),
        "bufferTimeBefore": int(datetime.timedelta(hours=1).total_seconds()),
        "bufferTimeAfter": int(datetime.timedelta(hours=1).total_seconds()),
    }

    response = graphql(ADJUST_STAFF_MUTATION, input_data=input_data)
    assert response.has_errors is False, response.errors

    reservation = Reservation.objects.get(name="foo")
    assert reservation.begins_at == datetime.datetime(2023, 1, 1, 12, tzinfo=DEFAULT_TIMEZONE)
    assert reservation.ends_at == datetime.datetime(2023, 1, 1, 13, tzinfo=DEFAULT_TIMEZONE)
    assert reservation.buffer_time_before == datetime.timedelta(hours=12)
    assert reservation.buffer_time_after == datetime.timedelta(hours=11)


@patch_method(PindoraService.sync_access_code)
def test_reservation__staff_adjust_time__same_access_type(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_time_adjustment(
        type=ReservationTypeChoice.STAFF,
        access_type=AccessType.ACCESS_CODE,
        reservation_unit__access_types__access_type=AccessType.ACCESS_CODE,
        access_code_is_active=True,
        access_code_generated_at=local_datetime(),
    )

    graphql.login_with_superuser()
    data = get_staff_adjust_data(reservation)
    response = graphql(ADJUST_STAFF_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    assert as_mock(PindoraService.sync_access_code).called is True


@patch_method(PindoraService.sync_access_code)
def test_reservation__staff_adjust_time__same_access_type__requires_handling(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_time_adjustment(
        type=ReservationTypeChoice.STAFF,
        access_type=AccessType.ACCESS_CODE,
        reservation_unit__access_types__access_type=AccessType.ACCESS_CODE,
        reservation_unit__require_reservation_handling=True,
        access_code_is_active=True,
        access_code_generated_at=local_datetime(),
    )

    graphql.login_with_superuser()
    data = get_staff_adjust_data(reservation)
    response = graphql(ADJUST_STAFF_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    assert as_mock(PindoraService.sync_access_code).called is True

    reservation.refresh_from_db()
    assert reservation.access_code_is_active is True


@patch_method(PindoraService.sync_access_code)
def test_reservation__staff_adjust_time__change_to_access_code(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_time_adjustment(
        type=ReservationTypeChoice.STAFF,
        access_type=AccessType.UNRESTRICTED,
        reservation_unit__access_types__access_type=AccessType.ACCESS_CODE,
        access_code_is_active=False,
    )

    graphql.login_with_superuser()
    data = get_staff_adjust_data(reservation)
    response = graphql(ADJUST_STAFF_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    assert as_mock(PindoraService.sync_access_code).called is True


@patch_method(PindoraService.sync_access_code)
def test_reservation__staff_adjust_time__change_to_access_code__requires_handling(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_time_adjustment(
        type=ReservationTypeChoice.STAFF,
        access_type=AccessType.UNRESTRICTED,
        reservation_unit__access_types__access_type=AccessType.ACCESS_CODE,
        reservation_unit__require_reservation_handling=True,
        access_code_is_active=False,
    )

    graphql.login_with_superuser()
    data = get_staff_adjust_data(reservation)
    response = graphql(ADJUST_STAFF_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    assert as_mock(PindoraService.sync_access_code).called is True


@patch_method(PindoraService.sync_access_code)
def test_reservation__staff_adjust_time__change_from_access_code(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_time_adjustment(
        type=ReservationTypeChoice.STAFF,
        access_type=AccessType.ACCESS_CODE,
        reservation_unit__access_types__access_type=AccessType.UNRESTRICTED,
        access_code_generated_at=datetime.datetime(2025, 1, 1, tzinfo=DEFAULT_TIMEZONE),
        access_code_is_active=True,
    )

    graphql.login_with_superuser()
    data = get_staff_adjust_data(reservation)
    response = graphql(ADJUST_STAFF_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    assert as_mock(PindoraService.sync_access_code).called is True


@patch_method(PindoraService.sync_access_code, side_effect=PindoraAPIError("Pindora Error"))
def test_reservation__staff_adjust_time__pindora_call_failed(graphql: GraphQLClient) -> None:
    reservation = ReservationFactory.create_for_time_adjustment(
        type=ReservationTypeChoice.STAFF,
        access_type=AccessType.ACCESS_CODE,
        reservation_unit__access_types__access_type=AccessType.ACCESS_CODE,
        access_code_generated_at=datetime.datetime(2025, 1, 1, tzinfo=DEFAULT_TIMEZONE),
        access_code_is_active=True,
    )

    graphql.login_with_superuser()
    data = get_staff_adjust_data(reservation)
    response = graphql(ADJUST_STAFF_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == ["Pindora Error"]

    assert as_mock(PindoraService.sync_access_code).called is True


def test_reservation__staff_adjust_time__overlapping_reservation_created_at_the_same_time(
    graphql: GraphQLClient,
) -> None:
    reservation = ReservationFactory.create_for_time_adjustment()
    reservation_begin = reservation.begins_at
    reservation_end = reservation.ends_at
    reservation_unit = reservation.reservation_unit

    graphql.login_with_superuser()
    data = get_staff_adjust_data(reservation)

    def callback(*args: Any, **kwargs: Any) -> QuerySet[Reservation]:
        res = ReservationFactory.create_for_reservation_unit(
            reservation_unit=reservation_unit,
            begins_at=reservation_begin,
            ends_at=reservation_end,
        )
        return Reservation.objects.filter(pk=res.pk)

    with patch_method(ReservationActions.overlapping_reservations, side_effect=callback):
        response = graphql(ADJUST_STAFF_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == ["Overlapping reservations were created at the same time."]

    # Reservation is not changed
    reservation.refresh_from_db()
    assert reservation.begins_at == reservation_begin.astimezone(datetime.UTC)
    assert reservation.ends_at == reservation_end.astimezone(datetime.UTC)
