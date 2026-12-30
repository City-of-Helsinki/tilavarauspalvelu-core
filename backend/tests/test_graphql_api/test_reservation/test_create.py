import datetime
import uuid
from decimal import Decimal
from typing import TYPE_CHECKING, Any, NamedTuple

import pytest
from django.db.models.signals import post_save
from graphene_django_extensions.testing import parametrize_helper

from tilavarauspalvelu.enums import (
    AccessType,
    ADLoginAMR,
    MunicipalityChoice,
    PaymentType,
    PriceUnit,
    ProfileLoginAMR,
    ReservationKind,
    ReservationStateChoice,
    ReservationTypeChoice,
)
from tilavarauspalvelu.exceptions import MissingValueError
from tilavarauspalvelu.integrations.helsinki_profile.clients import HelsinkiProfileClient
from tilavarauspalvelu.integrations.helsinki_profile.typing import ReservationPrefillInfo
from tilavarauspalvelu.integrations.keyless_entry import PindoraService
from tilavarauspalvelu.integrations.keyless_entry.exceptions import PindoraAPIError
from tilavarauspalvelu.integrations.sentry import SentryLogger
from tilavarauspalvelu.models import PriceComponent, Reservation, ReservationPriceLine, ReservationUnitHierarchy
from tilavarauspalvelu.models.reservation.actions import ReservationActions
from tilavarauspalvelu.typing import error_codes
from utils.date_utils import local_combine, local_date, local_datetime, local_start_of_day, next_hour

from tests.factories import (
    ApplicationRoundFactory,
    PriceComponentFactory,
    ReservationFactory,
    ReservationUnitFactory,
    SpaceFactory,
    TaxLevelFactory,
    TaxLevelRateFactory,
    UserFactory,
)
from tests.helpers import ResponseMock, as_mock, freeze_time, patch_method

from .helpers import CREATE_MUTATION, get_create_data, mock_profile_reader

if TYPE_CHECKING:
    from django.db.models import QuerySet
    from pytest_django import Settings

    from tilavarauspalvelu.models import ReservationUnit
    from tilavarauspalvelu.typing import SessionMapping

    from tests.helpers import GraphQLClient

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


