import datetime
import math
import random
import uuid
from typing import TYPE_CHECKING

from django.test import override_settings  # noqa: TID251  # The command is not a test, so it has no settings fixture.

from tilavarauspalvelu.enums import (
    ApplicationFormType,
    ApplicationSubscriptionStatus,
    Language,
    Priority,
    ReservationKind,
    ReserveeType,
    TermsOfUseTypeChoices,
    Weekday,
)
from tilavarauspalvelu.models import (
    AllocatedTimeSlot,
    Application,
    ApplicationRoundTimeSlot,
    ApplicationSection,
    ParticipantGender,
    ReservationUnit,
    ReservationUnitOption,
    Sport,
    SuitableTimeRange,
    TermsOfUse,
    User,
)
from tilavarauspalvelu.services.pricing.application_round_options import application_round_price_options
from tilavarauspalvelu.services.pricing.application_round_payments import find_paid_reservation_unit_pks
from tilavarauspalvelu.typing import TimeSlotDB
from utils.date_utils import DEFAULT_TIMEZONE, get_time_range, local_add_days, local_date, local_date_of, local_datetime

from tests.factories import (
    AllocatedTimeSlotFactory,
    ApplicationFactory,
    ApplicationRoundTimeSlotFactory,
    ApplicationSectionFactory,
    ApplicationSubscriptionFactory,
    ReservationUnitOptionFactory,
)
from tests.factories.application import ApplicationBuilder
from tests.factories.application_round import ApplicationRoundBuilder
from tests.factories.application_section import ApplicationSectionBuilder
from tests.factories.reservation_unit_option import ReservationUnitOptionBuilder
from tests.factories.suitable_time_range import SuitableTimeRangeBuilder

from .utils import (
    AllocationInfo,
    AllocationTime,
    ApplicantTypeInfo,
    ApplicationRoundData,
    CreatedApplicationInfo,
    CreatedSectionInfo,
    OptionInfo,
    SectionInfo,
    SuitableTimeInfo,
    get_combinations,
    random_subset,
    weighted_choice,
    with_logs,
)

if TYPE_CHECKING:
    from collections.abc import Generator

    from tilavarauspalvelu.models import AgeGroup, ApplicationRound, PriceOption, ReservationPurpose


@with_logs
def _create_application_rounds(
    reservation_purposes: list[ReservationPurpose],
    age_groups: list[AgeGroup],
) -> None:
    # --- Setup ----------------------------------------------------------------------------------------------------

    terms_of_use = TermsOfUse.objects.filter(terms_type=TermsOfUseTypeChoices.RECURRING).first()
    assert terms_of_use is not None, "No recurring terms of use available for creating application rounds."
    users = list(User.objects.all())

    reservation_units: list[ReservationUnit] = list(
        ReservationUnit.objects.filter(
            is_archived=False,
            spaces__isnull=False,
            origin_hauki_resource__isnull=False,
            reservation_kind__in={ReservationKind.SEASON, ReservationKind.DIRECT_AND_SEASON},
            reservations__isnull=True,
        ).order_by("pk")
    )

    # A round cannot have both paid and free reservation units, so the paid ones get a round of their own.
    today = local_date()
    paid_reservation_unit_pks = find_paid_reservation_unit_pks(
        reservation_unit_pks=[reservation_unit.pk for reservation_unit in reservation_units],
        period_begin=today,
        period_end=today + datetime.timedelta(days=365),
    )
    paid_reservation_units = [
        reservation_unit for reservation_unit in reservation_units if reservation_unit.pk in paid_reservation_unit_pks
    ]
    free_reservation_units = [
        reservation_unit
        for reservation_unit in reservation_units
        if reservation_unit.pk not in paid_reservation_unit_pks
    ]
    assert paid_reservation_units, "No paid reservation units available for creating a paid application round."

    # The sports rounds have reservation units of their own, because their pricing group has price options.
    # The other rounds use reservation units without price options.
    half = len(free_reservation_units) // 2
    sports_reservation_units = free_reservation_units[:half]
    other_reservation_units = free_reservation_units[half:]
    assert sports_reservation_units, "Not enough reservation units available for creating application rounds."

    # --- Create application rounds --------------------------------------------------------------------------------

    _create_handled_application_rounds(
        terms_of_use,
        other_reservation_units,
        reservation_purposes,
        age_groups,
        users,
    )

    _create_application_round_in_allocations(
        terms_of_use,
        other_reservation_units,
        reservation_purposes,
        age_groups,
        users,
    )

    _create_open_application_rounds(
        terms_of_use,
        other_reservation_units,
        reservation_purposes,
        age_groups,
        users,
    )

    _create_upcoming_application_rounds(
        terms_of_use,
        other_reservation_units,
        reservation_purposes,
    )

    _create_open_sports_application_round(
        terms_of_use,
        sports_reservation_units,
        reservation_purposes,
    )

    _create_paid_application_round_with_results_sent(
        terms_of_use=terms_of_use,
        reservation_units=paid_reservation_units,
        reservation_purposes=reservation_purposes,
        age_groups=age_groups,
        users=users,
    )

    _create_paid_application_round_after_confirmation_deadline(
        terms_of_use=terms_of_use,
        reservation_units=paid_reservation_units,
        reservation_purposes=reservation_purposes,
        age_groups=age_groups,
        users=users,
    )


@with_logs
def _cancel_unconfirmed_applications() -> None:
    """
    Cancel the reservations of the paid applications that were not confirmed before the confirmation deadline.
    Run this after the reservations have their price lines, since only paid applications require confirmation.
    """
    with override_settings(SEND_EMAILS=False):
        Application.objects.cancel_reservations_of_unconfirmed_applications()


