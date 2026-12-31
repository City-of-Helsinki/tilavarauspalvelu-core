import datetime
from typing import TYPE_CHECKING

import pytest
from freezegun import freeze_time

from tilavarauspalvelu.api.graphql.types.application.serializers import ApplicationSendSerializer
from tilavarauspalvelu.enums import ApplicationFormType, Priority, ReserveeType, Weekday
from tilavarauspalvelu.integrations.email.main import EmailService
from tilavarauspalvelu.models import Application, ApplicationRoundTimeSlot
from tilavarauspalvelu.typing import TimeSlotDB
from utils.date_utils import local_datetime, local_start_of_day, local_time

from tests.factories import (
    ApplicationFactory,
    ApplicationRoundTimeSlotFactory,
    PriceOptionFactory,
    ReservationUnitFactory,
    ReservationUnitOptionFactory,
    SportFactory,
    SuitableTimeRangeFactory,
    UserFactory,
)
from tests.helpers import as_mock, patch_method

from .helpers import SEND_MUTATION

if TYPE_CHECKING:
    from tilavarauspalvelu.models import ApplicationSection, ReservationUnit

    from tests.helpers import GQLResponse, GraphQLClient

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


@patch_method(EmailService.send_seasonal_booking_application_received_email)
def test_application__send__draft(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_application_ready_for_sending()

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is False, response

    application.refresh_from_db()
    assert application.sent_at is not None

    assert as_mock(EmailService.send_seasonal_booking_application_received_email).called is True


@patch_method(EmailService.send_seasonal_booking_application_received_email)
def test_application__send__already_sent__updates_sent_at(graphql: GraphQLClient) -> None:
    first_sent_at = local_datetime() - datetime.timedelta(days=1)
    application = ApplicationFactory.create_application_ready_for_sending(sent_at=first_sent_at)

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is False, response.errors

    application.refresh_from_db()
    assert application.sent_at is not None
    assert application.sent_at > first_sent_at

    assert as_mock(EmailService.send_seasonal_booking_application_received_email).called is True


@patch_method(EmailService.send_seasonal_booking_application_received_email)
def test_application__send__keeps_parallel_change() -> None:
    application = ApplicationFactory.create_application_ready_for_sending()
    updated_at = application.updated_at
    serializer = ApplicationSendSerializer(instance=application, data={"pk": application.pk})
    serializer.is_valid(raise_exception=True)
    Application.objects.filter(pk=application.pk).update(working_memo="Changed")

    serializer.save()

    application.refresh_from_db()
    assert application.sent_at is not None
    assert application.working_memo == "Changed"
    assert application.updated_at > updated_at


def test_application__send__cancelled(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_application_ready_for_sending(cancelled_at=local_datetime())

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is True
    assert response.field_error_messages() == ["Application in status 'CANCELLED' cannot be sent."]


def test_application__send__expired(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_application_ready_for_sending(
        application_round__application_period_begins_at=local_start_of_day() - datetime.timedelta(days=4),
        application_round__application_period_ends_at=local_start_of_day() - datetime.timedelta(days=2),
    )

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is True
    assert response.field_error_messages() == ["Application in status 'EXPIRED' cannot be sent."]


def test_application__send__no_sections(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_application_ready_for_sending(application_sections=[])

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is True
    assert response.field_error_messages() == ["Application requires application sections before it can be sent."]


def test_application__send__no_purpose(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_application_ready_for_sending(application_sections__purpose=None)
    section = application.application_sections.get()

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is True
    assert response.field_error_messages() == [f"Application section {section.pk} must have its purpose set."]


def test_application__send__no_age_group(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_application_ready_for_sending(application_sections__age_group=None)
    section = application.application_sections.get()

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is True
    assert response.field_error_messages() == [f"Application section {section.pk} must have age group set."]


@patch_method(EmailService.send_seasonal_booking_application_received_email)
def test_application__send__sports_form__sport_selected(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_application_ready_for_sending(
        application_round__application_form=ApplicationFormType.SPORTS_FORM,
        application_sections__sport=SportFactory.create(),
    )

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is False, response
    application.refresh_from_db()
    assert application.sent_at is not None


@patch_method(EmailService.send_seasonal_booking_application_received_email)
def test_application__send__sports_form__other_sport_given(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_application_ready_for_sending(
        application_round__application_form=ApplicationFormType.SPORTS_FORM,
        application_sections__sport_other="Kabaddi",
    )

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is False, response
    application.refresh_from_db()
    assert application.sent_at is not None


def test_application__send__sports_form__no_sport(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_application_ready_for_sending(
        application_round__application_form=ApplicationFormType.SPORTS_FORM,
        application_sections__sport_other="  ",
    )
    section = application.application_sections.get()

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is True
    assert response.field_error_messages() == [f"Application section {section.pk} must have its sport set."]
    application.refresh_from_db()
    assert application.sent_at is None


def test_application__send__sports_form__sport_and_other_sport(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_application_ready_for_sending(
        application_round__application_form=ApplicationFormType.SPORTS_FORM,
        application_sections__sport=SportFactory.create(),
        application_sections__sport_other="Kabaddi",
    )
    section = application.application_sections.get()

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is True
    assert response.field_error_messages() == [
        f"Application section {section.pk} cannot have both a sport and an other sport set."
    ]
    application.refresh_from_db()
    assert application.sent_at is None


@patch_method(EmailService.send_seasonal_booking_application_received_email)
def test_application__send__with_offered_price_option(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_application_ready_for_sending()
    price_option = PriceOptionFactory.create_for_application_round(application.application_round)
    application.application_sections.update(price_option=price_option)

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is False, response
    application.refresh_from_db()
    assert application.sent_at is not None


def test_application__send__no_price_option(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_application_ready_for_sending()
    PriceOptionFactory.create_for_application_round(application.application_round)
    section = application.application_sections.get()

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is True
    assert response.field_error_messages() == [f"Application section {section.pk} must have a price option selected."]


def test_application__send__price_option_not_offered(graphql: GraphQLClient) -> None:
    price_option = PriceOptionFactory.create()
    application = ApplicationFactory.create_application_ready_for_sending(
        application_sections__price_option=price_option,
    )
    section = application.application_sections.get()

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is True
    assert response.field_error_messages() == [
        f"Application section {section.pk} has a price option that the application round does not offer."
    ]


def test_application__send__no_suitable_time_ranges(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_application_ready_for_sending(
        application_sections__suitable_time_ranges=[],
    )
    section = application.application_sections.get()

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is True
    assert response.field_error_messages() == [
        f"Application section {section.pk} must have at least one suitable time range selected."
    ]


def test_application__send__no_reservation_unit_options(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_application_ready_for_sending(
        application_sections__reservation_unit_options=[],
    )
    section = application.application_sections.get()

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is True
    assert response.field_error_messages() == [
        f"Application section {section.pk} must have at least one reservation unit option selected."
    ]


def test_application__send__reservation_unit_not_in_application_round(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_application_ready_for_sending()
    section = application.application_sections.get()

    other_reservation_unit = ReservationUnitFactory.create()
    ReservationUnitOptionFactory.create(
        application_section=section,
        reservation_unit=other_reservation_unit,
        preferred_order=2,
    )

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is True
    assert response.field_error_messages() == [
        (
            f"Application section {section.pk} has reservation unit {other_reservation_unit.pk} "
            "that is not in the application round."
        ),
    ]


def test_application__send__section_empty_name(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_application_ready_for_sending(application_sections__name="")
    section = application.application_sections.get()

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is True
    assert response.field_error_messages() == [f"Application section {section.pk} name cannot be empty."]


def test_application__send__section_num_persons_zero(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_application_ready_for_sending(application_sections__num_persons=0)
    section = application.application_sections.get()

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is True
    assert response.field_error_messages() == [f"Application section {section.pk} must be for at least one person."]


def test_application__send__section_suitable_time_range_too_short(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_application_ready_for_sending(
        application_sections__reservation_min_duration=datetime.timedelta(hours=2),
        application_sections__suitable_time_ranges__day_of_the_week=Weekday.MONDAY,
        application_sections__suitable_time_ranges__begin_time=local_time(10, 0),
        application_sections__suitable_time_ranges__end_time=local_time(11, 0),
    )
    section = application.application_sections.get()

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is True
    assert response.field_error_messages() == [
        (
            f"Suitable time ranges for Monday in application section {section.pk} "
            f"do not contain a contiguous time range that is at least as long as the "
            f"requested minimum reservation duration of 2 h."
        )
    ]


def test_application__send__section_suitable_time_range__combined_are_long_enough(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_application_ready_for_sending(
        application_sections__reservation_min_duration=datetime.timedelta(hours=2),
        application_sections__suitable_time_ranges=[],
    )
    section = application.application_sections.get()

    SuitableTimeRangeFactory.create(
        application_section=section,
        priority=Priority.SECONDARY,  # Priority doesn't matter.
        day_of_the_week=Weekday.MONDAY,
        begin_time=local_time(10, 0),
        end_time=local_time(11, 0),
    )
    SuitableTimeRangeFactory.create(
        application_section=section,
        priority=Priority.PRIMARY,  # Priority doesn't matter.
        day_of_the_week=Weekday.MONDAY,
        begin_time=local_time(11, 0),
        end_time=local_time(12, 0),
    )

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is False, response.errors

    application.refresh_from_db()
    assert application.sent_at is not None


@pytest.mark.parametrize("created_in_order", [True, False])
def test_application__send__section_suitable_time_range__combined_end_at_midnight(
    graphql: GraphQLClient, created_in_order: bool
) -> None:
    application = ApplicationFactory.create_application_ready_for_sending(
        application_sections__reservation_min_duration=datetime.timedelta(hours=3),
        application_sections__reservation_max_duration=datetime.timedelta(hours=3),
        application_sections__suitable_time_ranges=[],
    )
    section = application.application_sections.get()

    time_ranges = [(datetime.time(20, 0), datetime.time(22, 0)), (datetime.time(22, 0), datetime.time(0, 0))]
    if not created_in_order:
        time_ranges.reverse()

    for begin_time, end_time in time_ranges:
        SuitableTimeRangeFactory.create(
            application_section=section,
            day_of_the_week=Weekday.MONDAY,
            begin_time=begin_time,
            end_time=end_time,
        )

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is False, response.errors

    application.refresh_from_db()
    assert application.sent_at is not None


def test_application__send__section_suitable_time_range__not_contiguous(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_application_ready_for_sending(
        application_sections__reservation_min_duration=datetime.timedelta(hours=2),
        application_sections__suitable_time_ranges=[],
    )
    section = application.application_sections.get()

    SuitableTimeRangeFactory.create(
        application_section=section,
        day_of_the_week=Weekday.MONDAY,
        begin_time=local_time(10, 0),
        end_time=local_time(11, 0),
    )
    SuitableTimeRangeFactory.create(
        application_section=section,
        day_of_the_week=Weekday.MONDAY,
        begin_time=local_time(12, 0),
        end_time=local_time(13, 0),
    )

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is True
    assert response.field_error_messages() == [
        (
            f"Suitable time ranges for Monday in application section {section.pk} "
            f"do not contain a contiguous time range that is at least as long as the "
            f"requested minimum reservation duration of 2 h."
        )
    ]


def test_application__send__section_suitable_time_range__different_days(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_application_ready_for_sending(
        application_sections__reservation_min_duration=datetime.timedelta(hours=2),
        application_sections__suitable_time_ranges=[],
    )
    section = application.application_sections.get()

    SuitableTimeRangeFactory.create(
        application_section=section,
        day_of_the_week=Weekday.MONDAY,
        begin_time=local_time(10, 0),
        end_time=local_time(11, 0),
    )
    SuitableTimeRangeFactory.create(
        application_section=section,
        day_of_the_week=Weekday.TUESDAY,
        begin_time=local_time(11, 0),
        end_time=local_time(12, 0),
    )

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is True
    assert response.field_error_messages() == [
        (
            f"Suitable time ranges for Monday in application section {section.pk} "
            f"do not contain a contiguous time range that is at least as long as the "
            f"requested minimum reservation duration of 2 h."
        ),
        #
        (
            f"Suitable time ranges for Tuesday in application section {section.pk} "
            f"do not contain a contiguous time range that is at least as long as the "
            f"requested minimum reservation duration of 2 h."
        ),
    ]


def test_application__send__section_suitable_time_range__two_ranges_on_same_day_are_enough(
    graphql: GraphQLClient,
) -> None:
    application = ApplicationFactory.create_application_ready_for_sending(
        application_sections__applied_reservations_per_week=2,
        application_sections__suitable_time_ranges=[],
    )
    section = application.application_sections.get()

    SuitableTimeRangeFactory.create(
        application_section=section,
        day_of_the_week=Weekday.MONDAY,
        begin_time=local_time(8, 0),
        end_time=local_time(9, 0),
    )
    SuitableTimeRangeFactory.create(
        application_section=section,
        day_of_the_week=Weekday.MONDAY,
        begin_time=local_time(18, 0),
        end_time=local_time(19, 0),
    )

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is False, response.errors

    application.refresh_from_db()
    assert application.sent_at is not None


def _set_opening_hours(reservation_unit: ReservationUnit, weekday: Weekday, *times: tuple[str, str]) -> None:
    """Replace the reservation unit's opening hours with the given ones on the weekday, closed on other days."""
    ApplicationRoundTimeSlot.objects.filter(reservation_unit=reservation_unit).delete()
    if times:
        ApplicationRoundTimeSlotFactory.create(
            reservation_unit=reservation_unit,
            weekday=weekday,
            reservable_times=[TimeSlotDB(begin=begin, end=end) for begin, end in times],
        )


def _send_with_monday_range(
    graphql: GraphQLClient, begin_time: datetime.time, end_time: datetime.time, *opening_hours: tuple[str, str]
) -> tuple[Application, ApplicationSection, GQLResponse]:
    application = ApplicationFactory.create_application_ready_for_sending(
        application_sections__suitable_time_ranges__day_of_the_week=Weekday.MONDAY,
        application_sections__suitable_time_ranges__begin_time=begin_time,
        application_sections__suitable_time_ranges__end_time=end_time,
    )
    section = application.application_sections.get()
    option = section.reservation_unit_options.get()
    reservation_unit = option.reservation_unit
    _set_opening_hours(reservation_unit, Weekday.MONDAY, *opening_hours)

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})
    return application, section, response


def test_application__send__section_suitable_time_range__inside_opening_hours(graphql: GraphQLClient) -> None:
    application, _, response = _send_with_monday_range(
        graphql, local_time(10, 0), local_time(11, 0), ("10:00:00", "11:00:00")
    )

    assert response.has_errors is False, response.errors
    application.refresh_from_db()
    assert application.sent_at is not None


def test_application__send__section_suitable_time_range__inside_opening_hours_until_midnight(
    graphql: GraphQLClient,
) -> None:
    application, _, response = _send_with_monday_range(
        graphql, local_time(22, 0), datetime.time(0, 0), ("20:00:00", "00:00:00")
    )

    assert response.has_errors is False, response.errors
    application.refresh_from_db()
    assert application.sent_at is not None


@pytest.mark.parametrize(
    "opening_hours",
    [
        pytest.param([("12:00:00", "18:00:00")], id="outside"),
        pytest.param([("10:30:00", "18:00:00")], id="partly outside"),
        pytest.param([("09:00:00", "10:30:00"), ("11:00:00", "12:00:00")], id="across a closed gap"),
        pytest.param([], id="closed"),
    ],
)
def test_application__send__section_suitable_time_range__outside_opening_hours(
    graphql: GraphQLClient, opening_hours: list[tuple[str, str]]
) -> None:
    application, section, response = _send_with_monday_range(
        graphql, local_time(10, 0), local_time(11, 0), *opening_hours
    )

    assert response.has_errors is True
    assert response.field_error_messages() == [
        (
            f"Suitable time range for Monday 10:00-11:00 in application section {section.pk} "
            f"is outside the opening hours of its reservation units."
        )
    ]
    application.refresh_from_db()
    assert application.sent_at is None


def test_application__send__section_suitable_time_range__opening_hours_of_any_reservation_unit(
    graphql: GraphQLClient,
) -> None:
    application = ApplicationFactory.create_application_ready_for_sending(
        application_sections__suitable_time_ranges__day_of_the_week=Weekday.MONDAY,
        application_sections__suitable_time_ranges__begin_time=local_time(10, 0),
        application_sections__suitable_time_ranges__end_time=local_time(12, 0),
    )
    section = application.application_sections.get()
    first_unit = section.reservation_unit_options.get().reservation_unit
    other_unit = ReservationUnitFactory.create()
    ReservationUnitOptionFactory.create(application_section=section, reservation_unit=other_unit, preferred_order=2)
    application.application_round.reservation_units.add(other_unit)

    # Neither is open for the whole range, but together they are, back to back.
    _set_opening_hours(first_unit, Weekday.MONDAY, ("09:00:00", "11:00:00"))
    _set_opening_hours(other_unit, Weekday.MONDAY, ("11:00:00", "13:00:00"))

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is False, response.errors
    application.refresh_from_db()
    assert application.sent_at is not None


def test_application__send__contact_person_first_name_missing(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_application_ready_for_sending(contact_person_first_name="")

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is True
    assert response.field_error_messages() == ["Application contact person first name missing."]


def test_application__send__contact_person_last_name_missing(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_application_ready_for_sending(contact_person_last_name="")

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is True
    assert response.field_error_messages() == ["Application contact person last name missing."]


def test_application__send__contact_person_email_missing(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_application_ready_for_sending(contact_person_email=None)

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is True
    assert response.field_error_messages() == ["Application contact person email address missing."]


def test_application__send__contact_person_phone_number_missing(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_application_ready_for_sending(contact_person_phone_number="")

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is True
    assert response.field_error_messages() == ["Application contact person phone number missing."]


def test_application__send__billing_address_street_address_missing(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_application_ready_for_sending(billing_street_address="")

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is True
    assert response.field_error_messages() == ["Application billing street address missing."]


def test_application__send__billing_address_post_code_missing(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_application_ready_for_sending(billing_post_code="")

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is True
    assert response.field_error_messages() == ["Application billing post code missing."]


def test_application__send__billing_address_city_missing(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_application_ready_for_sending(billing_city="")

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is True
    assert response.field_error_messages() == ["Application billing city missing."]


@patch_method(EmailService.send_seasonal_booking_application_received_email)
def test_application__send__community_applicant(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_application_ready_for_sending(
        applicant_type=ReserveeType.NONPROFIT,
    )

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is False, response.errors

    application.refresh_from_db()
    assert application.sent_at is not None

    assert as_mock(EmailService.send_seasonal_booking_application_received_email).called is True


def test_application__send__community_applicant__org_name_missing(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_application_ready_for_sending(
        applicant_type=ReserveeType.NONPROFIT,
        organisation_name="",
    )

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is True
    assert response.field_error_messages() == ["Application organisation must have a name."]


def test_application__send__community_applicant__org_core_business_missing(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_application_ready_for_sending(
        applicant_type=ReserveeType.NONPROFIT,
        organisation_core_business="",
    )

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is True
    assert response.field_error_messages() == ["Application organisation must have a core business."]


def test_application__send__community_applicant__missing_municipality(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_application_ready_for_sending(
        applicant_type=ReserveeType.NONPROFIT,
        municipality=None,
    )

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is True
    assert response.field_error_messages() == ["Application municipality is required with organisation."]


def test_application__send__community_applicant__organisation_street_address_missing(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_application_ready_for_sending(
        applicant_type=ReserveeType.NONPROFIT,
        organisation_street_address="",
    )

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is True
    assert response.field_error_messages() == ["Application organisation street address missing."]


def test_application__send__community_applicant__organisation_post_code_missing(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_application_ready_for_sending(
        applicant_type=ReserveeType.NONPROFIT,
        organisation_post_code="",
    )

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is True
    assert response.field_error_messages() == ["Application organisation post code missing."]


def test_application__send__community_applicant__organisation_city_missing(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_application_ready_for_sending(
        applicant_type=ReserveeType.NONPROFIT,
        organisation_city="",
    )

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is True
    assert response.field_error_messages() == ["Application organisation city missing."]


def test_application__send__community_applicant__billing_details_not_given(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_application_ready_for_sending(
        applicant_type=ReserveeType.NONPROFIT,
        billing_street_address="",
        billing_post_code="",
        billing_city="",
    )

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is False, response.errors

    application.refresh_from_db()
    assert application.sent_at is not None


def test_application__send__community_applicant__billing_street_address_missing(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_application_ready_for_sending(
        applicant_type=ReserveeType.NONPROFIT,
        billing_street_address="",
        billing_post_code="54321",
        billing_city="City",
    )

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is True
    assert response.field_error_messages() == ["Application billing street address missing."]


def test_application__send__community_applicant__billing_post_code_missing(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_application_ready_for_sending(
        applicant_type=ReserveeType.NONPROFIT,
        billing_street_address="Billing address",
        billing_post_code="",
        billing_city="City",
    )

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is True
    assert response.field_error_messages() == ["Application billing post code missing."]


def test_application__send__community_applicant__billing_city_missing(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_application_ready_for_sending(
        applicant_type=ReserveeType.NONPROFIT,
        billing_street_address="Billing address",
        billing_post_code="54321",
        billing_city="",
    )

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is True
    assert response.field_error_messages() == ["Application billing city missing."]


@patch_method(EmailService.send_seasonal_booking_application_received_email)
def test_application__send__company_applicant(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_application_ready_for_sending(
        applicant_type=ReserveeType.COMPANY,
    )

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is False, response.errors

    application.refresh_from_db()
    assert application.sent_at is not None

    assert as_mock(EmailService.send_seasonal_booking_application_received_email).called is True


def test_application__send__company_applicant__identifier_missing(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_application_ready_for_sending(
        applicant_type=ReserveeType.COMPANY,
        organisation_identifier="",
    )

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is True
    assert response.field_error_messages() == ["Application organisation must have an identifier."]


@freeze_time("2024-01-01T00:00:00Z")
def test_application__send__user_is_not_adult(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_application_ready_for_sending(
        user__date_of_birth=datetime.date(2020, 1, 1),
    )

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == ["User is not of age"]


def test_application__send__is_ad_user__not_internal_user(graphql: GraphQLClient) -> None:
    user = UserFactory.create_ad_user(
        date_of_birth=local_datetime(2006, 1, 1),
        email="test@example.com",
    )

    application = ApplicationFactory.create_application_ready_for_sending(user=user)

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == ["AD user is not an internal user."]


def test_application__send__is_ad_user__not_internal_user__is_superuser(graphql: GraphQLClient) -> None:
    user = UserFactory.create_ad_user(
        is_superuser=True,
        date_of_birth=local_datetime(2006, 1, 1),
        email="test@example.com",
    )

    application = ApplicationFactory.create_application_ready_for_sending(user=user)

    graphql.login_with_superuser()
    response = graphql(SEND_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is False, response.errors

    application.refresh_from_db()
    assert application.sent_at is not None