def test_reservation__create__success(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now()

    graphql.login_with_superuser()
    data = get_create_data(reservation_unit)
    response = graphql(CREATE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    assert Reservation.objects.count() == 1


def test_reservation__create__cannot_set_reservation_price(graphql: GraphQLClient) -> None:
    #
    # Reservation price is always calculated, so check that it cannot be set in the request.
    #
    reservation_unit = ReservationUnitFactory.create_reservable_now()

    graphql.login_with_superuser()
    data = get_create_data(reservation_unit, total_price=10)
    response = graphql(CREATE_MUTATION, input_data=data)

    # This is just a GraphQL schema error, it doesn't really matter what the error is
    # so long as we cannot set prices for reservations.
    assert response.error_message().startswith("Variable '$input'")

    assert Reservation.objects.exists() is False


def test_reservation__create__overlapping_reservation(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now()

    begin = next_hour(plus_hours=1)
    end = begin + datetime.timedelta(hours=1)

    # An overlapping reservation
    ReservationFactory.create(
        begins_at=begin,
        ends_at=end,
        state=ReservationStateChoice.CONFIRMED,
        reservation_unit=reservation_unit,
    )

    graphql.login_with_superuser()
    data = get_create_data(reservation_unit, begins_at=begin, ends_at=end)

    ReservationUnitHierarchy.refresh()

    response = graphql(CREATE_MUTATION, input_data=data)

    assert response.field_error_messages() == ["Reservation overlaps with existing reservations."]


class BufferParams(NamedTuple):
    reservation_delta_time: datetime.timedelta
    buffer_before: datetime.timedelta = datetime.timedelta()
    buffer_after: datetime.timedelta = datetime.timedelta()


@pytest.mark.parametrize("reservation_type", [ReservationTypeChoice.BLOCKED, ReservationTypeChoice.NORMAL])
@pytest.mark.parametrize(
    **parametrize_helper({
        "Reservation Buffer Before": BufferParams(
            reservation_delta_time=-datetime.timedelta(hours=1),
            buffer_before=datetime.timedelta(minutes=1),
        ),
        "Reservation Buffer After": BufferParams(
            reservation_delta_time=datetime.timedelta(hours=1),
            buffer_after=datetime.timedelta(minutes=1),
        ),
        "Reservation Unit Buffer Before": BufferParams(
            reservation_delta_time=-datetime.timedelta(hours=1),
            buffer_before=datetime.timedelta(minutes=1),
        ),
        "Reservation Unit Buffer After": BufferParams(
            reservation_delta_time=datetime.timedelta(hours=1),
            buffer_after=datetime.timedelta(minutes=1),
        ),
    })
)
def test_reservation__create__overlaps_with_reservation_buffer_before_or_after(
    graphql: GraphQLClient,
    reservation_type: ReservationTypeChoice,
    reservation_delta_time: datetime.timedelta,
    buffer_before: datetime.timedelta,
    buffer_after: datetime.timedelta,
) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now(
        buffer_time_before=buffer_before,
        buffer_time_after=buffer_after,
    )

    begin = next_hour(plus_hours=1)
    end = begin + datetime.timedelta(hours=1)

    ReservationFactory.create(
        begins_at=begin + reservation_delta_time,
        ends_at=end + reservation_delta_time,
        state=ReservationStateChoice.CONFIRMED,
        reservation_unit=reservation_unit,
        buffer_time_before=datetime.timedelta(),
        buffer_time_after=datetime.timedelta(),
        type=reservation_type,
    )

    graphql.login_with_superuser()
    data = get_create_data(reservation_unit, begins_at=begin, ends_at=end)

    ReservationUnitHierarchy.refresh()

    response = graphql(CREATE_MUTATION, input_data=data)

    if reservation_type == ReservationTypeChoice.BLOCKED:
        assert response.has_errors is False, response.errors
    else:
        assert response.field_error_messages() == ["Reservation overlaps with existing reservations."]


def test_reservation__create__reservation_unit_closed(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create()

    graphql.login_with_superuser()
    data = get_create_data(reservation_unit)
    response = graphql(CREATE_MUTATION, input_data=data)

    assert response.field_error_messages() == ["Reservation unit is not open within desired reservation time."]


def test_reservation__create__reservation_unit_in_open_application_round(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now()

    start_of_today = local_start_of_day()

    application_round = ApplicationRoundFactory.create_in_status_open(
        reservation_units=[reservation_unit],
        application_period_begins_at=start_of_today - datetime.timedelta(days=1),
        application_period_ends_at=start_of_today + datetime.timedelta(days=1),
    )

    begin = local_combine(application_round.reservation_period_begin_date, datetime.time(hour=12))
    end = begin + datetime.timedelta(days=1)

    graphql.login_with_superuser()
    data = get_create_data(reservation_unit, begins_at=begin, ends_at=end)
    response = graphql(CREATE_MUTATION, input_data=data)

    assert response.field_error_messages() == ["Reservation unit is in an open application round."]


def test_reservation__create__reservation_unit_max_reservation_duration_exceeded(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now(
        max_reservation_duration=datetime.timedelta(minutes=30),
    )

    graphql.login_with_superuser()
    data = get_create_data(reservation_unit)
    response = graphql(CREATE_MUTATION, input_data=data)

    assert response.field_error_messages() == [
        "Reservation duration exceeds reservation unit's maximum allowed duration."
    ]


def test_reservation__create__reservation_unit_min_reservation_duration_subceeded(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now(
        min_reservation_duration=datetime.timedelta(hours=3),
    )

    graphql.login_with_superuser()
    data = get_create_data(reservation_unit)
    response = graphql(CREATE_MUTATION, input_data=data)

    assert response.field_error_messages() == [
        "Reservation duration is less than the reservation unit's minimum allowed duration."
    ]


def test_reservation__create__reservation_unit_is_archived(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now(is_archived=True)

    graphql.login_with_superuser()
    data = get_create_data(reservation_unit)
    response = graphql(CREATE_MUTATION, input_data=data)

    assert response.field_error_messages() == ["Reservation unit is not currently published."]


def test_reservation__create__reservation_unit_is_draft(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now(is_draft=True)

    graphql.login_with_superuser()
    data = get_create_data(reservation_unit)
    response = graphql(CREATE_MUTATION, input_data=data)

    assert response.field_error_messages() == ["Reservation unit is not currently published."]


class ReservationTimeParams(NamedTuple):
    reservation_begins_delta: int = 0
    reservation_ends_delta: int = 0
    is_error: bool = False


@pytest.mark.parametrize(
    **parametrize_helper({
        "Reservation began in the past": ReservationTimeParams(reservation_begins_delta=-10),
        "Reservation begins in the future": ReservationTimeParams(reservation_begins_delta=10, is_error=True),
        "Reservation ended in the past": ReservationTimeParams(reservation_ends_delta=-10, is_error=True),
        "Reservation ends in the future": ReservationTimeParams(reservation_ends_delta=10),
        "Reservation begins and ends at the same time": ReservationTimeParams(
            reservation_begins_delta=-10,
            reservation_ends_delta=-10,
            is_error=True,
        ),
        "Reservation paused in the past, resumed in the past": ReservationTimeParams(
            reservation_begins_delta=-5,
            reservation_ends_delta=-10,
        ),
        "Reservation paused in the past, resumes in the future": ReservationTimeParams(
            reservation_begins_delta=10,
            reservation_ends_delta=-10,
            is_error=True,
        ),
        "Reservation pauses in the future": ReservationTimeParams(
            reservation_begins_delta=20,
            reservation_ends_delta=10,
        ),
    })
)
def test_reservation__create__reservation_unit_reservation_in_the_past_or_future(
    graphql: GraphQLClient,
    reservation_begins_delta: int,
    reservation_ends_delta: int,
    is_error: bool,
) -> None:
    begin = next_hour(plus_hours=1)
    end = begin + datetime.timedelta(hours=1)

    reservation_unit = ReservationUnitFactory.create_reservable_now(
        reservation_begins_at=next_hour(plus_days=reservation_begins_delta) if reservation_begins_delta else None,
        reservation_ends_at=next_hour(plus_days=reservation_ends_delta) if reservation_ends_delta else None,
    )

    graphql.login_with_superuser()
    data = get_create_data(reservation_unit, begins_at=begin, ends_at=end)
    response = graphql(CREATE_MUTATION, input_data=data)

    if is_error:
        assert response.field_error_messages() == [
            "Reservation unit is not reservable at the time of the reservation.",
        ]
    else:
        assert response.has_errors is False, response.errors
        reservation: Reservation = Reservation.objects.get(pk=response.first_query_object["pk"])
        assert reservation.state == ReservationStateChoice.CREATED


# The clocks move from 04:00 back to 03:00 at 01:00 UTC on 2026-10-25, so the hour from 03:00 to 04:00 occurs twice.
@freeze_time("2026-10-24 12:00:00+03:00")
def test_reservation__create__reservation_unit_reservation_ends_in_the_repeated_hour(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now(
        reservation_ends_at=datetime.datetime.fromisoformat("2026-10-25T03:20:00+02:00"),
    )

    graphql.login_with_superuser()
    input_data = {
        "beginsAt": "2026-10-25T03:30:00+03:00",
        "endsAt": "2026-10-25T04:30:00+02:00",
        "reservationUnit": reservation_unit.pk,
    }
    response = graphql(CREATE_MUTATION, input_data=input_data)

    assert response.has_errors is False, response.errors

    reservation: Reservation = Reservation.objects.get(pk=response.first_query_object["pk"])
    assert reservation.begins_at == datetime.datetime.fromisoformat("2026-10-25T03:30:00+03:00")
    assert reservation.ends_at == datetime.datetime.fromisoformat("2026-10-25T04:30:00+02:00")


@freeze_time("2026-10-25 01:10:00+00:00")
def test_reservation__create__begin_in_the_past_in_the_repeated_hour(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now()

    graphql.login_with_superuser()
    input_data = {
        "beginsAt": "2026-10-25T03:30:00+03:00",
        "endsAt": "2026-10-25T04:30:00+02:00",
        "reservationUnit": reservation_unit.pk,
    }
    response = graphql(CREATE_MUTATION, input_data=input_data)

    assert response.field_error_messages() == ["Reservation cannot begin in the past."]
    assert Reservation.objects.exists() is False


class PublishTimeParams(NamedTuple):
    publish_begins_delta: int = 0
    publish_ends_delta: int = 0
    is_error: bool = False


@pytest.mark.parametrize(
    **parametrize_helper({
        "Publish began in the past": PublishTimeParams(publish_begins_delta=-10),
        "Publish begins in the future": PublishTimeParams(publish_begins_delta=10, is_error=True),
        "Publish ended in the past": PublishTimeParams(publish_ends_delta=-10, is_error=True),
        "Publish ends in the future": PublishTimeParams(publish_ends_delta=10),
    })
)
def test_reservation__create__reservation_unit_publish_in_the_past_or_future(
    graphql: GraphQLClient,
    publish_begins_delta: int,
    publish_ends_delta: int,
    is_error: bool,
) -> None:
    begin = next_hour(plus_hours=1)
    end = begin + datetime.timedelta(hours=1)

    reservation_unit = ReservationUnitFactory.create_reservable_now(
        publish_begins_at=next_hour(plus_days=publish_begins_delta) if publish_begins_delta else None,
        publish_ends_at=next_hour(plus_days=publish_ends_delta) if publish_ends_delta else None,
    )

    graphql.login_with_superuser()
    data = get_create_data(reservation_unit, begins_at=begin, ends_at=end)
    response = graphql(CREATE_MUTATION, input_data=data)

    if is_error:
        assert response.field_error_messages() == [
            "Reservation unit is not currently published.",
        ]
    else:
        assert response.has_errors is False, response.errors
        reservation: Reservation = Reservation.objects.get(pk=response.first_query_object["pk"])
        assert reservation.state == ReservationStateChoice.CREATED


def test_reservation__create__not_logged_in(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now()

    data = get_create_data(reservation_unit)
    response = graphql(CREATE_MUTATION, input_data=data)

    assert response.error_message() == "No permission to create."


def test_reservation__create__max_reservations_per_user__under(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now(max_reservations_per_user=1)

    graphql.login_with_superuser()
    data = get_create_data(reservation_unit)
    response = graphql(CREATE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    assert Reservation.objects.count() == 1


def test_reservation__create__max_reservations_per_user__over(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now(max_reservations_per_user=1)

    begin = next_hour(plus_hours=1)
    end = begin + datetime.timedelta(hours=1)

    user = graphql.login_with_superuser()
    ReservationFactory.create(
        begins_at=begin,
        ends_at=end,
        state=ReservationStateChoice.CONFIRMED,
        reservation_unit=reservation_unit,
        user=user,
    )

    data = get_create_data(
        reservation_unit,
        begins_at=begin + datetime.timedelta(hours=1),
        ends_at=end + datetime.timedelta(hours=1),
    )
    response = graphql(CREATE_MUTATION, input_data=data)

    assert response.field_error_messages() == [
        "Maximum number of active reservations for this reservation unit exceeded."
    ]


def test_reservation__create__max_reservations_per_user__non_normal_reservation(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now(max_reservations_per_user=1)

    begin = next_hour(plus_hours=3)
    end = begin + datetime.timedelta(hours=1)

    # Seasonal reservations don't count towards the `max_reservations_per_user` limit
    user = graphql.login_with_superuser()

    # Only NORMAL type choice should affect the count, all others should be ignored
    for type_choice in [
        ReservationTypeChoice.BLOCKED,
        ReservationTypeChoice.STAFF,
        ReservationTypeChoice.BEHALF,
        ReservationTypeChoice.SEASONAL,
    ]:
        ReservationFactory.create(
            begins_at=begin,
            ends_at=end,
            state=ReservationStateChoice.CONFIRMED,
            reservation_unit=reservation_unit,
            user=user,
            type=type_choice,
        )

    data = get_create_data(reservation_unit)

    assert Reservation.objects.count() == 4

    response = graphql(CREATE_MUTATION, input_data=data)
    assert response.has_errors is False, response.errors

    assert Reservation.objects.count() == 5


def test_reservation__create__max_reservations_per_user__past_reservations(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now(max_reservations_per_user=1)

    begin = next_hour(plus_hours=1)
    end = begin + datetime.timedelta(hours=1)

    user = graphql.login_with_superuser()
    ReservationFactory.create(
        begins_at=begin - datetime.timedelta(hours=3),
        ends_at=end - datetime.timedelta(hours=3),
        state=ReservationStateChoice.CONFIRMED,
        reservation_unit=reservation_unit,
        user=user,
    )

    data = get_create_data(reservation_unit, begins_at=begin, ends_at=end)
    response = graphql(CREATE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation: Reservation = Reservation.objects.get(pk=response.first_query_object["pk"])
    assert reservation.state == ReservationStateChoice.CREATED

    assert Reservation.objects.count() == 2


def test_reservation__create__max_reservations_per_user__reservations_for_other_unrelated_reservation_units(
    graphql: GraphQLClient,
) -> None:
    reservation_unit_1 = ReservationUnitFactory.create_reservable_now(max_reservations_per_user=1)
    reservation_unit_2 = ReservationUnitFactory.create()

    begin = next_hour(plus_hours=1)
    end = begin + datetime.timedelta(hours=1)

    user = graphql.login_with_superuser()
    ReservationFactory.create(
        begins_at=begin,
        ends_at=end,
        state=ReservationStateChoice.CONFIRMED,
        reservation_unit=reservation_unit_2,
        user=user,
    )

    data = get_create_data(reservation_unit_1, begins_at=begin, ends_at=end)
    response = graphql(CREATE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation: Reservation = Reservation.objects.get(pk=response.first_query_object["pk"])
    assert reservation.state == ReservationStateChoice.CREATED

    assert Reservation.objects.count() == 2


def test_reservation__create__max_reservations_per_user__reservations_for_other_related_reservation_units(
    graphql: GraphQLClient,
) -> None:
    """Reservations in the same hierarchy should NOT be counted towards the max_reservations_per_user limit."""
    reservation_unit_1: ReservationUnit = ReservationUnitFactory.create_reservable_now(
        max_reservations_per_user=1,
        spaces=[SpaceFactory.create()],
    )
    reservation_unit_2: ReservationUnit = ReservationUnitFactory.create(
        max_reservations_per_user=1,
        unit=reservation_unit_1.unit,  # In the same hierarchy as reservation_unit_1
        spaces=reservation_unit_1.spaces.all(),
    )

    begin = next_hour(plus_hours=1)
    end = begin + datetime.timedelta(hours=1)

    user = graphql.login_with_superuser()
    ReservationFactory.create(
        begins_at=begin + datetime.timedelta(hours=1),
        ends_at=end + datetime.timedelta(hours=1),
        state=ReservationStateChoice.CONFIRMED,
        reservation_unit=reservation_unit_2,
        user=user,
    )

    data = get_create_data(reservation_unit_1, begins_at=begin, ends_at=end)
    response = graphql(CREATE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation: Reservation = Reservation.objects.get(pk=response.first_query_object["pk"])
    assert reservation.state == ReservationStateChoice.CREATED

    assert Reservation.objects.count() == 2


def test_reservation__create__max_reservations_per_user__other_reservation_created_at_the_same_time(
    graphql: GraphQLClient,
) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now(max_reservations_per_user=1)
    user = graphql.login_with_regular_user()

    begin = next_hour(plus_hours=1)
    end = begin + datetime.timedelta(hours=1)

    other_reservation: Reservation | None = None

    # The new reservation is saved after validation and before the second max reservations check.
    # Saving the other reservation here makes it look as if another request saved it at the same moment.
    def create_other_reservation(instance: Reservation, created: bool, **kwargs: Any) -> None:
        nonlocal other_reservation
        if not created or instance.begins_at != begin:
            return

        other_reservation = ReservationFactory.create(
            begins_at=begin + datetime.timedelta(hours=1),
            ends_at=end + datetime.timedelta(hours=1),
            state=ReservationStateChoice.CREATED,
            reservation_unit=reservation_unit,
            user=user,
        )

    data = get_create_data(reservation_unit, begins_at=begin, ends_at=end)

    post_save.connect(create_other_reservation, sender=Reservation)
    try:
        response = graphql(CREATE_MUTATION, input_data=data)
    finally:
        post_save.disconnect(create_other_reservation, sender=Reservation)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == [
        "Maximum number of active reservations for this reservation unit exceeded."
    ]

    assert list(Reservation.objects.all()) == [other_reservation]


class ReservationsMinMaxDaysParams(NamedTuple):
    reservation_days_delta: int
    reservations_max_days_before: int | None = None
    reservations_min_days_before: int | None = None
    error_message: str | None = None


@pytest.mark.parametrize(
    **parametrize_helper({
        "Max days before exceeded": ReservationsMinMaxDaysParams(
            reservation_days_delta=2,
            reservations_max_days_before=2,
            error_message="Reservation start time is earlier than 2 days before.",
        ),
        "Max days before in limits": ReservationsMinMaxDaysParams(
            reservation_days_delta=0,
            reservations_max_days_before=2,
            error_message=None,
        ),
        "Min days before in limits": ReservationsMinMaxDaysParams(
            reservation_days_delta=2,
            reservations_min_days_before=2,
            error_message=None,
        ),
        "Min days before subceeded": ReservationsMinMaxDaysParams(
            reservation_days_delta=0,
            reservations_min_days_before=2,
            error_message="Reservation start time is later than 2 days before.",
        ),
    })
)
def test_reservation__create__reservation_unit_reservations_min_and_max_days_before_and_after(
    graphql: GraphQLClient,
    reservation_days_delta: int,
    reservations_max_days_before: int | None,
    reservations_min_days_before: int | None,
    error_message: str | None,
) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now(
        reservations_max_days_before=reservations_max_days_before,
        reservations_min_days_before=reservations_min_days_before,
    )

    begin = next_hour(plus_hours=1, plus_days=reservation_days_delta)
    end = next_hour(plus_hours=2, plus_days=reservation_days_delta)

    graphql.login_with_superuser()
    data = get_create_data(reservation_unit, begins_at=begin, ends_at=end)
    response = graphql(CREATE_MUTATION, input_data=data)

    if error_message:
        assert response.has_errors is True, response
        assert response.field_error_messages() == [error_message]
    else:
        assert response.has_errors is False, response.errors
        reservation: Reservation = Reservation.objects.get(pk=response.first_query_object["pk"])
        assert reservation.state == ReservationStateChoice.CREATED


class BookingWindowParams(NamedTuple):
    now: datetime.datetime
    begins_at: datetime.datetime
    reservations_max_days_before: int | None = None
    reservations_min_days_before: int | None = None
    error_message: str | None = None


@pytest.mark.parametrize(
    **parametrize_helper({
        "Min days before in limits, spring": BookingWindowParams(
            now=local_datetime(2026, 3, 28, 12),
            begins_at=local_datetime(2026, 3, 30),
            reservations_min_days_before=2,
        ),
        "Min days before subceeded, spring": BookingWindowParams(
            now=local_datetime(2026, 3, 28, 12),
            begins_at=local_datetime(2026, 3, 29, 23, 45),
            reservations_min_days_before=2,
            error_message="Reservation start time is later than 2 days before.",
        ),
        "Min days before in limits, autumn": BookingWindowParams(
            now=local_datetime(2026, 10, 24, 12),
            begins_at=local_datetime(2026, 10, 26),
            reservations_min_days_before=2,
        ),
        "Min days before subceeded, autumn": BookingWindowParams(
            now=local_datetime(2026, 10, 24, 12),
            begins_at=local_datetime(2026, 10, 25, 23, 45),
            reservations_min_days_before=2,
            error_message="Reservation start time is later than 2 days before.",
        ),
        "Max days before in limits, spring": BookingWindowParams(
            now=local_datetime(2026, 3, 28, 12),
            begins_at=local_datetime(2026, 3, 30, 12),
            reservations_max_days_before=2,
        ),
        "Max days before exceeded, spring": BookingWindowParams(
            now=local_datetime(2026, 3, 28, 12),
            begins_at=local_datetime(2026, 3, 30, 12, 15),
            reservations_max_days_before=2,
            error_message="Reservation start time is earlier than 2 days before.",
        ),
        "Max days before in limits, autumn": BookingWindowParams(
            now=local_datetime(2026, 10, 24, 12),
            begins_at=local_datetime(2026, 10, 26, 12),
            reservations_max_days_before=2,
        ),
        "Max days before exceeded, autumn": BookingWindowParams(
            now=local_datetime(2026, 10, 24, 12),
            begins_at=local_datetime(2026, 10, 26, 12, 15),
            reservations_max_days_before=2,
            error_message="Reservation start time is earlier than 2 days before.",
        ),
    })
)
def test_reservation__create__reservation_unit_reservations_min_and_max_days_before__daylight_saving_time_change(
    graphql: GraphQLClient,
    now: datetime.datetime,
    begins_at: datetime.datetime,
    reservations_max_days_before: int | None,
    reservations_min_days_before: int | None,
    error_message: str | None,
) -> None:
    with freeze_time(now):
        reservation_unit = ReservationUnitFactory.create_reservable_now(
            reservations_max_days_before=reservations_max_days_before,
            reservations_min_days_before=reservations_min_days_before,
        )

        graphql.login_with_superuser()
        data = get_create_data(reservation_unit, begins_at=begins_at)
        response = graphql(CREATE_MUTATION, input_data=data)

    if error_message:
        assert response.has_errors is True, response
        assert response.field_error_messages() == [error_message]
    else:
        assert response.has_errors is False, response.errors
        reservation = Reservation.objects.get(pk=response.first_query_object["pk"])
        assert reservation.begins_at == begins_at


def test_reservation__create__reservation_unit_reservation_kind_is_season(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now(reservation_kind=ReservationKind.SEASON)

    graphql.login_with_superuser()
    data = get_create_data(reservation_unit)
    response = graphql(CREATE_MUTATION, input_data=data)

    assert response.field_error_messages() == ["Reservation unit is not direct bookable."]


def test_reservation__create__price_calculation__free_reservation_unit(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now()

    graphql.login_with_superuser()
    data = get_create_data(reservation_unit)
    response = graphql(CREATE_MUTATION, input_data=data)

    reservation = Reservation.objects.get(pk=response.first_query_object["pk"])

    assert reservation.total_price == 0  # Free units should always be 0 €
    assert (
        reservation.total_price_without_overrides == reservation.total_price
    )  # Non subsidised price be the same as price
    assert reservation.price_lines.get().unit_amount == 0
    assert reservation.price_lines.get().tax_percentage == 0


def test_reservation__create__pricing_requires_payment_type(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now(
        own_price__amount=Decimal(20),
        own_price__price_unit=PriceUnit.FIXED,
        own_price__tax_level__rates__percentage=Decimal(10),
        payment_type=None,
        payment_product__id=uuid.uuid4(),
    )

    graphql.login_with_superuser()
    data = get_create_data(reservation_unit)

    response = graphql(CREATE_MUTATION, input_data=data)

    assert response.has_errors is True, response.errors
    assert response.field_error_messages() == ["Reservation unit has no payment type."]


def test_reservation__create__price_calculation__fixed_price_reservation_unit(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now(
        own_price__amount=Decimal(20),
        own_price__price_unit=PriceUnit.FIXED,
        own_price__tax_level__rates__percentage=Decimal(10),
        payment_type=PaymentType.ONLINE,
        payment_product__id=uuid.uuid4(),
    )

    graphql.login_with_superuser()
    data = get_create_data(reservation_unit)

    response = graphql(CREATE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation: Reservation = Reservation.objects.get(pk=response.first_query_object["pk"])

    assert reservation.total_price == Decimal(20)
    assert reservation.total_price_without_overrides == Decimal(20)
    assert reservation.price_lines.get().unit_amount == Decimal(20)
    assert reservation.price_lines.get().tax_percentage == Decimal(10)


def test_reservation__create__saves_price_lines(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now(
        own_price__amount=Decimal(20),
        own_price__price_unit=PriceUnit.FIXED,
        own_price__tax_level__rates__percentage=Decimal(10),
        payment_type=PaymentType.ON_SITE,
    )
    component = PriceComponent.objects.get(
        pricing_group__reservation_unit_pricing_groups__reservation_unit=reservation_unit,
    )

    graphql.login_with_superuser()
    data = get_create_data(reservation_unit)
    response = graphql(CREATE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    price_lines = ReservationPriceLine.objects.filter(reservation=response.first_query_object["pk"])
    assert list(price_lines.values_list("price_component", "quantity", "unit_amount", "amount", "tax_percentage")) == [
        (component.pk, Decimal(1), Decimal(20), Decimal(20), Decimal(10)),
    ]


def test_reservation__create__price_calculation__time_based_price(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now(
        own_price__amount=Decimal(20),
        own_price__price_unit=PriceUnit.PER_15_MINS,
        own_price__tax_level__rates__percentage=Decimal(10),
        payment_type=PaymentType.ONLINE,
        payment_product__id=uuid.uuid4(),
    )

    graphql.login_with_superuser()
    data = get_create_data(reservation_unit)
    response = graphql(CREATE_MUTATION, input_data=data)

    reservation: Reservation = Reservation.objects.get(pk=response.first_query_object["pk"])

    assert reservation.total_price == Decimal(80)
    assert reservation.total_price_without_overrides == Decimal(80)
    assert reservation.price_lines.get().unit_amount == Decimal(20)
    assert reservation.price_lines.get().tax_percentage == Decimal(10)


@freeze_time(local_datetime(2026, 10, 24, 12))
def test_reservation__create__price_calculation__time_based_price__daylight_saving_time_ends(
    graphql: GraphQLClient,
) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now(
        own_price__amount=Decimal(10),
        own_price__price_unit=PriceUnit.PER_HOUR,
        own_price__tax_level__rates__percentage=Decimal(10),
        payment_type=PaymentType.ONLINE,
        payment_product__id=uuid.uuid4(),
    )

    # Clocks are turned back from 04:00 to 03:00 on this night, so the reservation lasts 7 hours.
    begins_at = local_datetime(2026, 10, 25, 1)
    ends_at = local_datetime(2026, 10, 25, 7)

    graphql.login_with_superuser()
    data = get_create_data(reservation_unit, begins_at=begins_at, ends_at=ends_at)
    response = graphql(CREATE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation: Reservation = Reservation.objects.get(pk=response.first_query_object["pk"])
    assert reservation.total_price == Decimal(70)


def test_reservation__create__price_calculation__future_pricing(graphql: GraphQLClient) -> None:
    now = local_start_of_day()

    reservation_unit = ReservationUnitFactory.create_reservable_now(
        payment_product__id=uuid.uuid4(),
        # Current pricing
        own_price__begins=now,
        own_price__price_unit=PriceUnit.FIXED,
        own_price__amount=Decimal(6),
        own_price__tax_level__rates__percentage=Decimal(24),
        own_price__valid_until=now.date() + datetime.timedelta(days=1),
        payment_type=PaymentType.ONLINE,
    )
    PriceComponentFactory.create(
        pricing_group=reservation_unit.reservation_unit_pricing_groups.get().pricing_group,
        valid_from=now.date() + datetime.timedelta(days=1),
        price_unit=PriceUnit.FIXED,
        amount=Decimal(10),
        tax_level__rates__percentage=Decimal(24),
        sales_item=reservation_unit.payment_products.get().sales_item,
    )

    graphql.login_with_superuser()
    data = get_create_data(reservation_unit, begins_at=now + datetime.timedelta(days=1, hours=1))
    response = graphql(CREATE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation: Reservation = Reservation.objects.get(pk=response.first_query_object["pk"])

    assert reservation.total_price == Decimal(10)
    assert reservation.total_price_without_overrides == Decimal(10)
    assert reservation.price_lines.get().unit_amount == Decimal(10)
    assert reservation.price_lines.get().tax_percentage == Decimal(24)


def test_reservation__create__price_calculation__tax_rate_on_creation_date(graphql: GraphQLClient) -> None:
    now = local_start_of_day()

    tax_level = TaxLevelFactory.create(rates__percentage=Decimal(24))
    reservation_unit = ReservationUnitFactory.create_reservable_now(
        payment_product__id=uuid.uuid4(),
        own_price__begins=now,
        own_price__price_unit=PriceUnit.FIXED,
        own_price__amount=Decimal(10),
        own_price__tax_level=tax_level,
        payment_type=PaymentType.ONLINE,
    )

    TaxLevelRateFactory.create(
        tax_level=tax_level,
        begins=now.date() + datetime.timedelta(days=1),
        percentage=Decimal("25.5"),
    )

    graphql.login_with_superuser()
    data = get_create_data(reservation_unit, begins_at=now + datetime.timedelta(days=1, hours=1))
    response = graphql(CREATE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation: Reservation = Reservation.objects.get(pk=response.first_query_object["pk"])
    assert reservation.total_price == Decimal(10)
    assert reservation.price_lines.get().tax_percentage == Decimal(24)


def test_reservation__create__price_calculation__tax_level_has_no_rate_today(graphql: GraphQLClient) -> None:
    now = local_start_of_day()
    tomorrow = now.date() + datetime.timedelta(days=1)

    reservation_unit = ReservationUnitFactory.create_reservable_now(
        payment_product__id=uuid.uuid4(),
        own_price__begins=now,
        own_price__price_unit=PriceUnit.FIXED,
        own_price__amount=Decimal(10),
        own_price__tax_level__name="Yleinen",
        own_price__tax_level__rates__begins=tomorrow,
        payment_type=PaymentType.ONLINE,
    )

    graphql.login_with_superuser()
    data = get_create_data(reservation_unit, begins_at=now + datetime.timedelta(days=1, hours=1))
    response = graphql(CREATE_MUTATION, input_data=data)

    assert response.has_errors is True, response
    assert response.field_error_messages() == [f"Tax level 'Yleinen' has no rate on {now.date().isoformat()}."]
    assert response.field_error_codes() == [error_codes.PRICE_CALCULATION_FAILED]

    assert Reservation.objects.count() == 0


def test_reservation__create__price_calculation__on_site_doesnt_require_payment_product(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now(
        own_price__amount=Decimal(20),
        own_price__price_unit=PriceUnit.FIXED,
        own_price__tax_level__rates__percentage=Decimal(10),
        payment_type=PaymentType.ON_SITE,
        payment_product=None,
    )

    graphql.login_with_superuser()
    data = get_create_data(reservation_unit)

    response = graphql(CREATE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation: Reservation = Reservation.objects.get(pk=response.first_query_object["pk"])

    assert reservation.total_price == Decimal(20)
    assert reservation.total_price_without_overrides == Decimal(20)
    assert reservation.price_lines.get().unit_amount == Decimal(20)
    assert reservation.price_lines.get().tax_percentage == Decimal(10)


def test_reservation__create__duration_is_not_multiple_of_interval(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now()

    begin = next_hour(plus_hours=1)
    end = next_hour(plus_hours=2, plus_minutes=1)

    graphql.login_with_superuser()
    input_data = get_create_data(reservation_unit, begins_at=begin, ends_at=end)

    response = graphql(CREATE_MUTATION, input_data=input_data)

    assert response.field_error_messages() == [
        "Reservation duration is not a multiple of the start interval of 15 minutes."
    ]


def test_reservation__create__duration_is_zero(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now()

    begin = next_hour(plus_hours=1)

    graphql.login_with_superuser()
    input_data = get_create_data(reservation_unit, begins_at=begin, ends_at=begin)

    response = graphql(CREATE_MUTATION, input_data=input_data)

    assert response.field_error_messages() == ["Reservation must end after it begins"]
    assert Reservation.objects.exists() is False


def test_reservation__create__begin_time_is_not_on_start_interval(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now()

    begin = next_hour(plus_hours=1, plus_minutes=5)
    end = begin + datetime.timedelta(hours=1)

    graphql.login_with_superuser()
    input_data = get_create_data(reservation_unit, begins_at=begin, ends_at=end)

    response = graphql(CREATE_MUTATION, input_data=input_data)

    assert response.field_error_messages() == [
        "Reservation start time does not match the reservation unit's allowed start interval."
    ]
    assert Reservation.objects.exists() is False


@pytest.mark.parametrize("arm", [ProfileLoginAMR.SUOMI_FI, ProfileLoginAMR.HELTUNNISTUSSUOMIFI])
def test_reservation__create__prefill_profile_data(
    graphql: GraphQLClient, settings: Settings, arm: ProfileLoginAMR
) -> None:
    # given:
    # - Prefill setting is on
    # - There is a reservation unit in the system
    # - The reservation unit has a reservable time span
    # - A regular user who has logged in with Suomi.fi is using the system
    settings.PREFILL_RESERVATION_WITH_PROFILE_DATA = True

    reservation_unit = ReservationUnitFactory.create_reservable_now()
    user = UserFactory.create(social_auth__extra_data__amr=arm)
    graphql.force_login(user)

    # when:
    # - The user tries to create a reservation
    data = get_create_data(reservation_unit)
    with mock_profile_reader():
        response = graphql(CREATE_MUTATION, input_data=data)

    # then:
    # - There are no errors in the response
    # - The reservation is prefilled from the users profile data
    assert response.has_errors is False, response.errors

    reservation = Reservation.objects.get(pk=response.first_query_object["pk"])

    # Check that the reservation has been prefilled with the profile data
    assert reservation.reservee_first_name == "Example"
    assert reservation.reservee_last_name == "User"
    assert reservation.reservee_email == "user@example.com"
    assert reservation.reservee_phone == "0123456789"
    assert reservation.reservee_address_zip == "00100"
    assert reservation.municipality == MunicipalityChoice.HELSINKI


def test_reservation__create__prefill_profile_data__null_values(graphql: GraphQLClient, settings: Settings) -> None:
    # given:
    # - Prefill setting is on
    # - There is a reservation unit in the system
    # - The reservation unit has a reservable time span
    # - There is a city in the system
    # - A regular user who has logged in with Suomi.fi is using the system
    settings.PREFILL_RESERVATION_WITH_PROFILE_DATA = True

    reservation_unit = ReservationUnitFactory.create_reservable_now()
    user = UserFactory.create_profile_user()
    graphql.force_login(user)

    # when:
    # - The user tries to create a reservation, but receives null data from Helsinki profile
    data = get_create_data(reservation_unit)
    null_data = {
        "firstName": None,
        "lastName": None,
        "primaryEmail": None,
        "primaryPhone": None,
        "primaryAddress": None,
        "verifiedPersonalInformation": None,
    }
    with mock_profile_reader(**null_data):
        response = graphql(CREATE_MUTATION, input_data=data)

    # then:
    # - There are no errors in the response
    # - The reservation is prefilled from the users profile data
    assert response.has_errors is False, response.errors

    reservation = Reservation.objects.get(pk=response.first_query_object["pk"])

    # Check that the reservation has been prefilled with the profile data
    assert reservation.reservee_first_name == ""
    assert reservation.reservee_last_name == ""
    assert reservation.reservee_email is None
    assert reservation.reservee_phone == ""
    assert reservation.reservee_address_zip == ""
    assert reservation.municipality is None


@patch_method(HelsinkiProfileClient.request, return_value=ResponseMock(status_code=500, json_data={}))
@patch_method(HelsinkiProfileClient.get_token, return_value="foo")
@patch_method(SentryLogger.log_exception)
def test_reservation__create__prefilled_with_profile_data__api_call_fails(
    graphql: GraphQLClient, settings: Settings
) -> None:
    # given:
    # - Prefill setting is on
    # - There is a reservation unit in the system
    # - The reservation unit has a reservable time span
    # - A regular user who has logged in with Suomi.fi is using the system
    settings.PREFILL_RESERVATION_WITH_PROFILE_DATA = True

    reservation_unit = ReservationUnitFactory.create_reservable_now()
    user = UserFactory.create_profile_user()
    graphql.force_login(user)

    # when:
    # - The user tries to create a reservation, but the helsinki profile call fails.
    data = get_create_data(reservation_unit)
    response = graphql(CREATE_MUTATION, input_data=data)

    # then:
    # - There are no errors in the response
    # - The reservation was not prefilled from the users profile data
    assert response.has_errors is False, response.errors

    reservation = Reservation.objects.get(pk=response.first_query_object["pk"])
    assert reservation.reservee_first_name == ""
    assert reservation.reservee_last_name == ""
    assert reservation.reservee_address_zip == ""
    assert reservation.municipality is None

    # External service call raises known exception, so no Sentry logging is done.
    assert as_mock(SentryLogger.log_exception).call_count == 0


@patch_method(HelsinkiProfileClient.request, return_value=ResponseMock(status_code=500, json_data={}))
@patch_method(SentryLogger.log_exception)
def test_reservation__create__prefilled_with_profile_data__api_call_fails__use_data_in_session(
    graphql: GraphQLClient, settings: Settings
) -> None:
    # given:
    # - Prefill setting is on
    # - There is a reservation unit in the system
    # - The reservation unit has a reservable time span
    # - A regular user who has logged in with Suomi.fi is using the system
    settings.PREFILL_RESERVATION_WITH_PROFILE_DATA = True

    reservation_unit = ReservationUnitFactory.create_reservable_now()
    user = UserFactory.create(social_auth__extra_data__amr=ProfileLoginAMR.SUOMI_FI)
    graphql.force_login(user)

    # when:
    # - The user tries to create a reservation, but the helsinki profile call fails.
    # - The session has prefill data stored
    def update_session_prefill_info(session: SessionMapping, **kwargs: Any) -> str:
        """Update the session to include prefill data."""
        session["reservation_prefill_info"] = ReservationPrefillInfo(
            reservee_first_name="Example",
            reservee_last_name="User",
            reservee_email="user@example.com",
            reservee_phone="0123456789",
            reservee_address_zip="00100",
            municipality=MunicipalityChoice.HELSINKI.value,
        )
        return "foo"

    data = get_create_data(reservation_unit)
    with patch_method(HelsinkiProfileClient.get_token, side_effect=update_session_prefill_info):
        response = graphql(CREATE_MUTATION, input_data=data)

    # then:
    # - There are no errors in the response
    # - The reservation was prefilled from the users profile data that was stored in SessionStorage
    assert response.has_errors is False, response.errors

    reservation = Reservation.objects.get(pk=response.first_query_object["pk"])
    assert reservation.reservee_first_name == "Example"
    assert reservation.reservee_last_name == "User"
    assert reservation.reservee_email == "user@example.com"
    assert reservation.reservee_phone == "0123456789"
    assert reservation.reservee_address_zip == "00100"
    assert reservation.municipality == MunicipalityChoice.HELSINKI


def test_reservation__create__prefilled_with_profile_data__use_data_in_session__old_version(
    graphql: GraphQLClient, settings: Settings
) -> None:
    # given:
    # - Prefill setting is on
    # - There is a reservation unit in the system
    # - The reservation unit has a reservable time span
    # - A regular user who has logged in with Suomi.fi is using the system
    settings.PREFILL_RESERVATION_WITH_PROFILE_DATA = True

    reservation_unit = ReservationUnitFactory.create_reservable_now()
    user = UserFactory.create(social_auth__extra_data__amr=ProfileLoginAMR.SUOMI_FI)
    graphql.force_login(user)

    # when:
    # - The user tries to create a reservation, but the helsinki profile call fails.
    # - The session has prefill data from an older version, with an unknown key and a missing key
    def update_session_prefill_info(session: SessionMapping, **kwargs: Any) -> str:
        session["reservation_prefill_info"] = {
            "reservee_first_name": "Example",
            "reservee_last_name": "User",
            "reservee_email": "user@example.com",
            "reservee_phone": "0123456789",
            "reservee_address_zip": "00100",
            "reservee_address_city": "Helsinki",
        }
        return "foo"

    data = get_create_data(reservation_unit)
    with patch_method(HelsinkiProfileClient.get_token, side_effect=update_session_prefill_info):
        response = graphql(CREATE_MUTATION, input_data=data)

    # then:
    # - There are no errors in the response
    # - The reservation was prefilled with the known keys from the session
    assert response.has_errors is False, response.errors

    reservation = Reservation.objects.get(pk=response.first_query_object["pk"])
    assert reservation.reservee_first_name == "Example"
    assert reservation.reservee_last_name == "User"
    assert reservation.reservee_email == "user@example.com"
    assert reservation.reservee_phone == "0123456789"
    assert reservation.reservee_address_zip == "00100"
    assert reservation.municipality is None


@pytest.mark.parametrize("arm", ADLoginAMR)
def test_reservation__create__prefilled_with_profile_data__ad_login(
    graphql: GraphQLClient, settings: Settings, arm: ADLoginAMR
) -> None:
    # given:
    # - Prefill setting is on
    # - There is a reservation unit in the system
    # - There is a city in the system
    # - A regular user who has logged in with Azure AD is using the system
    settings.PREFILL_RESERVATION_WITH_PROFILE_DATA = True

    reservation_unit = ReservationUnitFactory.create_reservable_now()
    user = UserFactory.create(social_auth__extra_data__amr=arm, email="test@hel.fi")
    graphql.force_login(user)

    # when:
    # - The user tries to create a reservation
    data = get_create_data(reservation_unit)
    with mock_profile_reader():
        response = graphql(CREATE_MUTATION, input_data=data)

    # then:
    # - There are no errors in the response
    # - The reservation was not prefilled from the users profile data
    assert response.has_errors is False, response.errors

    reservation = Reservation.objects.get(pk=response.first_query_object["pk"])
    assert reservation.reservee_first_name == ""
    assert reservation.reservee_last_name == ""
    assert reservation.reservee_address_zip == ""
    assert reservation.municipality is None


@freeze_time("2021-01-01T00:00:00Z")
def test_reservation__create__reservation_block_whole_day__non_reserved_time_is_filled_by_buffers(
    graphql: GraphQLClient,
) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now(
        reservation_block_whole_day=True,
    )

    graphql.login_with_regular_user()

    input_data = {
        "beginsAt": local_datetime(2021, 1, 1, hour=12).isoformat(),
        "endsAt": local_datetime(2021, 1, 1, hour=13).isoformat(),
        "reservationUnit": reservation_unit.pk,
    }

    response = graphql(CREATE_MUTATION, input_data=input_data)
    assert response.has_errors is False, response.errors

    reservation: Reservation = Reservation.objects.get(pk=response.first_query_object["pk"])

    assert reservation.begins_at == local_datetime(2021, 1, 1, hour=12)
    assert reservation.ends_at == local_datetime(2021, 1, 1, hour=13)
    assert reservation.buffer_time_before == datetime.timedelta(hours=12)
    assert reservation.buffer_time_after == datetime.timedelta(hours=11)


@freeze_time("2021-01-01T00:00:00Z")
def test_reservation__create__reservation_block_whole_day__start_and_end_at_midnight_has_no_buffers(
    graphql: GraphQLClient,
) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now(
        reservation_block_whole_day=True,
    )

    graphql.login_with_regular_user()

    input_data = {
        "beginsAt": local_datetime(2021, 1, 2, hour=0).isoformat(),
        "endsAt": local_datetime(2021, 1, 3, hour=0).isoformat(),
        "reservationUnit": reservation_unit.pk,
    }

    response = graphql(CREATE_MUTATION, input_data=input_data)
    assert response.has_errors is False, response.errors

    reservation: Reservation = Reservation.objects.get(pk=response.first_query_object["pk"])

    assert reservation.begins_at == local_datetime(2021, 1, 2, hour=0)
    assert reservation.ends_at == local_datetime(2021, 1, 3, hour=0)
    assert reservation.buffer_time_before == datetime.timedelta(hours=0)
    assert reservation.buffer_time_after == datetime.timedelta(hours=0)


@freeze_time("2021-01-01T00:00:00Z")
def test_reservation__create__reservation_block_whole_day__back_to_back_whole_days(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now(
        reservation_block_whole_day=True,
    )

    ReservationFactory.create_for_reservation_unit(
        reservation_unit=reservation_unit,
        begins_at=local_datetime(2021, 1, 3, hour=0),
        ends_at=local_datetime(2021, 1, 4, hour=0),
        state=ReservationStateChoice.CONFIRMED,
    )
    ReservationUnitHierarchy.refresh()

    graphql.login_with_regular_user()

    input_data = {
        "beginsAt": local_datetime(2021, 1, 2, hour=0).isoformat(),
        "endsAt": local_datetime(2021, 1, 3, hour=0).isoformat(),
        "reservationUnit": reservation_unit.pk,
    }

    response = graphql(CREATE_MUTATION, input_data=input_data)
    assert response.has_errors is False, response.errors

    reservation: Reservation = Reservation.objects.get(pk=response.first_query_object["pk"])
    assert reservation.begins_at == local_datetime(2021, 1, 2, hour=0)
    assert reservation.ends_at == local_datetime(2021, 1, 3, hour=0)
    assert reservation.state == ReservationStateChoice.CREATED


# The clocks move from 03:00 to 04:00 on the night of 2026-03-29, so that day has 23 hours.
@freeze_time(local_datetime(2026, 3, 27, 12))
def test_reservation__create__reservation_block_whole_day__buffers_on_daylight_saving_time_change_day(
    graphql: GraphQLClient,
) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now(
        reservation_block_whole_day=True,
    )

    graphql.login_with_regular_user()

    input_data = {
        "beginsAt": local_datetime(2026, 3, 29, 10).isoformat(),
        "endsAt": local_datetime(2026, 3, 29, 12).isoformat(),
        "reservationUnit": reservation_unit.pk,
    }

    response = graphql(CREATE_MUTATION, input_data=input_data)
    assert response.has_errors is False, response.errors

    reservation: Reservation = Reservation.objects.get(pk=response.first_query_object["pk"])

    assert reservation.buffer_time_before == datetime.timedelta(hours=9)
    assert reservation.buffer_time_after == datetime.timedelta(hours=12)


@freeze_time(local_datetime(2026, 3, 27, 12))
def test_reservation__create__reservation_block_whole_day__back_to_back__before_daylight_saving_time_change_day(
    graphql: GraphQLClient,
) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now(
        reservation_block_whole_day=True,
    )

    ReservationFactory.create_for_reservation_unit(
        reservation_unit=reservation_unit,
        begins_at=local_datetime(2026, 3, 29, 10),
        ends_at=local_datetime(2026, 3, 29, 12),
        state=ReservationStateChoice.CONFIRMED,
    )
    ReservationUnitHierarchy.refresh()

    graphql.login_with_regular_user()

    input_data = {
        "beginsAt": local_datetime(2026, 3, 28).isoformat(),
        "endsAt": local_datetime(2026, 3, 29).isoformat(),
        "reservationUnit": reservation_unit.pk,
    }

    response = graphql(CREATE_MUTATION, input_data=input_data)
    assert response.has_errors is False, response.errors

    reservation: Reservation = Reservation.objects.get(pk=response.first_query_object["pk"])
    assert reservation.begins_at == local_datetime(2026, 3, 28)
    assert reservation.ends_at == local_datetime(2026, 3, 29)
    assert reservation.buffer_time_before == datetime.timedelta()
    assert reservation.buffer_time_after == datetime.timedelta()


@freeze_time(local_datetime(2026, 3, 27, 12))
def test_reservation__create__reservation_block_whole_day__back_to_back__on_daylight_saving_time_change_day(
    graphql: GraphQLClient,
) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now(
        reservation_block_whole_day=True,
    )

    ReservationFactory.create_for_reservation_unit(
        reservation_unit=reservation_unit,
        begins_at=local_datetime(2026, 3, 28),
        ends_at=local_datetime(2026, 3, 29),
        state=ReservationStateChoice.CONFIRMED,
    )
    ReservationUnitHierarchy.refresh()

    graphql.login_with_regular_user()

    input_data = {
        "beginsAt": local_datetime(2026, 3, 29, 10).isoformat(),
        "endsAt": local_datetime(2026, 3, 29, 12).isoformat(),
        "reservationUnit": reservation_unit.pk,
    }

    response = graphql(CREATE_MUTATION, input_data=input_data)
    assert response.has_errors is False, response.errors

    reservation: Reservation = Reservation.objects.get(pk=response.first_query_object["pk"])
    assert reservation.begins_at == local_datetime(2026, 3, 29, 10)
    assert reservation.ends_at == local_datetime(2026, 3, 29, 12)
    assert reservation.buffer_time_before == datetime.timedelta(hours=9)
    assert reservation.buffer_time_after == datetime.timedelta(hours=12)


@freeze_time("2021-01-01T12:00:00Z")
@pytest.mark.parametrize(
    ("new_reservation_begin_delta", "error_message"),
    [
        (datetime.timedelta(hours=-3), "Reservation overlaps with existing reservations."),
        (datetime.timedelta(hours=3), "Reservation overlaps with existing reservations."),
    ],
)
def test_reservation__create__reservation_block_whole_day__blocks_reserving_for_new_reservation(
    graphql: GraphQLClient,
    new_reservation_begin_delta: datetime.timedelta,
    error_message: str,
) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now(
        reservation_block_whole_day=True,
    )

    begin = next_hour(plus_hours=5)
    end = begin + datetime.timedelta(hours=1)

    ReservationFactory.create_for_reservation_unit(reservation_unit=reservation_unit, begins_at=begin, ends_at=end)

    graphql.login_with_regular_user()

    input_data = {
        "beginsAt": (begin + new_reservation_begin_delta).isoformat(),
        "endsAt": (end + new_reservation_begin_delta).isoformat(),
        "reservationUnit": reservation_unit.pk,
    }

    ReservationUnitHierarchy.refresh()

    response = graphql(CREATE_MUTATION, input_data=input_data)
    assert response.field_error_messages() == [error_message]


@pytest.mark.parametrize(
    ("amr", "expected"),
    [
        (ADLoginAMR.HELSINKIAZUREAD, True),
        (ProfileLoginAMR.SUOMI_FI, False),
    ],
)
def test_reservation__create__reservee_used_ad_login(graphql: GraphQLClient, amr: str, expected: bool) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now()
    user = UserFactory.create(social_auth__extra_data__amr=amr, email="test@hel.fi")
    graphql.force_login(user)

    data = get_create_data(reservation_unit)
    response = graphql(CREATE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation = Reservation.objects.get(pk=response.first_query_object["pk"])
    assert reservation.reservee_used_ad_login is expected


@freeze_time(local_datetime(2024, 1, 1))
def test_reservation__create__require_adult_reservee__is_adult(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now(require_adult_reservee=True)

    user = UserFactory.create_profile_user(date_of_birth=local_date(2006, 1, 1))

    graphql.force_login(user)

    data = get_create_data(reservation_unit)
    response = graphql(CREATE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    assert Reservation.objects.filter(pk=response.first_query_object["pk"]).exists()


@freeze_time(local_datetime(2024, 1, 1))
def test_reservation__create__require_adult_reservee__is_under_age(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now(require_adult_reservee=True)

    user = UserFactory.create_profile_user(date_of_birth=local_date(2006, 1, 2))

    graphql.force_login(user)

    data = get_create_data(reservation_unit)
    response = graphql(CREATE_MUTATION, input_data=data)

    assert response.field_error_messages() == ["User is not of age"]


@freeze_time(local_datetime(2024, 1, 1))
def test_reservation__create__require_adult_reservee__is_under_age__reservation_unit_allows(
    graphql: GraphQLClient,
) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now(require_adult_reservee=False)

    user = UserFactory.create_profile_user(date_of_birth=local_date(2006, 1, 2))

    graphql.force_login(user)

    data = get_create_data(reservation_unit)
    response = graphql(CREATE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    assert Reservation.objects.filter(pk=response.first_query_object["pk"]).exists()


@freeze_time(local_datetime(2024, 1, 1))
def test_reservation__create__require_adult_reservee__no_id_token(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now(require_adult_reservee=True)

    # We don't have an ID token, so we don't know if this is an AD user.
    # Still, we have have a birthday that indicates they are an adult.
    user = UserFactory.create(date_of_birth=local_date(2006, 1, 1))

    graphql.force_login(user)

    data = get_create_data(reservation_unit)
    response = graphql(CREATE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    assert Reservation.objects.filter(pk=response.first_query_object["pk"]).exists()


def test_reservation__create__require_adult_reservee__is_ad_user__internal(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now(require_adult_reservee=True)

    user = UserFactory.create_ad_user(email="test@hel.fi")

    graphql.force_login(user)

    data = get_create_data(reservation_unit)
    response = graphql(CREATE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    assert Reservation.objects.filter(pk=response.first_query_object["pk"]).exists()


def test_reservation__create__require_adult_reservee__is_ad_user__not_internal(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now(require_adult_reservee=True)

    user = UserFactory.create_ad_user(email="test@example.com")

    graphql.force_login(user)

    data = get_create_data(reservation_unit)
    response = graphql(CREATE_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == ["AD user is not an internal user."]


def test_reservation__create__require_adult_reservee__is_ad_user__not_internal__is_superuser(
    graphql: GraphQLClient,
) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now(require_adult_reservee=True)

    user = UserFactory.create_ad_user(is_superuser=True, email="test@example.com")

    graphql.force_login(user)

    data = get_create_data(reservation_unit)
    response = graphql(CREATE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors


def test_reservation__create__dont_require_adult_reservee__is_ad_user__internal(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now(require_adult_reservee=False)

    user = UserFactory.create_ad_user(email="test@hel.fi")

    graphql.force_login(user)

    data = get_create_data(reservation_unit)
    response = graphql(CREATE_MUTATION, input_data=data)

    assert response.has_errors is False, response


def test_reservation__create__dont_require_adult_reservee__is_ad_user__not_internal(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now(require_adult_reservee=False)

    user = UserFactory.create_ad_user(email="test@example.com")

    graphql.force_login(user)

    data = get_create_data(reservation_unit)
    response = graphql(CREATE_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == ["AD user is not an internal user."]


def test_reservation__create__dont_require_adult_reservee__is_ad_user__not_internal__is_superuser(
    graphql: GraphQLClient,
) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now(require_adult_reservee=False)

    user = UserFactory.create_ad_user(is_superuser=True, email="test@example.com")

    graphql.force_login(user)

    data = get_create_data(reservation_unit)
    response = graphql(CREATE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors


@patch_method(PindoraService.create_access_code)
def test_reservation__create__access_type__access_code(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now(
        access_types__access_type=AccessType.ACCESS_CODE,
    )

    graphql.login_with_regular_user()

    data = get_create_data(reservation_unit)
    response = graphql(CREATE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation: Reservation = Reservation.objects.get(pk=response.first_query_object["pk"])

    assert reservation.access_type == AccessType.ACCESS_CODE

    assert as_mock(PindoraService.create_access_code).called is True


@patch_method(PindoraService.create_access_code)
def test_reservation__create__access_type__changes_to_access_code_in_the_future(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now(
        access_types__access_type=AccessType.ACCESS_CODE,
        access_types__begin_date=next_hour(plus_days=2),
    )

    graphql.login_with_regular_user()

    data = get_create_data(reservation_unit)
    response = graphql(CREATE_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation: Reservation = Reservation.objects.get(pk=response.first_query_object["pk"])

    assert reservation.access_type == AccessType.UNRESTRICTED

    assert as_mock(PindoraService.create_access_code).call_count == 0


@patch_method(PindoraService.create_access_code, side_effect=PindoraAPIError("Pindora Error"))
def test_reservation__create__access_type__access_code__no_reservation_on_pindora_failure(
    graphql: GraphQLClient,
) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now(
        access_types__access_type=AccessType.ACCESS_CODE,
    )

    graphql.login_with_regular_user()

    data = get_create_data(reservation_unit)
    response = graphql(CREATE_MUTATION, input_data=data)

    assert response.has_errors is True
    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == ["Pindora Error"]

    assert Reservation.objects.exists() is False


@patch_method(PindoraService.create_access_code, side_effect=MissingValueError("Internal details"))
@patch_method(SentryLogger.log_exception)
def test_reservation__create__access_type__access_code__unexpected_error_is_not_shown(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now(
        access_types__access_type=AccessType.ACCESS_CODE,
    )

    graphql.login_with_regular_user()

    data = get_create_data(reservation_unit)
    response = graphql(CREATE_MUTATION, input_data=data)

    assert response.has_errors is True
    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == ["Creating the access code failed."]

    assert as_mock(SentryLogger.log_exception).call_count == 1
    assert Reservation.objects.exists() is False


def test_reservation__create__two_overlapping_reservation_created_at_the_same_time(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create_reservable_now()
    graphql.login_with_regular_user()
    data = get_create_data(reservation_unit)

    ReservationUnitHierarchy.refresh()
    reservation: Reservation | None = None

    def callback(*args: Any, **kwargs: Any) -> QuerySet[Reservation]:
        nonlocal reservation
        reservation = ReservationFactory.create_for_reservation_unit(
            reservation_unit=reservation_unit,
            begins_at=datetime.datetime.fromisoformat(data["beginsAt"]),
            ends_at=datetime.datetime.fromisoformat(data["endsAt"]),
        )
        return Reservation.objects.filter(pk=reservation.pk)

    with patch_method(ReservationActions.overlapping_reservations, side_effect=callback):
        response = graphql(CREATE_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == ["Overlapping reservations were created at the same time."]

    # The other reservation is retained, but might be deleted during its own endpoint
    assert Reservation.objects.get() == reservation