@with_logs
def _create_handled_application_rounds(
    terms_of_use: TermsOfUse,
    reservation_units: list[ReservationUnit],
    reservation_purposes: list[ReservationPurpose],
    age_groups: list[AgeGroup],
    users: list[User],
) -> None:
    now = local_datetime()
    today = local_date_of(now)

    handled_round = ApplicationRoundBuilder().create(
        name="Käsitelty kausivarauskierros",
        name_fi="Käsitelty kausivarauskierros",
        name_en="Handled application round",
        name_sv="Hanterad ansökningsomgång",
        #
        application_period_begins_at=now - datetime.timedelta(days=30),
        application_period_ends_at=now - datetime.timedelta(days=1),
        #
        reservation_period_begin_date=today,
        reservation_period_end_date=today + datetime.timedelta(days=100),
        #
        handled_at=None,  # Don't set this to allow ending handling and generating reservations
        sent_at=None,
        #
        public_display_begins_at=now - datetime.timedelta(days=31),
        public_display_ends_at=now + datetime.timedelta(days=720),
        #
        terms_of_use=terms_of_use,
    )

    handled_round.reservation_units.add(*reservation_units)

    selected_purposes = random_subset(reservation_purposes, min_size=1, max_size=min(4, len(reservation_purposes)))
    handled_round.purposes.add(*selected_purposes)

    applications: list[Application] = []
    application_sections: list[ApplicationSection] = []
    suitable_time_ranges: list[SuitableTimeRange] = []
    reservation_unit_options: list[ReservationUnitOption] = []
    allocated_time_slots: list[AllocatedTimeSlot] = []

    allocation_info = AllocationInfo()

    applicant_type_choices: list[ApplicantTypeInfo] = [
        ApplicantTypeInfo(
            name="Individual",
            applicant_type=ReserveeType.INDIVIDUAL,
        ),
        ApplicantTypeInfo(
            name="Non-profit",
            applicant_type=ReserveeType.NONPROFIT,
            different_billing_address=True,
        ),
    ]
    applied_days_of_the_week_choices: list[SuitableTimeInfo] = [
        SuitableTimeInfo(
            name="Single weekday",
            primary_applied_weekdays=[Weekday.MONDAY],
        ),
        SuitableTimeInfo(
            name="Multiple weekdays",
            primary_applied_weekdays=[Weekday.MONDAY, Weekday.WEDNESDAY, Weekday.SUNDAY],
        ),
        SuitableTimeInfo(
            name="Multiple weekdays, secondary priority also",
            primary_applied_weekdays=[Weekday.MONDAY, Weekday.WEDNESDAY],
            secondary_applied_weekdays=[Weekday.MONDAY, Weekday.FRIDAY],
        ),
        SuitableTimeInfo(
            name="Multiple weekdays, less applied reservations per week",
            primary_applied_weekdays=[Weekday.TUESDAY, Weekday.WEDNESDAY, Weekday.FRIDAY],
            applied_reservations_per_week=2,
        ),
        SuitableTimeInfo(
            name="Morning and evening on the same weekday",
            primary_applied_weekdays=[Weekday.TUESDAY, Weekday.THURSDAY],
            applied_morning_and_evening=True,
        ),
    ]
    section_number_choices: list[SectionInfo] = [
        SectionInfo(name="Single", number=1, allocations=True),
        SectionInfo(name="Multiple", number=3, allocations=True),
    ]
    option_number_choices: list[OptionInfo] = [
        OptionInfo(name="Single", number=1),
        OptionInfo(name="Multiple", number=3),
    ]

    for data in get_combinations(
        iterables=[
            applicant_type_choices,
            applied_days_of_the_week_choices,
            section_number_choices,
            option_number_choices,
        ],
        output_type=ApplicationRoundData,
    ):
        results = _create_application_for_round(
            application_round=handled_round,
            sent_at=handled_round.application_period_ends_at - datetime.timedelta(days=1),
            age_groups=age_groups,
            purposes=selected_purposes,
            reservation_units=reservation_units,
            users=users,
            applicant_type_info=data.applicant_type_info,
            suitable_time_info=data.suitable_time_info,
            section_info=data.section_info,
            option_info=data.option_info,
            allocation_info=allocation_info,
        )
        applications.append(results.application)
        application_sections.extend(results.application_sections)
        suitable_time_ranges.extend(results.suitable_time_ranges)
        reservation_unit_options.extend(results.reservation_unit_options)
        allocated_time_slots.extend(results.allocated_time_slots)

    Application.objects.bulk_create(applications)
    Application.objects.filter(application_round=handled_round).update(
        created_at=handled_round.application_period_begins_at,
        updated_at=now,
    )
    ApplicationSection.objects.bulk_create(application_sections)
    SuitableTimeRange.objects.bulk_create(suitable_time_ranges)
    ReservationUnitOption.objects.bulk_create(reservation_unit_options)
    AllocatedTimeSlot.objects.bulk_create(allocated_time_slots)


@with_logs
def _create_paid_sports_application_round_with_results_sent(
    *,
    reservation_purposes: list[ReservationPurpose],
    age_groups: list[AgeGroup],
) -> None:
    """
    Create a paid sports application round where the results are sent, and the applicants must confirm their
    applications. It has the reservation units of the open sports round, which have a shared pricing group
    with price options, like in the pilot round. The reservation period ends before the open sports round begins,
    so that the rounds do not overlap.
    """
    now = local_datetime()
    today = local_date()

    terms_of_use = TermsOfUse.objects.filter(terms_type=TermsOfUseTypeChoices.RECURRING).first()
    assert terms_of_use is not None, "No recurring terms of use available for creating application rounds."
    users = list(User.objects.all())

    reservation_units = list(
        ReservationUnit.objects
        .filter(application_rounds__application_form=ApplicationFormType.SPORTS_FORM)
        .distinct()
        .order_by("pk")
    )
    assert reservation_units, "No sports round reservation units available for creating a paid sports round."

    paid_round = ApplicationRoundBuilder().create(
        name="Liikunnan kausivarauskierros, tulokset lähetetty",
        name_fi="Liikunnan kausivarauskierros, tulokset lähetetty",
        name_en="Sports application round, results sent",
        name_sv="Ansökningsomgång för idrott, resultat skickade",
        #
        application_form=ApplicationFormType.SPORTS_FORM,
        #
        application_period_begins_at=local_add_days(now, days=-30),
        application_period_ends_at=local_add_days(now, days=-10),
        #
        reservation_period_begin_date=today + datetime.timedelta(days=14),
        reservation_period_end_date=today + datetime.timedelta(days=90),
        #
        handled_at=local_add_days(now, days=-2),
        sent_at=local_add_days(now, days=-1),
        confirmation_deadline=local_add_days(now, days=7),
        #
        public_display_begins_at=local_add_days(now, days=-31),
        public_display_ends_at=local_add_days(now, days=720),
        #
        terms_of_use=terms_of_use,
    )

    paid_round.reservation_units.add(*reservation_units)
    paid_round.purposes.add(*reservation_purposes)
    price_options = application_round_price_options(paid_round)

    _create_paid_applications_with_results_sent(
        application_round=paid_round,
        reservation_units=reservation_units,
        price_options=price_options,
        reservation_purposes=reservation_purposes,
        age_groups=age_groups,
        users=users,
    )


