import datetime
from typing import TYPE_CHECKING

import pytest

from tilavarauspalvelu.enums import (
    AccessType,
    MunicipalityChoice,
    ReservationStateChoice,
    ReservationTypeChoice,
    ReservationTypeStaffChoice,
    ReserveeType,
    Weekday,
)
from tilavarauspalvelu.integrations.keyless_entry import PindoraService
from tilavarauspalvelu.integrations.keyless_entry.exceptions import PindoraAPIError
from tilavarauspalvelu.integrations.sentry import SentryLogger
from tilavarauspalvelu.models import Reservation, ReservationSeries, ReservationUnitHierarchy
from utils.date_utils import (
    DEFAULT_TIMEZONE,
    local_combine,
    local_date,
    local_datetime,
    local_end_of_day,
    local_start_of_day,
)

from tests.factories import (
    AgeGroupFactory,
    ReservableTimeSpanFactory,
    ReservationFactory,
    ReservationPurposeFactory,
    ReservationUnitFactory,
    SpaceFactory,
    UserFactory,
)
from tests.helpers import as_mock, patch_method

from .helpers import CREATE_SERIES_MUTATION, get_minimal_series_data

if TYPE_CHECKING:
    from tests.helpers import GraphQLClient

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


def test_reservation_series__create_series(graphql: GraphQLClient) -> None:
    age_group = AgeGroupFactory.create()
    reservation_unit = ReservationUnitFactory.create()
    user = graphql.login_with_superuser()

    data = get_minimal_series_data(reservation_unit, user)
    data["name"] = "foo"
    data["description"] = "bar"
    data["ageGroup"] = age_group.pk

    response = graphql(CREATE_SERIES_MUTATION, input_data=data)

    assert response.has_errors is False

    reservation_series = ReservationSeries.objects.get(pk=response.first_query_object["pk"])
    assert reservation_series.name == "foo"
    assert reservation_series.description == "bar"
    assert reservation_series.weekdays == [Weekday.MONDAY]
    assert reservation_series.begin_date == datetime.date(2024, 1, 1)
    assert reservation_series.end_date == datetime.date(2024, 1, 2)
    assert reservation_series.begin_time == datetime.time(10, 0, 0)
    assert reservation_series.end_time == datetime.time(12, 0, 0)
    assert reservation_series.recurrence_in_days == 7
    assert reservation_series.reservation_unit == reservation_unit
    assert reservation_series.user == user
    assert reservation_series.age_group == age_group

    reservations: list[Reservation] = list(reservation_series.reservations.order_by("begins_at").all())
    assert len(reservations) == 1

    begin = local_datetime(2024, 1, 1, 10, 0, 0)
    end = local_datetime(2024, 1, 1, 12, 0, 0)

    assert reservations[0].begins_at.astimezone(DEFAULT_TIMEZONE) == begin
    assert reservations[0].ends_at.astimezone(DEFAULT_TIMEZONE) == end
    assert reservations[0].type == ReservationTypeChoice.STAFF
    assert reservations[0].user == user
    assert reservations[0].age_group == age_group

    assert reservations[0].reservation_unit == reservation_unit