@with_logs
def _create_paid_application_round_with_results_sent(
    *,
    terms_of_use: TermsOfUse,
    reservation_units: list[ReservationUnit],
    reservation_purposes: list[ReservationPurpose],
    age_groups: list[AgeGroup],
    users: list[User],
) -> None:
    """
    Create a paid application round where the results are sent, and the applicants must confirm their applications.
    The reservation units have their own pricing groups without price options.
    """
    now = local_datetime()
    today = local_date()

    paid_round = ApplicationRoundBuilder().create(
        name="Maksullinen kausivarauskierros, tulokset lähetetty",
        name_fi="Maksullinen kausivarauskierros, tulokset lähetetty",
        name_en="Paid application round, results sent",
        name_sv="Avgiftsbelagd ansökningsomgång, resultat skickade",
        #
        application_period_begins_at=local_add_days(now, days=-30),
        application_period_ends_at=local_add_days(now, days=-10),
        #
        reservation_period_begin_date=today + datetime.timedelta(days=14),
        reservation_period_end_date=today + datetime.timedelta(days=90),
        #
        handled_at=local_add_days(now, days=-2),
        sent_at=local_add_days(now, days=-1),
        confirmation_deadline=local_add_days(now, days=7),
        #
        public_display_begins_at=local_add_days(now, days=-31),
        public_display_ends_at=local_add_days(now, days=720),
        #
        terms_of_use=terms_of_use,
    )

    paid_round.reservation_units.add(*reservation_units)
    paid_round.purposes.add(*reservation_purposes)

    _create_paid_applications_with_results_sent(
        application_round=paid_round,
        reservation_units=reservation_units,
        price_options=[],
        reservation_purposes=reservation_purposes,
        age_groups=age_groups,
        users=users,
    )


@with_logs
def _create_paid_application_round_after_confirmation_deadline(
    *,
    terms_of_use: TermsOfUse,
    reservation_units: list[ReservationUnit],
    reservation_purposes: list[ReservationPurpose],
    age_groups: list[AgeGroup],
    users: list[User],
) -> None:
    """
    Create a paid application round where the confirmation deadline has passed,
    with one application that the applicant did not confirm.
    '_cancel_unconfirmed_applications' cancels its reservations after they have their price lines.
    """
    now = local_datetime()
    today = local_date()

    paid_round = ApplicationRoundBuilder().create(
        name="Maksullinen kausivarauskierros, vahvistuksen määräaika mennyt",
        name_fi="Maksullinen kausivarauskierros, vahvistuksen määräaika mennyt",
        name_en="Paid application round, confirmation deadline passed",
        name_sv="Avgiftsbelagd ansökningsomgång, tidsfristen för bekräftelse har gått ut",
        #
        application_period_begins_at=local_add_days(now, days=-40),
        application_period_ends_at=local_add_days(now, days=-20),
        #
        reservation_period_begin_date=today + datetime.timedelta(days=14),
        reservation_period_end_date=today + datetime.timedelta(days=90),
        #
        handled_at=local_add_days(now, days=-12),
        sent_at=local_add_days(now, days=-11),
        confirmation_deadline=local_add_days(now, days=-1),
        #
        public_display_begins_at=local_add_days(now, days=-41),
        public_display_ends_at=local_add_days(now, days=720),
        #
        terms_of_use=terms_of_use,
    )

    paid_round.reservation_units.add(*reservation_units)
    paid_round.purposes.add(*reservation_purposes)

    weekday = Weekday.from_iso_week_day(paid_round.reservation_period_begin_date.isoweekday())

    # The other paid round uses the same reservation units from 8 to 16 on the same weekday.
    begin_time = datetime.time(16, 0, tzinfo=DEFAULT_TIMEZONE)
    end_time = datetime.time(18, 0, tzinfo=DEFAULT_TIMEZONE)

    application = ApplicationFactory.create(
        application_round=paid_round,
        user=users[0],
        applicant_type=ReserveeType.NONPROFIT,
        sent_at=local_add_days(paid_round.application_period_ends_at, days=-1),
        in_allocation_notification_sent_at=paid_round.application_period_ends_at,
        results_ready_notification_sent_at=paid_round.sent_at,
    )
    section = ApplicationSectionFactory.create(
        application=application,
        name="Maksullinen vuoro, ei vahvistettu määräaikaan mennessä",
        applied_reservations_per_week=1,
        reservation_min_duration=datetime.timedelta(hours=2),
        reservation_max_duration=datetime.timedelta(hours=2),
        purpose=reservation_purposes[0],
        age_group=age_groups[0],
    )
    # The send mutation requires a suitable time. The allocation is inside it.
    SuitableTimeRangeBuilder().create(
        application_section=section,
        priority=Priority.PRIMARY,
        day_of_the_week=weekday,
        begin_time=begin_time,
        end_time=end_time,
    )
    option = ReservationUnitOptionFactory.create(
        application_section=section,
        reservation_unit=reservation_units[0],
        preferred_order=0,
    )
    AllocatedTimeSlotFactory.create(
        reservation_unit_option=option,
        day_of_the_week=weekday,
        begin_time=begin_time,
        end_time=end_time,
    )

    # The action asks Hauki for the closed opening hours of each reservation unit that has a Hauki resource.
    # The test data has no Hauki, so the reservation units are without their resources while the action runs.
    hauki_resource_id_by_reservation_unit_pk = {
        reservation_unit.pk: reservation_unit.origin_hauki_resource_id for reservation_unit in reservation_units
    }
    ReservationUnit.objects.filter(pk__in=hauki_resource_id_by_reservation_unit_pk.keys()).update(
        origin_hauki_resource=None
    )

    try:
        paid_round.actions.generate_reservations_from_allocations()
    finally:
        for reservation_unit in reservation_units:
            reservation_unit.origin_hauki_resource_id = hauki_resource_id_by_reservation_unit_pk[reservation_unit.pk]
        ReservationUnit.objects.bulk_update(reservation_units, fields=["origin_hauki_resource"])


@with_logs
def _create_application_round_in_allocations(
    terms_of_use: TermsOfUse,
    reservation_units: list[ReservationUnit],
    reservation_purposes: list[ReservationPurpose],
    age_groups: list[AgeGroup],
    users: list[User],
) -> None:
    """
    Create an application in allocation round where there are:

    - Applications from all different applicant types
    - Expired and received applications
    - Applications with different reservation periods
    - Applications for different days of the week
    - Applications for different number of reservations per week
    - Applications for different number of suitable time ranges (PRIMARY and SECONDARY)
    - Applications with different number of reservation unit options
    - Applications with different billing addresses and organisation addresses
    """
    now = local_datetime()
    today = local_date_of(now)

    in_allocation_round = ApplicationRoundBuilder().create(
        name="Jaettava kausivarauskierros",
        name_fi="Jaettava kausivarauskierros",
        name_en="Application round in allocation",
        name_sv="Ansökningsomgång i tilldelning",
        #
        application_period_begins_at=now - datetime.timedelta(days=30),
        application_period_ends_at=now - datetime.timedelta(days=1),
        #
        reservation_period_begin_date=today + datetime.timedelta(days=50),
        reservation_period_end_date=today + datetime.timedelta(days=100),
        #
        handled_at=None,
        sent_at=None,
        #
        public_display_begins_at=now - datetime.timedelta(days=31),
        public_display_ends_at=now + datetime.timedelta(days=720),
        #
        terms_of_use=terms_of_use,
    )

    in_allocation_round.reservation_units.add(*reservation_units)

    selected_purposes = random_subset(reservation_purposes, min_size=1, max_size=min(4, len(reservation_purposes)))
    in_allocation_round.purposes.add(*selected_purposes)

    applications: list[Application] = []
    application_sections: list[ApplicationSection] = []
    suitable_time_ranges: list[SuitableTimeRange] = []
    reservation_unit_options: list[ReservationUnitOption] = []

    applicant_type_choices: list[ApplicantTypeInfo] = [
        ApplicantTypeInfo(
            name="Individual",
            applicant_type=ReserveeType.INDIVIDUAL,
        ),
        ApplicantTypeInfo(
            name="Non-profit (unregistered)",
            applicant_type=ReserveeType.NONPROFIT,
            unregistered=True,
        ),
        ApplicantTypeInfo(
            name="Non-profit (registered)",
            applicant_type=ReserveeType.NONPROFIT,
        ),
        ApplicantTypeInfo(
            name="Company",
            applicant_type=ReserveeType.COMPANY,
        ),
    ]
    applied_days_of_the_week_choices: list[SuitableTimeInfo] = [
        SuitableTimeInfo(
            name="Single weekday",
            primary_applied_weekdays=[Weekday.MONDAY],
        ),
        SuitableTimeInfo(
            name="Multiple weekdays",
            primary_applied_weekdays=[Weekday.MONDAY, Weekday.WEDNESDAY, Weekday.SUNDAY],
        ),
        SuitableTimeInfo(
            name="Multiple weekdays, secondary priority also",
            primary_applied_weekdays=[Weekday.MONDAY, Weekday.WEDNESDAY],
            secondary_applied_weekdays=[Weekday.MONDAY, Weekday.FRIDAY],
        ),
        SuitableTimeInfo(
            name="Multiple weekdays, less applied reservations per week",
            primary_applied_weekdays=[Weekday.TUESDAY, Weekday.WEDNESDAY, Weekday.FRIDAY],
            applied_reservations_per_week=2,
        ),
        SuitableTimeInfo(
            name="Morning and evening on the same weekday",
            primary_applied_weekdays=[Weekday.TUESDAY, Weekday.THURSDAY],
            applied_morning_and_evening=True,
        ),
    ]
    section_number_choices: list[SectionInfo] = [
        SectionInfo(name="Single", number=1),
        SectionInfo(name="Multiple", number=3),
    ]
    option_number_choices: list[OptionInfo] = [
        OptionInfo(name="Single", number=1),
        OptionInfo(name="Multiple", number=3),
    ]

    for data in get_combinations(
        iterables=[
            applicant_type_choices,
            applied_days_of_the_week_choices,
            section_number_choices,
            option_number_choices,
        ],
        output_type=ApplicationRoundData,
    ):
        sent_at: datetime.datetime | None = in_allocation_round.application_period_ends_at - datetime.timedelta(days=1)
        if weighted_choice([True, False], weights=[1, 9]):
            # 1/10 of applications have not been sent (=expired)
            sent_at = None

        results = _create_application_for_round(
            application_round=in_allocation_round,
            sent_at=sent_at,
            age_groups=age_groups,
            purposes=selected_purposes,
            reservation_units=reservation_units,
            users=users,
            applicant_type_info=data.applicant_type_info,
            suitable_time_info=data.suitable_time_info,
            section_info=data.section_info,
            option_info=data.option_info,
        )
        applications.append(results.application)
        application_sections.extend(results.application_sections)
        suitable_time_ranges.extend(results.suitable_time_ranges)
        reservation_unit_options.extend(results.reservation_unit_options)

    # Cancel 3 random applications
    for application in random.sample(applications, k=3):
        application.cancelled_at = in_allocation_round.application_period_ends_at - datetime.timedelta(days=1)

    # Create an extra application with a lot of sections
    results = _create_application_for_round(
        application_round=in_allocation_round,
        sent_at=in_allocation_round.application_period_ends_at - datetime.timedelta(days=1),
        age_groups=age_groups,
        purposes=selected_purposes,
        reservation_units=reservation_units,
        users=users,
        applicant_type_info=ApplicantTypeInfo(
            name="Non-profit (registered)",
            applicant_type=ReserveeType.NONPROFIT,
        ),
        suitable_time_info=SuitableTimeInfo(
            name="Multiple weekdays",
            primary_applied_weekdays=[Weekday.TUESDAY, Weekday.WEDNESDAY, Weekday.THURSDAY],
        ),
        section_info=SectionInfo(name="Huge", number=30),
        option_info=OptionInfo(name="Multiple", number=3),
    )
    applications.append(results.application)
    application_sections.extend(results.application_sections)
    suitable_time_ranges.extend(results.suitable_time_ranges)
    reservation_unit_options.extend(results.reservation_unit_options)

    Application.objects.bulk_create(applications)
    Application.objects.filter(application_round=in_allocation_round).update(
        created_at=in_allocation_round.application_period_begins_at,
        updated_at=now,
    )
    ApplicationSection.objects.bulk_create(application_sections)
    SuitableTimeRange.objects.bulk_create(suitable_time_ranges)
    ReservationUnitOption.objects.bulk_create(reservation_unit_options)