def test_reservation_series__create_series__times_with_utc_offset(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create()
    user = graphql.login_with_superuser()

    data = get_minimal_series_data(reservation_unit, user, beginTime="10:00:00+05:00", endTime="12:00:00+05:00")
    response = graphql(CREATE_SERIES_MUTATION, input_data=data)

    assert response.has_errors is False, response

    reservation_series = ReservationSeries.objects.get(pk=response.first_query_object["pk"])
    assert reservation_series.begin_time == datetime.time(10)
    assert reservation_series.end_time == datetime.time(12)

    reservation = reservation_series.reservations.get()
    assert reservation.begins_at == local_datetime(2024, 1, 1, 10)
    assert reservation.ends_at == local_datetime(2024, 1, 1, 12)


def test_reservation_series__create_series__reservation_details(graphql: GraphQLClient) -> None:
    age_group = AgeGroupFactory.create()
    purpose = ReservationPurposeFactory.create()
    reservation_unit = ReservationUnitFactory.create()
    user = graphql.login_with_superuser()

    data = get_minimal_series_data(reservation_unit, user)
    data["ageGroup"] = age_group.pk
    data["reservationDetails"]["name"] = "foo"
    data["reservationDetails"]["description"] = "bar"
    data["reservationDetails"]["numPersons"] = 12
    data["reservationDetails"]["state"] = ReservationStateChoice.CONFIRMED.upper()
    data["reservationDetails"]["type"] = ReservationTypeChoice.BEHALF.upper()
    data["reservationDetails"]["workingMemo"] = "memo"
    data["reservationDetails"]["bufferTimeBefore"] = 15 * 60  # 15 mins
    data["reservationDetails"]["bufferTimeAfter"] = 30 * 60  # 30 mins
    data["reservationDetails"]["handledAt"] = local_datetime(2023, 1, 1).isoformat(timespec="seconds")
    data["reservationDetails"]["confirmedAt"] = local_datetime(2023, 1, 2).isoformat(timespec="seconds")
    data["reservationDetails"]["applyingForFreeOfCharge"] = True
    data["reservationDetails"]["freeOfChargeReason"] = "reason"
    data["reservationDetails"]["reserveeIdentifier"] = "id"
    data["reservationDetails"]["reserveeFirstName"] = "User"
    data["reservationDetails"]["reserveeLastName"] = "Admin"
    data["reservationDetails"]["reserveeEmail"] = "user@admin.com"
    data["reservationDetails"]["reserveePhone"] = "0123456789"
    data["reservationDetails"]["reserveeOrganisationName"] = "org"
    data["reservationDetails"]["reserveeAddressZip"] = "cip"
    data["reservationDetails"]["reserveeType"] = ReserveeType.COMPANY.value
    data["reservationDetails"]["purpose"] = purpose.pk
    data["reservationDetails"]["municipality"] = MunicipalityChoice.HELSINKI.value

    response = graphql(CREATE_SERIES_MUTATION, input_data=data)

    assert response.has_errors is False

    reservation_series = ReservationSeries.objects.get(pk=response.first_query_object["pk"])
    reservations: list[Reservation] = list(reservation_series.reservations.order_by("begins_at").all())
    assert len(reservations) == 1

    begin = local_datetime(2024, 1, 1, 10, 0, 0)
    end = local_datetime(2024, 1, 1, 12, 0, 0)

    assert reservations[0].name == "foo"
    assert reservations[0].description == "bar"
    assert reservations[0].num_persons == 12
    assert reservations[0].state == ReservationStateChoice.CONFIRMED
    assert reservations[0].type == ReservationTypeChoice.BEHALF
    assert reservations[0].working_memo == "memo"
    assert reservations[0].begins_at.astimezone(DEFAULT_TIMEZONE) == begin
    assert reservations[0].ends_at.astimezone(DEFAULT_TIMEZONE) == end
    assert reservations[0].buffer_time_before == datetime.timedelta(minutes=15)
    assert reservations[0].buffer_time_after == datetime.timedelta(minutes=30)
    assert reservations[0].handled_at == local_datetime(2023, 1, 1)
    assert reservations[0].confirmed_at == local_datetime(2023, 1, 2)
    assert reservations[0].applying_for_free_of_charge is True
    assert reservations[0].free_of_charge_reason == "reason"
    assert reservations[0].reservee_identifier == "id"
    assert reservations[0].reservee_first_name == "User"
    assert reservations[0].reservee_last_name == "Admin"
    assert reservations[0].reservee_email == "user@admin.com"
    assert reservations[0].reservee_phone == "0123456789"
    assert reservations[0].reservee_organisation_name == "org"
    assert reservations[0].reservee_address_zip == "cip"
    assert reservations[0].reservee_type == ReserveeType.COMPANY
    assert reservations[0].purpose == purpose
    assert reservations[0].municipality == MunicipalityChoice.HELSINKI
    assert reservations[0].user == user
    assert reservations[0].age_group == age_group
    assert reservations[0].reservation_unit == reservation_unit


def test_reservation_series__create_series__multiple_recurrences(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create()
    user = graphql.login_with_superuser()

    end_date = datetime.date(2024, 1, 15).isoformat()
    data = get_minimal_series_data(reservation_unit, user, endDate=end_date)
    response = graphql(CREATE_SERIES_MUTATION, input_data=data)

    assert response.has_errors is False

    reservation_series = ReservationSeries.objects.get(pk=response.first_query_object["pk"])

    assert reservation_series.begin_date == datetime.date(2024, 1, 1)
    assert reservation_series.end_date == datetime.date(2024, 1, 15)

    reservations = list(reservation_series.reservations.order_by("begins_at").all())
    assert len(reservations) == 3

    begin = local_datetime(2024, 1, 1, 10, 0, 0)
    end = local_datetime(2024, 1, 1, 12, 0, 0)

    assert reservations[0].begins_at.astimezone(DEFAULT_TIMEZONE) == begin
    assert reservations[0].ends_at.astimezone(DEFAULT_TIMEZONE) == end

    begin = local_datetime(2024, 1, 8, 10, 0, 0)
    end = local_datetime(2024, 1, 8, 12, 0, 0)

    assert reservations[1].begins_at.astimezone(DEFAULT_TIMEZONE) == begin
    assert reservations[1].ends_at.astimezone(DEFAULT_TIMEZONE) == end

    begin = local_datetime(2024, 1, 15, 10, 0, 0)
    end = local_datetime(2024, 1, 15, 12, 0, 0)

    assert reservations[2].begins_at.astimezone(DEFAULT_TIMEZONE) == begin
    assert reservations[2].ends_at.astimezone(DEFAULT_TIMEZONE) == end


def test_reservation_series__create_series__multiple_weekdays(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create()
    user = graphql.login_with_superuser()

    end_date = datetime.date(2024, 1, 7).isoformat()
    weekdays = [Weekday.MONDAY.value, Weekday.WEDNESDAY.value, Weekday.FRIDAY.value]
    data = get_minimal_series_data(reservation_unit, user, endDate=end_date, weekdays=weekdays)
    response = graphql(CREATE_SERIES_MUTATION, input_data=data)

    assert response.has_errors is False

    reservation_series = ReservationSeries.objects.get(pk=response.first_query_object["pk"])

    assert reservation_series.begin_date == datetime.date(2024, 1, 1)
    assert reservation_series.end_date == datetime.date(2024, 1, 7)

    reservations = list(reservation_series.reservations.order_by("begins_at").all())
    assert len(reservations) == 3

    begin = local_datetime(2024, 1, 1, 10, 0, 0)
    end = local_datetime(2024, 1, 1, 12, 0, 0)

    assert reservations[0].begins_at.astimezone(DEFAULT_TIMEZONE) == begin
    assert reservations[0].ends_at.astimezone(DEFAULT_TIMEZONE) == end

    begin = local_datetime(2024, 1, 3, 10, 0, 0)
    end = local_datetime(2024, 1, 3, 12, 0, 0)

    assert reservations[1].begins_at.astimezone(DEFAULT_TIMEZONE) == begin
    assert reservations[1].ends_at.astimezone(DEFAULT_TIMEZONE) == end

    begin = local_datetime(2024, 1, 5, 10, 0, 0)
    end = local_datetime(2024, 1, 5, 12, 0, 0)

    assert reservations[2].begins_at.astimezone(DEFAULT_TIMEZONE) == begin
    assert reservations[2].ends_at.astimezone(DEFAULT_TIMEZONE) == end


@pytest.mark.parametrize("reservation_type", ReservationTypeStaffChoice.values)
def test_reservation_series__create_series__reservation_type(graphql: GraphQLClient, reservation_type: str) -> None:
    reservation_unit = ReservationUnitFactory.create()
    user = graphql.login_with_superuser()

    data = get_minimal_series_data(reservation_unit, user)
    data["reservationDetails"]["type"] = reservation_type.upper()
    response = graphql(CREATE_SERIES_MUTATION, input_data=data)

    assert response.has_errors is False

    reservation_series = ReservationSeries.objects.get(pk=response.first_query_object["pk"])
    reservations = list(reservation_series.reservations.order_by("begins_at").all())
    assert len(reservations) == 1

    assert reservations[0].type == reservation_type


def test_reservation_series__create_series__reservation_type__cant_create_normal_reservation(
    graphql: GraphQLClient,
) -> None:
    reservation_unit = ReservationUnitFactory.create()
    user = graphql.login_with_superuser()

    data = get_minimal_series_data(reservation_unit, user)
    data["reservationDetails"]["type"] = ReservationTypeChoice.NORMAL.value
    response = graphql(CREATE_SERIES_MUTATION, input_data=data)

    assert response.has_schema_errors is True


def test_reservation_series__create_series__different_reservation_user(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create()
    admin = graphql.login_with_superuser()
    user = UserFactory.create()

    data = get_minimal_series_data(reservation_unit, user)
    response = graphql(CREATE_SERIES_MUTATION, input_data=data)

    assert response.has_errors is False

    reservation_series = ReservationSeries.objects.get(pk=response.first_query_object["pk"])

    assert reservation_series.user == admin

    reservations = list(reservation_series.reservations.order_by("begins_at").all())
    assert len(reservations) == 1

    assert reservations[0].user == user


def test_reservation_series__create_series__skip_dates(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create()
    user = graphql.login_with_superuser()

    end_date = datetime.date(2024, 1, 15).isoformat()
    skip = [datetime.date(2024, 1, 8).isoformat()]
    data = get_minimal_series_data(reservation_unit, user, endDate=end_date, skipDates=skip)
    response = graphql(CREATE_SERIES_MUTATION, input_data=data)

    assert response.has_errors is False

    reservation_series = ReservationSeries.objects.get(pk=response.first_query_object["pk"])

    assert reservation_series.begin_date == datetime.date(2024, 1, 1)
    assert reservation_series.end_date == datetime.date(2024, 1, 15)

    reservations = list(reservation_series.reservations.order_by("begins_at").all())
    assert len(reservations) == 2

    begin = local_datetime(2024, 1, 1, 10, 0, 0)
    end = local_datetime(2024, 1, 1, 12, 0, 0)

    assert reservations[0].begins_at.astimezone(DEFAULT_TIMEZONE) == begin
    assert reservations[0].ends_at.astimezone(DEFAULT_TIMEZONE) == end

    begin = local_datetime(2024, 1, 15, 10, 0, 0)
    end = local_datetime(2024, 1, 15, 12, 0, 0)

    assert reservations[1].begins_at.astimezone(DEFAULT_TIMEZONE) == begin
    assert reservations[1].ends_at.astimezone(DEFAULT_TIMEZONE) == end


def test_reservation_series__create_series__daylight_savings(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create()
    user = graphql.login_with_superuser()

    # Daylight savings is on March 31
    begin = datetime.date(2024, 3, 25).isoformat()  # Mon
    end = datetime.date(2024, 4, 1).isoformat()  # Mon
    data = get_minimal_series_data(reservation_unit, user, beginDate=begin, endDate=end)
    response = graphql(CREATE_SERIES_MUTATION, input_data=data)

    assert response.has_errors is False

    reservation_series = ReservationSeries.objects.get(pk=response.first_query_object["pk"])

    assert reservation_series.begin_date == datetime.date(2024, 3, 25)
    assert reservation_series.end_date == datetime.date(2024, 4, 1)

    reservations = list(reservation_series.reservations.order_by("begins_at").all())
    assert len(reservations) == 2

    begin_1 = local_datetime(2024, 3, 25, 10, 0, 0)
    end_1 = local_datetime(2024, 3, 25, 12, 0, 0)

    assert reservations[0].begins_at.astimezone(DEFAULT_TIMEZONE) == begin_1
    assert reservations[0].ends_at.astimezone(DEFAULT_TIMEZONE) == end_1

    begin_2 = local_datetime(2024, 4, 1, 10, 0, 0)
    end_2 = local_datetime(2024, 4, 1, 12, 0, 0)

    assert reservations[1].begins_at.astimezone(DEFAULT_TIMEZONE) == begin_2
    assert reservations[1].ends_at.astimezone(DEFAULT_TIMEZONE) == end_2

    # Double check that we did indeed cross the daylight savings time
    assert begin_1.utcoffset() != begin_2.utcoffset()


# The clocks move from 03:00 to 04:00 on 2026-03-29, so a time between them does not exist on that day.
@pytest.mark.parametrize(
    ("begin_time", "end_time", "expected_begin", "expected_end"),
    [
        ("03:00:00", "04:00:00", "2026-03-29T04:00:00+03:00", "2026-03-29T04:00:00+03:00"),
        ("03:30:00", "04:00:00", "2026-03-29T04:30:00+03:00", "2026-03-29T04:00:00+03:00"),
        ("03:00:00", "03:30:00", "2026-03-29T04:00:00+03:00", "2026-03-29T04:30:00+03:00"),
        ("03:00:00", "05:00:00", "2026-03-29T04:00:00+03:00", "2026-03-29T05:00:00+03:00"),
        ("03:30:00", "05:00:00", "2026-03-29T04:30:00+03:00", "2026-03-29T05:00:00+03:00"),
        ("02:00:00", "03:30:00", "2026-03-29T02:00:00+02:00", "2026-03-29T04:30:00+03:00"),
    ],
)
def test_reservation_series__create_series__times_in_the_spring_gap(
    graphql: GraphQLClient, begin_time: str, end_time: str, expected_begin: str, expected_end: str
) -> None:
    reservation_unit = ReservationUnitFactory.create()
    user = graphql.login_with_superuser()

    data = get_minimal_series_data(
        reservation_unit,
        user,
        weekdays=[Weekday.SUNDAY.value],
        beginDate="2026-03-22",
        endDate="2026-03-29",
        beginTime=begin_time,
        endTime=end_time,
    )
    response = graphql(CREATE_SERIES_MUTATION, input_data=data)

    assert response.error_message() == "Not all reservations can be made due to falling outside reservable times."
    assert response.errors[0]["extensions"]["not_reservable"] == [
        {
            "begin": expected_begin,
            "end": expected_end,
        },
    ]

    assert ReservationSeries.objects.count() == 0
    assert Reservation.objects.count() == 0


# The clocks move from 03:00 to 04:00 on 2026-03-29.
@pytest.mark.parametrize(
    ("end_time", "expected_end"),
    [
        ("03:00:00", datetime.datetime(2026, 3, 29, 1, 0, tzinfo=datetime.UTC)),
        ("04:00:00", datetime.datetime(2026, 3, 29, 1, 0, tzinfo=datetime.UTC)),
        ("05:00:00", datetime.datetime(2026, 3, 29, 2, 0, tzinfo=datetime.UTC)),
    ],
)
def test_reservation_series__create_series__times_around_the_spring_gap(
    graphql: GraphQLClient, end_time: str, expected_end: datetime.datetime
) -> None:
    reservation_unit = ReservationUnitFactory.create()
    user = graphql.login_with_superuser()

    data = get_minimal_series_data(
        reservation_unit,
        user,
        weekdays=[Weekday.SUNDAY.value],
        beginDate="2026-03-29",
        endDate="2026-03-29",
        beginTime="02:00:00",
        endTime=end_time,
    )
    response = graphql(CREATE_SERIES_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation = Reservation.objects.get()
    assert reservation.begins_at == datetime.datetime(2026, 3, 29, 0, 0, tzinfo=datetime.UTC)
    assert reservation.ends_at == expected_end


def test_reservation_series__create_series__times_in_the_spring_gap__skip_date(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create()
    user = graphql.login_with_superuser()

    data = get_minimal_series_data(
        reservation_unit,
        user,
        weekdays=[Weekday.SUNDAY.value],
        beginDate="2026-03-22",
        endDate="2026-03-29",
        beginTime="03:00:00",
        endTime="04:00:00",
        skipDates=["2026-03-29"],
    )
    response = graphql(CREATE_SERIES_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation = Reservation.objects.get()
    assert reservation.begins_at == local_datetime(2026, 3, 22, 3)
    assert reservation.ends_at == local_datetime(2026, 3, 22, 4)


@pytest.mark.parametrize(
    "missing",
    [
        "weekdays",
        "beginDate",
        "endDate",
        "beginTime",
        "endTime",
        "recurrenceInDays",
        "reservationDetails",
    ],
)
def test_reservation_series__create_series__missing_arguments(graphql: GraphQLClient, missing: str) -> None:
    reservation_unit = ReservationUnitFactory.create()
    user = graphql.login_with_superuser()

    data = get_minimal_series_data(reservation_unit, user)
    data.pop(missing)
    response = graphql(CREATE_SERIES_MUTATION, input_data=data)

    assert response.has_schema_errors is True


def test_reservation_series__create_series__check_opening_hours__missing_hours(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create()
    user = graphql.login_with_superuser()

    data = get_minimal_series_data(reservation_unit, user, checkOpeningHours=True)
    response = graphql(CREATE_SERIES_MUTATION, input_data=data)

    assert response.has_errors is True
    assert response.error_message() == "Not all reservations can be made due to falling outside reservable times."
    assert response.errors[0]["extensions"]["not_reservable"] == [
        {
            "begin": "2024-01-01T10:00:00+02:00",
            "end": "2024-01-01T12:00:00+02:00",
        },
    ]

    # Assure that the series was not created, and no reservations either
    assert ReservationSeries.objects.count() == 0
    assert Reservation.objects.count() == 0


def test_reservation_series__create_series__check_opening_hours__no_missing_hours(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create(origin_hauki_resource__id="987")

    begin = datetime.date(2024, 1, 1)
    end = datetime.date(2024, 1, 8)

    ReservableTimeSpanFactory.create(
        resource=reservation_unit.origin_hauki_resource,
        start_datetime=local_start_of_day(begin),
        end_datetime=local_end_of_day(end),
    )

    user = graphql.login_with_superuser()

    data = get_minimal_series_data(
        reservation_unit,
        user,
        checkOpeningHours=True,
        beginDate=begin.isoformat(),
        endDate=end.isoformat(),
    )
    response = graphql(CREATE_SERIES_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation_series = ReservationSeries.objects.get(pk=response.first_query_object["pk"])
    assert reservation_series.begin_date == datetime.date(2024, 1, 1)
    assert reservation_series.end_date == datetime.date(2024, 1, 8)

    reservations = list(reservation_series.reservations.order_by("begins_at").all())
    assert len(reservations) == 2

    begin = local_datetime(2024, 1, 1, 10, 0, 0)
    end = local_datetime(2024, 1, 1, 12, 0, 0)

    assert reservations[0].begins_at.astimezone(DEFAULT_TIMEZONE) == begin
    assert reservations[0].ends_at.astimezone(DEFAULT_TIMEZONE) == end

    begin = local_datetime(2024, 1, 8, 10, 0, 0)
    end = local_datetime(2024, 1, 8, 12, 0, 0)

    assert reservations[1].begins_at.astimezone(DEFAULT_TIMEZONE) == begin
    assert reservations[1].ends_at.astimezone(DEFAULT_TIMEZONE) == end


def test_reservation_series__create_series__check_opening_hours__partially_missing_hours(
    graphql: GraphQLClient,
) -> None:
    reservation_unit = ReservationUnitFactory.create(origin_hauki_resource__id="987")

    begin = datetime.date(2024, 1, 1)
    end = datetime.date(2024, 1, 8)

    ReservableTimeSpanFactory.create(
        resource=reservation_unit.origin_hauki_resource,
        start_datetime=local_start_of_day(begin),
        end_datetime=local_end_of_day(begin),
    )

    user = graphql.login_with_superuser()

    data = get_minimal_series_data(
        reservation_unit,
        user,
        checkOpeningHours=True,
        beginDate=begin.isoformat(),
        endDate=end.isoformat(),
    )
    response = graphql(CREATE_SERIES_MUTATION, input_data=data)

    assert response.has_errors is True
    assert response.error_message() == "Not all reservations can be made due to falling outside reservable times."
    assert response.errors[0]["extensions"]["not_reservable"] == [
        {
            "begin": "2024-01-08T10:00:00+02:00",
            "end": "2024-01-08T12:00:00+02:00",
        },
    ]

    # Assure that the series was not created, and no reservations either
    assert ReservationSeries.objects.count() == 0
    assert Reservation.objects.count() == 0


def test_reservation_series__create_series__check_opening_hours__skip_dates_where_missing_hours(
    graphql: GraphQLClient,
) -> None:
    reservation_unit = ReservationUnitFactory.create(origin_hauki_resource__id="987")

    begin = datetime.date(2024, 1, 1)
    end = datetime.date(2024, 1, 8)

    ReservableTimeSpanFactory.create(
        resource=reservation_unit.origin_hauki_resource,
        start_datetime=local_start_of_day(begin),
        end_datetime=local_end_of_day(begin),
    )

    user = graphql.login_with_superuser()

    data = get_minimal_series_data(
        reservation_unit,
        user,
        checkOpeningHours=True,
        beginDate=begin.isoformat(),
        endDate=end.isoformat(),
        skipDates=[end.isoformat()],
    )
    response = graphql(CREATE_SERIES_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation_series = ReservationSeries.objects.get(pk=response.first_query_object["pk"])
    assert reservation_series.begin_date == datetime.date(2024, 1, 1)
    assert reservation_series.end_date == datetime.date(2024, 1, 8)

    reservations = list(reservation_series.reservations.order_by("begins_at").all())
    assert len(reservations) == 1

    begin = local_datetime(2024, 1, 1, 10, 0, 0)
    end = local_datetime(2024, 1, 1, 12, 0, 0)

    assert reservations[0].begins_at.astimezone(DEFAULT_TIMEZONE) == begin
    assert reservations[0].ends_at.astimezone(DEFAULT_TIMEZONE) == end


def test_reservation_series__create_series__end_time_before_begin_time__different_days(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create()
    user = graphql.login_with_superuser()

    data = get_minimal_series_data(
        reservation_unit,
        user,
        beginDate=datetime.date(2024, 1, 1).isoformat(),
        endDate=datetime.date(2024, 1, 31).isoformat(),
        beginTime=datetime.time(22).isoformat(),
        endTime=datetime.time(2).isoformat(),
    )
    response = graphql(CREATE_SERIES_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == ["Begin time cannot be after end time."]

    assert ReservationSeries.objects.count() == 0


def test_reservation_series__create_series__overlapping_reservations(graphql: GraphQLClient) -> None:
    space = SpaceFactory.create()
    reservation_unit = ReservationUnitFactory.create(spaces=[space])

    ReservationUnitHierarchy.refresh()

    user = graphql.login_with_superuser()
    next_year = local_date().year + 1

    start = datetime.date(next_year, 1, 1)
    end = datetime.date(next_year, 1, 8)
    reservation_begin = local_combine(end, datetime.time(10))
    reservation_end = local_combine(end, datetime.time(12))

    ReservationFactory.create(
        reservation_unit=reservation_unit,
        begins_at=reservation_begin,
        ends_at=reservation_end,
        state=ReservationStateChoice.CONFIRMED,
    )

    data = get_minimal_series_data(
        reservation_unit,
        user,
        weekdays=[Weekday.from_week_day(start.weekday())],
        beginDate=start.isoformat(),
        endDate=end.isoformat(),
    )
    response = graphql(CREATE_SERIES_MUTATION, input_data=data)

    assert response.has_errors is True
    assert response.error_message() == "Not all reservations can be made due to overlapping reservations."
    assert response.errors[0]["extensions"]["overlapping"] == [
        {
            "begin": f"{next_year}-01-08T10:00:00+02:00",
            "end": f"{next_year}-01-08T12:00:00+02:00",
        },
    ]

    # Assure that the series was not created, and no reservations either
    assert ReservationSeries.objects.count() == 0
    assert Reservation.objects.count() == 1  # The overlapping reservation still exists


def test_reservation_series__create_series__overlapping_reservations__ends_at_midnight(graphql: GraphQLClient) -> None:
    space = SpaceFactory.create()
    reservation_unit = ReservationUnitFactory.create(spaces=[space])

    ReservationUnitHierarchy.refresh()

    user = graphql.login_with_superuser()
    next_year = local_date().year + 1

    start = datetime.date(next_year, 1, 1)
    end = datetime.date(next_year, 1, 8)
    reservation_begin = local_combine(end, datetime.time(21))
    reservation_end = local_combine(end, datetime.time(22))

    ReservationFactory.create(
        reservation_unit=reservation_unit,
        begins_at=reservation_begin,
        ends_at=reservation_end,
        state=ReservationStateChoice.CONFIRMED,
    )

    data = get_minimal_series_data(
        reservation_unit,
        user,
        weekdays=[Weekday.from_week_day(start.weekday())],
        beginDate=start.isoformat(),
        endDate=end.isoformat(),
        beginTime=datetime.time(20).isoformat(),
        endTime=datetime.time(0).isoformat(),
    )
    response = graphql(CREATE_SERIES_MUTATION, input_data=data)

    assert response.has_errors is True
    assert response.error_message() == "Not all reservations can be made due to overlapping reservations."
    assert response.errors[0]["extensions"]["overlapping"] == [
        {
            "begin": f"{next_year}-01-08T20:00:00+02:00",
            "end": f"{next_year}-01-09T00:00:00+02:00",
        },
    ]

    assert ReservationSeries.objects.count() == 0


def test_reservation_series__create_series__block_whole_day(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create(reservation_block_whole_day=True)
    user = graphql.login_with_superuser()

    data = get_minimal_series_data(reservation_unit, user)
    response = graphql(CREATE_SERIES_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation_series = ReservationSeries.objects.get(pk=response.first_query_object["pk"])
    reservations = list(reservation_series.reservations.order_by("begins_at").all())
    assert len(reservations) == 1

    assert reservations[0].begins_at == local_datetime(2024, 1, 1, 10, 0, 0)
    assert reservations[0].ends_at == local_datetime(2024, 1, 1, 12, 0, 0)

    assert reservations[0].buffer_time_before == datetime.timedelta(hours=10)
    assert reservations[0].buffer_time_after == datetime.timedelta(hours=12)


def test_reservation_series__create_series__block_whole_day__over_daylight_saving_time_change(
    graphql: GraphQLClient,
) -> None:
    reservation_unit = ReservationUnitFactory.create(reservation_block_whole_day=True)
    user = graphql.login_with_superuser()

    # The clocks move from 03:00 to 04:00 on the night of 2026-03-29, so that day has 23 hours.
    data = get_minimal_series_data(
        reservation_unit,
        user,
        weekdays=[Weekday.SUNDAY.value],
        beginDate=datetime.date(2026, 3, 22).isoformat(),
        endDate=datetime.date(2026, 3, 29).isoformat(),
    )
    response = graphql(CREATE_SERIES_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    reservation_series = ReservationSeries.objects.get(pk=response.first_query_object["pk"])
    reservations = list(reservation_series.reservations.order_by("begins_at").all())
    assert len(reservations) == 2

    assert reservations[0].buffer_time_before == datetime.timedelta(hours=10)
    assert reservations[0].buffer_time_after == datetime.timedelta(hours=12)

    assert reservations[1].buffer_time_before == datetime.timedelta(hours=9)
    assert reservations[1].buffer_time_after == datetime.timedelta(hours=12)


@patch_method(PindoraService.create_access_code)
def test_reservation_series__create_series__access_type_access_code(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create(access_types__access_type=AccessType.ACCESS_CODE)
    user = graphql.login_with_superuser()

    data = get_minimal_series_data(reservation_unit, user)
    data["reservationDetails"]["state"] = ReservationStateChoice.CONFIRMED.value

    response = graphql(CREATE_SERIES_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    assert as_mock(PindoraService.create_access_code).called is True

    pk = response.first_query_object["pk"]
    reservations: list[Reservation] = list(Reservation.objects.filter(reservation_series=pk))
    assert len(reservations) == 1


@patch_method(PindoraService.create_access_code)
def test_reservation_series__create_series__access_type_access_code__only_some_reservations(
    graphql: GraphQLClient,
) -> None:
    reservation_unit = ReservationUnitFactory.create(
        access_types__access_type=AccessType.ACCESS_CODE,
        access_types__begin_date=datetime.date(2024, 1, 5),
    )
    user = graphql.login_with_superuser()

    data = get_minimal_series_data(reservation_unit, user)
    data["endDate"] = datetime.date(2024, 1, 8).isoformat()
    data["reservationDetails"]["state"] = ReservationStateChoice.CONFIRMED.value

    response = graphql(CREATE_SERIES_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    assert as_mock(PindoraService.create_access_code).called is True

    pk = response.first_query_object["pk"]
    reservations: list[Reservation] = list(Reservation.objects.order_by("begins_at").filter(reservation_series=pk))
    assert len(reservations) == 2

    assert reservations[0].access_type == AccessType.UNRESTRICTED
    assert reservations[1].access_type == AccessType.ACCESS_CODE


@patch_method(PindoraService.create_access_code, side_effect=PindoraAPIError("Pindora Error"))
@patch_method(SentryLogger.log_exception)
def test_reservation_series__create_series__access_type_access_code__pindora_call_fails(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create(access_types__access_type=AccessType.ACCESS_CODE)
    user = graphql.login_with_superuser()

    data = get_minimal_series_data(reservation_unit, user)
    data["reservationDetails"]["state"] = ReservationStateChoice.CONFIRMED.value

    response = graphql(CREATE_SERIES_MUTATION, input_data=data)

    # Mutation didn't fail even if Pindora call failed.
    # Access codes will be created later in a background task.
    assert response.has_errors is False, response.errors

    assert as_mock(PindoraService.create_access_code).called is True

    assert as_mock(SentryLogger.log_exception).called is True

    reservation_series = ReservationSeries.objects.get()

    reservations: list[Reservation] = list(reservation_series.reservations.all())
    assert len(reservations) == 1

    assert reservations[0].access_type == AccessType.ACCESS_CODE
    assert reservations[0].access_code_generated_at is None
    assert reservations[0].access_code_is_active is False


def test_reservation_series__create_series__weekdays_that_never_occur(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create()
    user = graphql.login_with_superuser()

    weekdays = [Weekday.MONDAY.value, Weekday.WEDNESDAY.value]

    data = get_minimal_series_data(reservation_unit, user, weekdays=weekdays)

    response = graphql(CREATE_SERIES_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    series = ReservationSeries.objects.get(pk=response.first_query_object["pk"])
    reservations: list[Reservation] = list(series.reservations.all())

    assert len(reservations) == 1
    assert reservations[0].begins_at.date() == local_date(2024, 1, 1)