@with_logs
def _create_open_application_rounds(
    terms_of_use: TermsOfUse,
    reservation_units: list[ReservationUnit],
    reservation_purposes: list[ReservationPurpose],
    age_groups: list[AgeGroup],
    users: list[User],
) -> None:
    """
    Create an open application round where there are:

    - Applications from all different applicant types
    - Draft and received applications
    - Applications with different reservation periods
    - Applications for different days of the week
    - Applications for different number of reservations per week
    - Applications for different number of suitable time ranges (PRIMARY and SECONDARY)
    - Applications with different number of reservation unit options
    - Applications with different billing addresses and organisation addresses
    """
    now = local_datetime()
    today = local_date_of(now)

    open_round = ApplicationRoundBuilder().create(
        name="Avoin kausivarauskierros",
        name_fi="Avoin kausivarauskierros",
        name_en="Open application round",
        name_sv="Öppen ansökningsomgång",
        #
        application_period_begins_at=now - datetime.timedelta(days=1),
        application_period_ends_at=now + datetime.timedelta(days=30),
        #
        reservation_period_begin_date=today + datetime.timedelta(days=100),
        reservation_period_end_date=today + datetime.timedelta(days=150),
        #
        handled_at=None,
        sent_at=None,
        #
        public_display_begins_at=now - datetime.timedelta(days=1),
        public_display_ends_at=now + datetime.timedelta(days=720),
        #
        terms_of_use=terms_of_use,
    )

    open_round.reservation_units.add(*reservation_units)

    selected_purposes = random_subset(reservation_purposes, min_size=1, max_size=min(4, len(reservation_purposes)))
    open_round.purposes.add(*selected_purposes)

    applications: list[Application] = []
    application_sections: list[ApplicationSection] = []
    suitable_time_ranges: list[SuitableTimeRange] = []
    reservation_unit_options: list[ReservationUnitOption] = []

    applicant_type_choices: list[ApplicantTypeInfo] = [
        ApplicantTypeInfo(
            name="Individual",
            applicant_type=ReserveeType.INDIVIDUAL,
        ),
        ApplicantTypeInfo(
            name="Non-profit (unregistered)",
            applicant_type=ReserveeType.NONPROFIT,
            unregistered=True,
        ),
        ApplicantTypeInfo(
            name="Non-profit (registered)",
            applicant_type=ReserveeType.NONPROFIT,
        ),
        ApplicantTypeInfo(
            name="Company",
            applicant_type=ReserveeType.COMPANY,
        ),
    ]
    applied_days_of_the_week_choices: list[SuitableTimeInfo] = [
        SuitableTimeInfo(
            name="Single weekday",
            primary_applied_weekdays=[Weekday.MONDAY],
        ),
        SuitableTimeInfo(
            name="Multiple weekdays",
            primary_applied_weekdays=[Weekday.MONDAY, Weekday.WEDNESDAY, Weekday.SUNDAY],
        ),
        SuitableTimeInfo(
            name="Multiple weekdays, secondary priority also",
            primary_applied_weekdays=[Weekday.MONDAY, Weekday.WEDNESDAY],
            secondary_applied_weekdays=[Weekday.MONDAY, Weekday.FRIDAY],
        ),
        SuitableTimeInfo(
            name="Multiple weekdays, less applied reservations per week",
            primary_applied_weekdays=[Weekday.TUESDAY, Weekday.WEDNESDAY, Weekday.FRIDAY],
            applied_reservations_per_week=2,
        ),
    ]
    section_number_choices: list[SectionInfo] = [
        SectionInfo(name="Single section", number=1),
        SectionInfo(name="Multiple sections", number=3),
    ]
    option_number_choices: list[OptionInfo] = [
        OptionInfo(name="Single option", number=1),
        OptionInfo(name="Multiple options", number=3),
    ]

    for data in get_combinations(
        iterables=[
            applicant_type_choices,
            applied_days_of_the_week_choices,
            section_number_choices,
            option_number_choices,
        ],
        output_type=ApplicationRoundData,
    ):
        sent_at: datetime.datetime | None = None
        if random.choice([True, False]):
            # Applications in an open round can only be sent between the start of the period and now.
            time_since_period_began = now - open_round.application_period_begins_at
            seconds_since_period_began = int(time_since_period_began.total_seconds())
            offset_seconds = random.randint(0, seconds_since_period_began)
            sent_at = open_round.application_period_begins_at + datetime.timedelta(seconds=offset_seconds)

        results = _create_application_for_round(
            application_round=open_round,
            sent_at=sent_at,
            age_groups=age_groups,
            purposes=selected_purposes,
            reservation_units=reservation_units,
            users=users,
            applicant_type_info=data.applicant_type_info,
            suitable_time_info=data.suitable_time_info,
            section_info=data.section_info,
            option_info=data.option_info,
        )
        applications.append(results.application)
        application_sections.extend(results.application_sections)
        suitable_time_ranges.extend(results.suitable_time_ranges)
        reservation_unit_options.extend(results.reservation_unit_options)

    # Cancel 3 random applications
    for application in random.sample(applications, k=3):
        application.cancelled_at = now

    Application.objects.bulk_create(applications)
    Application.objects.filter(application_round=open_round).update(
        created_at=open_round.application_period_begins_at,
        updated_at=now,
    )
    ApplicationSection.objects.bulk_create(application_sections)
    SuitableTimeRange.objects.bulk_create(suitable_time_ranges)
    ReservationUnitOption.objects.bulk_create(reservation_unit_options)


@with_logs
def _create_upcoming_application_rounds(
    terms_of_use: TermsOfUse,
    reservation_units: list[ReservationUnit],
    reservation_purposes: list[ReservationPurpose],
) -> None:
    now = local_datetime()
    today = local_date_of(now)

    upcoming_round = ApplicationRoundBuilder().create(
        name="Tulossa oleva kausivarauskierros",
        name_fi="Tulossa oleva kausivarauskierros",
        name_en="Upcoming application round",
        name_sv="Kommande ansökningsomgång",
        #
        application_period_begins_at=now + datetime.timedelta(days=30),
        application_period_ends_at=now + datetime.timedelta(days=60),
        #
        reservation_period_begin_date=today + datetime.timedelta(days=150),
        reservation_period_end_date=today + datetime.timedelta(days=200),
        #
        handled_at=None,
        sent_at=None,
        #
        public_display_begins_at=now - datetime.timedelta(days=1),
        public_display_ends_at=now + datetime.timedelta(days=720),
        #
        terms_of_use=terms_of_use,
    )

    upcoming_round.reservation_units.add(*reservation_units)

    selected_purposes = random_subset(reservation_purposes, min_size=1, max_size=min(4, len(reservation_purposes)))
    upcoming_round.purposes.add(*selected_purposes)


@with_logs
def _create_open_sports_application_round(
    terms_of_use: TermsOfUse,
    reservation_units: list[ReservationUnit],
    reservation_purposes: list[ReservationPurpose],
) -> None:
    now = local_datetime()
    today = local_date_of(now)

    sports_round = ApplicationRoundBuilder().create(
        name="Liikunnan kausivarauskierros",
        name_fi="Liikunnan kausivarauskierros",
        name_en="Sports application round",
        name_sv="Ansökningsomgång för idrott",
        #
        application_form=ApplicationFormType.SPORTS_FORM,
        #
        application_period_begins_at=now - datetime.timedelta(days=1),
        application_period_ends_at=now + datetime.timedelta(days=30),
        #
        reservation_period_begin_date=today + datetime.timedelta(days=100),
        reservation_period_end_date=today + datetime.timedelta(days=150),
        #
        handled_at=None,
        sent_at=None,
        confirmation_deadline=local_add_days(now, days=60),
        #
        public_display_begins_at=now - datetime.timedelta(days=1),
        public_display_ends_at=now + datetime.timedelta(days=720),
        #
        terms_of_use=terms_of_use,
    )

    sports_round.reservation_units.add(*reservation_units)

    selected_purposes = random_subset(reservation_purposes, min_size=1, max_size=min(4, len(reservation_purposes)))
    sports_round.purposes.add(*selected_purposes)


def _create_paid_applications_with_results_sent(
    *,
    application_round: ApplicationRound,
    reservation_units: list[ReservationUnit],
    price_options: list[PriceOption],
    reservation_purposes: list[ReservationPurpose],
    age_groups: list[AgeGroup],
    users: list[User],
) -> None:
    """
    Create one allocated application for each confirmation state, and the reservations of the allocations:

    - Not started: no subscription
    - Started, but not finished in the webshop: a draft subscription
    - Confirmed: a confirmed subscription
    - Cancelled in the webshop: a cancelled subscription
    """
    now = local_datetime()
    begin_date = application_round.reservation_period_begin_date
    weekday = Weekday.from_iso_week_day(begin_date.isoweekday())

    # The subscription status, and the Finnish name of the confirmation state for the section name.
    subscription_statuses: dict[ApplicationSubscriptionStatus | None, str] = {
        None: "ei vahvistusta",
        ApplicationSubscriptionStatus.DRAFT: "vahvistus kesken",
        ApplicationSubscriptionStatus.CONFIRMED: "vahvistettu",
        ApplicationSubscriptionStatus.CANCELLED: "peruttu",
    }

    # A sports form application must have a sport, like the send mutation requires.
    is_sports_form = application_round.application_form == ApplicationFormType.SPORTS_FORM
    sport = Sport.objects.order_by("pk").first() if is_sports_form else None
    participant_gender = ParticipantGender.objects.order_by("pk").first() if is_sports_form else None
    assert not is_sports_form or sport is not None, "No sports available for creating sports form applications."

    for index, (subscription_status, status_name) in enumerate(subscription_statuses.items()):
        # Each application gets its own time, so that the reservations do not overlap.
        begin_time = datetime.time(8 + 2 * index, 0, tzinfo=DEFAULT_TIMEZONE)
        end_time = datetime.time(10 + 2 * index, 0, tzinfo=DEFAULT_TIMEZONE)

        price_option = price_options[index % len(price_options)] if price_options else None

        application = ApplicationFactory.create(
            application_round=application_round,
            user=users[index % len(users)],
            applicant_type=ReserveeType.NONPROFIT,
            sent_at=local_add_days(application_round.application_period_ends_at, days=-1),
            in_allocation_notification_sent_at=application_round.application_period_ends_at,
            results_ready_notification_sent_at=application_round.sent_at,
        )
        section = ApplicationSectionFactory.create(
            application=application,
            name=f"Maksullinen vuoro, {status_name}",
            applied_reservations_per_week=1,
            reservation_min_duration=datetime.timedelta(hours=2),
            reservation_max_duration=datetime.timedelta(hours=2),
            purpose=reservation_purposes[index % len(reservation_purposes)],
            age_group=age_groups[index % len(age_groups)],
            price_option=price_option,
            sport=sport,
            participant_gender=participant_gender,
        )
        # The send mutation requires a suitable time. The allocation is inside it.
        SuitableTimeRangeBuilder().create(
            application_section=section,
            priority=Priority.PRIMARY,
            day_of_the_week=weekday,
            begin_time=begin_time,
            end_time=end_time,
        )
        option = ReservationUnitOptionFactory.create(
            application_section=section,
            reservation_unit=reservation_units[index % len(reservation_units)],
            preferred_order=0,
        )
        AllocatedTimeSlotFactory.create(
            reservation_unit_option=option,
            day_of_the_week=weekday,
            begin_time=begin_time,
            end_time=end_time,
        )

        if subscription_status is None:
            continue

        is_confirmed = subscription_status == ApplicationSubscriptionStatus.CONFIRMED
        ApplicationSubscriptionFactory.create(
            application=application,
            status=subscription_status,
            language=Language.FI,
            subscription_id=uuid.uuid4() if is_confirmed else None,
            confirmed_at=now if is_confirmed else None,
        )

    # The action asks Hauki for the closed opening hours of each reservation unit that has a Hauki resource.
    # The test data has no Hauki, so the reservation units are without their resources while the action runs.
    hauki_resource_id_by_reservation_unit_pk = {
        reservation_unit.pk: reservation_unit.origin_hauki_resource_id for reservation_unit in reservation_units
    }
    ReservationUnit.objects.filter(pk__in=hauki_resource_id_by_reservation_unit_pk.keys()).update(
        origin_hauki_resource=None
    )

    try:
        application_round.actions.generate_reservations_from_allocations()
    finally:
        for reservation_unit in reservation_units:
            reservation_unit.origin_hauki_resource_id = hauki_resource_id_by_reservation_unit_pk[reservation_unit.pk]
        ReservationUnit.objects.bulk_update(reservation_units, fields=["origin_hauki_resource"])


@with_logs
def _create_application_round_time_slots(reservation_units: list[ReservationUnit]) -> list[ApplicationRoundTimeSlot]:
    time_slots: list[ApplicationRoundTimeSlot] = []
    weekdays: list[str] = random_subset(Weekday.values, min_size=1)

    for reservation_unit in reservation_units:
        for weekday in weekdays:
            reservable_times: list[TimeSlotDB] = []
            closed: bool = weighted_choice([True, False], weights=[1, 4])

            if not closed:
                begin_hour = random.randint(7, 12)
                # Ends before the second reservable time begins, since the admin UI rejects touching times.
                end_hour = random.randint(13, 18)
                reservable_times.append(
                    TimeSlotDB(
                        begin=datetime.time(hour=begin_hour).isoformat(timespec="seconds"),
                        end=datetime.time(hour=end_hour).isoformat(timespec="seconds"),
                    )
                )
                # 1/3 chance of having a second reservable time
                if weighted_choice([True, False], weights=[1, 2]):
                    begin_hour = random.randint(19, 20)
                    # 1/2 chance of ending at 22:00, 1/2 chance of ending at 00:00
                    end_hour = random.choice([22, 0])
                    reservable_times.append(
                        TimeSlotDB(
                            begin=datetime.time(hour=begin_hour).isoformat(timespec="seconds"),
                            end=datetime.time(hour=end_hour).isoformat(timespec="seconds"),
                        )
                    )

            time_slots.append(
                ApplicationRoundTimeSlotFactory.build(
                    reservation_unit=reservation_unit,
                    weekday=weekday,
                    is_closed=closed,
                    reservable_times=reservable_times,
                )
            )

    return ApplicationRoundTimeSlot.objects.bulk_create(time_slots)


def _create_application_for_round(
    *,
    application_round: ApplicationRound,
    sent_at: datetime.datetime | None,
    age_groups: list[AgeGroup],
    purposes: list[ReservationPurpose],
    reservation_units: list[ReservationUnit],
    users: list[User],
    applicant_type_info: ApplicantTypeInfo,
    suitable_time_info: SuitableTimeInfo,
    section_info: SectionInfo,
    option_info: OptionInfo,
    allocation_info: AllocationInfo | None = None,
) -> CreatedApplicationInfo:
    application = (
        ApplicationBuilder()
        .in_application_round(application_round)
        .for_applicant_type(
            applicant_type=applicant_type_info.applicant_type,
            unregistered=applicant_type_info.unregistered,
        )
        .set_description_info(
            applicant_type=applicant_type_info.name,
            suitable_time=suitable_time_info.name,
            section=section_info.name,
            option=option_info.name,
        )
        .build(
            cancelled_at=None,
            sent_at=sent_at,
            user=random.choice(users),
        )
    )

    results = _create_application_sections_for_application(
        application=application,
        purposes=purposes,
        reservation_units=reservation_units,
        age_groups=age_groups,
        section_info=section_info,
        suitable_time_info=suitable_time_info,
        option_info=option_info,
        allocation_info=allocation_info,
    )

    return CreatedApplicationInfo(
        application=application,
        application_sections=results.application_sections,
        suitable_time_ranges=results.suitable_time_ranges,
        reservation_unit_options=results.reservation_unit_options,
        allocated_time_slots=results.allocated_time_slots,
    )


def _create_application_sections_for_application(
    *,
    application: Application,
    purposes: list[ReservationPurpose],
    reservation_units: list[ReservationUnit],
    age_groups: list[AgeGroup],
    section_info: SectionInfo,
    suitable_time_info: SuitableTimeInfo,
    option_info: OptionInfo,
    allocation_info: AllocationInfo | None = None,
) -> CreatedSectionInfo:
    application_sections: list[ApplicationSection] = []
    suitable_time_ranges: list[SuitableTimeRange] = []
    reservation_unit_options: list[ReservationUnitOption] = []
    allocated_time_slots: list[AllocatedTimeSlot] = []

    for _ in range(section_info.number):
        reservations_begin_date = application.application_round.reservation_period_begin_date
        reservations_end_date = application.application_round.reservation_period_end_date

        if random.choice([True, False]):
            reservations_begin_date += datetime.timedelta(days=random.randint(0, 10))
            reservations_end_date -= datetime.timedelta(days=random.randint(0, 10))

        section = (
            ApplicationSectionBuilder()
            .in_application(application)
            .build(
                reservations_begin_date=reservations_begin_date,
                reservations_end_date=reservations_end_date,
                reservation_min_duration=section_info.reservation_min_duration,
                reservation_max_duration=section_info.reservation_max_duration,
                applied_reservations_per_week=suitable_time_info.applied_reservations_per_week,
                purpose=random.choice(purposes),
                age_group=random.choice(age_groups),
            )
        )
        application_sections.append(section)

        suitable_times = list(_create_suitable_time_ranges_for_section(section, suitable_time_info))
        suitable_time_ranges.extend(suitable_times)

        options = list(_create_reservation_unit_options_for_section(section, option_info, reservation_units))
        reservation_unit_options.extend(options)

        if section_info.allocations:
            assert allocation_info is not None, "Allocation info must be given when allocations are enabled."

            allocations = list(
                _create_allocated_time_slots_for_section(
                    reservation_unit_options=options,
                    suitable_time_ranges=suitable_times,
                    min_duration=section.reservation_min_duration,
                    max_duration=section.reservation_max_duration,
                    suitable_time_info=suitable_time_info,
                    allocation_info=allocation_info,
                )
            )
            allocated_time_slots.extend(allocations)

    return CreatedSectionInfo(
        application_sections=application_sections,
        suitable_time_ranges=suitable_time_ranges,
        reservation_unit_options=reservation_unit_options,
        allocated_time_slots=allocated_time_slots,
    )


def _create_suitable_time_ranges_for_section(
    section: ApplicationSection,
    suitable_time_info: SuitableTimeInfo,
) -> Generator[SuitableTimeRange]:
    weekday: Weekday
    for weekday in Weekday:
        begin_time = datetime.time(hour=random.randint(8, 12), tzinfo=DEFAULT_TIMEZONE)

        if weekday in suitable_time_info.primary_applied_weekdays:
            end_hour = min(23, begin_time.hour + random.randint(1, 4))
            end_time = begin_time.replace(hour=end_hour)

            suitable = SuitableTimeRangeBuilder().build(
                priority=Priority.PRIMARY,
                day_of_the_week=weekday,
                begin_time=begin_time,
                end_time=end_time,
                application_section=section,
            )
            yield suitable

            begin_time = end_time  # Set so that secondary time begins after primary time.

        if weekday in suitable_time_info.secondary_applied_weekdays:
            end_hour = min(23, begin_time.hour + random.randint(1, 4))
            end_time = begin_time.replace(hour=end_hour)

            suitable = SuitableTimeRangeBuilder().build(
                priority=Priority.SECONDARY,
                day_of_the_week=weekday,
                begin_time=begin_time,
                end_time=end_time,
                application_section=section,
            )
            yield suitable

            begin_time = end_time

        if suitable_time_info.applied_morning_and_evening and weekday in suitable_time_info.primary_applied_weekdays:
            begin_time = begin_time.replace(hour=max(17, begin_time.hour))
            end_hour = min(23, begin_time.hour + random.randint(1, 4))
            end_time = begin_time.replace(hour=end_hour)

            suitable = SuitableTimeRangeBuilder().build(
                priority=Priority.PRIMARY,
                day_of_the_week=weekday,
                begin_time=begin_time,
                end_time=end_time,
                application_section=section,
            )
            yield suitable


def _create_reservation_unit_options_for_section(
    section: ApplicationSection,
    option_info: OptionInfo,
    reservation_units: list[ReservationUnit],
) -> Generator[ReservationUnitOption]:
    number_of_options = min(option_info.number, len(reservation_units))
    selected_reservation_units = random.sample(reservation_units, k=number_of_options)

    for i, reservation_unit in enumerate(selected_reservation_units):
        yield (
            ReservationUnitOptionBuilder()
            .in_application_section(section)
            .build(
                preferred_order=i,
                reservation_unit=reservation_unit,
            )
        )


def _create_allocated_time_slots_for_section(
    *,
    reservation_unit_options: list[ReservationUnitOption],
    suitable_time_ranges: list[SuitableTimeRange],
    min_duration: datetime.timedelta,
    max_duration: datetime.timedelta,
    suitable_time_info: SuitableTimeInfo,
    allocation_info: AllocationInfo,
) -> Generator[AllocatedTimeSlot]:
    """
    For an application section with the given reservation unit options and suitable time ranges,
    create allocations according to the applied reservations per week, adhering to the
    allocation rules as best as possible. Only allocate the minimum possible duration to make
    more slots available for other applications.

    Rules:
    - Allocate for primary suitable time ranges first, then secondary ones
    - Allocate for reservation unit options in the user's preferred order
    - Check previous allocations for the same reservation unit, and don't allow overlapping ones
    - Check previous allocations for the same application section, and don't allow overlapping ones
    - Allocate only once per weekday, or twice if the applicant applied for morning and evening
    - Allocate at least the minimum duration of the reservation unit, but not more than the section allows

    Note that in actual allocation process there are more rules regarding the order
    in which allocations are made, which is not implemented here.
    """
    section_allocations: dict[Weekday, list[AllocationTime]] = {}
    allocations_per_weekday = 2 if suitable_time_info.applied_morning_and_evening else 1

    # Sort suitable time ranges by priority so that primary ones are used first
    suitable_time_ranges = sorted(suitable_time_ranges, key=lambda s: 0 if s.priority == Priority.PRIMARY else 1)

    # Sort reservation unit options by the users set preferred order
    reservation_unit_options = sorted(reservation_unit_options, key=lambda o: o.preferred_order)

    for option in reservation_unit_options:
        reservation_unit_min_duration = option.reservation_unit.min_reservation_duration or datetime.timedelta()
        duration = max(min_duration, reservation_unit_min_duration)
        duration_hours = math.ceil(duration.total_seconds() / 3600)
        rounded_duration = datetime.timedelta(hours=duration_hours)
        if rounded_duration > max_duration:
            continue

        for suitable in suitable_time_ranges:
            weekday = Weekday(suitable.day_of_the_week)
            allocations = allocation_info.allocations.setdefault((option.reservation_unit.pk, weekday), [])
            day_allocations = section_allocations.setdefault(weekday, [])
            if len(day_allocations) >= allocations_per_weekday:
                continue

            # For simplicity, allocate on even hours only.
            for begin_time in get_time_range(start_time=suitable.begin_time, end_time=suitable.end_time):
                if begin_time.hour + duration_hours > suitable.end_time.hour:
                    break

                end_time = begin_time.replace(hour=begin_time.hour + duration_hours)

                first_overlapping_allocation = next(
                    (
                        allocation
                        for allocation in allocations + day_allocations
                        if begin_time < allocation.end_time and end_time > allocation.begin_time
                    ),
                    None,
                )

                # If there are any existing allocations for this reservation unit or this section that
                # overlap with a new allocation beginning at the given time, skip to the next hour.
                if first_overlapping_allocation is not None:
                    continue

                allocation_time = AllocationTime(begin_time=begin_time, end_time=end_time)
                allocations.append(allocation_time)
                day_allocations.append(allocation_time)

                yield AllocatedTimeSlotFactory.build(
                    day_of_the_week=suitable.day_of_the_week,
                    begin_time=begin_time,
                    end_time=end_time,
                    reservation_unit_option=option,
                )

                number_of_allocations = sum(len(times) for times in section_allocations.values())
                if number_of_allocations >= suitable_time_info.applied_reservations_per_week:
                    return

                # Stop allocating on this suitable time range.
                break

    # If we get here, we haven't found enough slots to make allocations at.
    # Mark all reservation unit options as locked to indicate that we are done allocating them.
    # This will make the application section status change to "HANDLED".
    for option in reservation_unit_options:
        option.is_locked = True
