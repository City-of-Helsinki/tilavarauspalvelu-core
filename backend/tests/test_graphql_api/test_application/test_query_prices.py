from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
from graphql_relay import to_global_id

from tilavarauspalvelu.enums import ReservationStateChoice, UserRoleChoice
from tilavarauspalvelu.models import ReservationSeries
from utils.date_utils import local_datetime

from tests.factories import (
    ApplicationFactory,
    ApplicationSectionFactory,
    RejectedOccurrenceFactory,
    ReservationFactory,
    ReservationSeriesFactory,
    UnitGroupFactory,
    UserFactory,
)
from tests.test_graphql_api.test_allocated_time_slot.helpers import allocations_query
from tests.test_graphql_api.test_application_section.helpers import section_query, sections_query
from tests.test_graphql_api.test_rejected_occurrence.helpers import rejected_occurrence_query
from tests.test_graphql_api.test_reservation.helpers import reservations_query
from tests.test_graphql_api.test_reservation_series.helpers import reservation_series_many_query

from .helpers import applications_query

if TYPE_CHECKING:
    from tilavarauspalvelu.models import Application, ApplicationSection, Unit, User

    from tests.helpers import GraphQLClient

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


FIELDS = "totalPrice requiresConfirmation applicationSections { name totalPrice }"


# ── Helpers ──


def add_section_with_prices(application: Application, *, name: str, amounts: list[Decimal]) -> ApplicationSection:
    section = ApplicationSectionFactory.create(application=application, name=name)
    series = ReservationSeriesFactory.create(allocated_time_slot__reservation_unit_option__application_section=section)
    for amount in amounts:
        ReservationFactory.create(
            reservation_series=series,
            state=ReservationStateChoice.CONFIRMED,
            price_lines__amount=amount,
        )
    return section


def create_handled_application(*, user: User) -> Application:
    application = ApplicationFactory.create_in_status_handled_no_sections(user=user)
    add_section_with_prices(application, name="Kevät", amounts=[Decimal(10), Decimal(20)])
    add_section_with_prices(application, name="Syksy", amounts=[Decimal(5)])
    return application


def unit_of_section(application: Application, *, name: str) -> Unit:
    section = application.application_sections.get(name=name)
    option = section.reservation_unit_options.get()
    return option.reservation_unit.unit


def move_section_to_unit(application: Application, *, name: str, unit: Unit) -> None:
    section = application.application_sections.get(name=name)
    option = section.reservation_unit_options.get()
    reservation_unit = option.reservation_unit
    reservation_unit.unit = unit
    reservation_unit.save(update_fields=["unit"])


def move_series_to_unit(application: Application, *, unit: Unit) -> None:
    all_series = ReservationSeries.objects.filter(
        allocated_time_slot__reservation_unit_option__application_section__application=application,
    )
    for series in all_series:
        series.reservation_unit.unit = unit
        series.reservation_unit.save(update_fields=["unit"])
        series.reservations.update(reservation_unit=series.reservation_unit)


def send_results(application: Application) -> None:
    application_round = application.application_round
    application_round.sent_at = local_datetime()
    application_round.save(update_fields=["sent_at"])


# ── Prices ──


def test_application__query__prices(graphql: GraphQLClient) -> None:
    create_handled_application(user=UserFactory.create())

    graphql.login_with_superuser()
    response = graphql(applications_query(fields=FIELDS))

    assert response.has_errors is False, response.errors
    assert response.node(0) == {
        "totalPrice": "35.00",
        "requiresConfirmation": True,
        "applicationSections": [
            {"name": "Kevät", "totalPrice": "30.00"},
            {"name": "Syksy", "totalPrice": "5.00"},
        ],
    }


def test_application__query__prices_skip_reservations_that_are_not_going_to_occur(graphql: GraphQLClient) -> None:
    application = create_handled_application(user=UserFactory.create())
    section = application.application_sections.get(name="Syksy")
    series = ReservationSeriesFactory.create(allocated_time_slot__reservation_unit_option__application_section=section)
    ReservationFactory.create(
        reservation_series=series,
        state=ReservationStateChoice.CANCELLED,
        price_lines__amount=Decimal(100),
    )

    graphql.login_with_superuser()
    response = graphql(applications_query(fields=FIELDS))

    assert response.has_errors is False, response.errors
    assert response.node(0) == {
        "totalPrice": "35.00",
        "requiresConfirmation": True,
        "applicationSections": [
            {"name": "Kevät", "totalPrice": "30.00"},
            {"name": "Syksy", "totalPrice": "5.00"},
        ],
    }


def test_application__query__free_application_does_not_require_confirmation(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_in_status_handled_no_sections()
    add_section_with_prices(application, name="Kevät", amounts=[Decimal(0)])
    ApplicationSectionFactory.create(application=application, name="Syksy")

    graphql.login_with_superuser()
    response = graphql(applications_query(fields=FIELDS))

    assert response.has_errors is False, response.errors
    assert response.node(0) == {
        "totalPrice": "0.00",
        "requiresConfirmation": False,
        "applicationSections": [
            {"name": "Kevät", "totalPrice": "0.00"},
            {"name": "Syksy", "totalPrice": "0.00"},
        ],
    }


def test_application__query__override_amount_replaces_amount(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_in_status_handled_no_sections()
    section = ApplicationSectionFactory.create(application=application, name="Kevät")
    series = ReservationSeriesFactory.create(allocated_time_slot__reservation_unit_option__application_section=section)
    ReservationFactory.create(
        reservation_series=series,
        state=ReservationStateChoice.CONFIRMED,
        price_lines__amount=Decimal(10),
        price_lines__override_amount=Decimal(0),
    )

    graphql.login_with_superuser()
    response = graphql(applications_query(fields=FIELDS))

    assert response.has_errors is False, response.errors
    assert response.node(0) == {
        "totalPrice": "0.00",
        "requiresConfirmation": False,
        "applicationSections": [
            {"name": "Kevät", "totalPrice": "0.00"},
        ],
    }


# ── Permissions ──


def test_application__query__prices__staff_sees_before_results_are_sent(graphql: GraphQLClient) -> None:
    create_handled_application(user=UserFactory.create())

    graphql.login_user_with_role(role=UserRoleChoice.HANDLER)
    response = graphql(applications_query(fields=FIELDS))

    assert response.has_errors is False, response.errors
    assert response.node(0) == {
        "totalPrice": "35.00",
        "requiresConfirmation": True,
        "applicationSections": [
            {"name": "Kevät", "totalPrice": "30.00"},
            {"name": "Syksy", "totalPrice": "5.00"},
        ],
    }


def test_application__query__prices__applicant_does_not_see_before_results_are_sent(graphql: GraphQLClient) -> None:
    user = graphql.login_with_regular_user()
    create_handled_application(user=user)

    response = graphql(applications_query(fields=FIELDS))

    assert response.has_errors is False, response.errors
    assert response.node(0) == {
        "totalPrice": None,
        "requiresConfirmation": None,
        "applicationSections": [
            {"name": "Kevät", "totalPrice": None},
            {"name": "Syksy", "totalPrice": None},
        ],
    }


def test_application__query__prices__applicant_sees_after_results_are_sent(graphql: GraphQLClient) -> None:
    user = graphql.login_with_regular_user()
    application = create_handled_application(user=user)
    send_results(application)

    response = graphql(applications_query(fields=FIELDS))

    assert response.has_errors is False, response.errors
    assert response.node(0) == {
        "totalPrice": "35.00",
        "requiresConfirmation": True,
        "applicationSections": [
            {"name": "Kevät", "totalPrice": "30.00"},
            {"name": "Syksy", "totalPrice": "5.00"},
        ],
    }


def test_application__query__section_price__applicant_does_not_see_before_results_are_sent(
    graphql: GraphQLClient,
) -> None:
    user = graphql.login_with_regular_user()
    application = create_handled_application(user=user)
    section = application.application_sections.get(name="Kevät")

    global_id = to_global_id("ApplicationSectionNode", section.pk)
    response = graphql(section_query(fields="name totalPrice", id=global_id))

    assert response.has_errors is False, response.errors
    assert response.first_query_object == {"name": "Kevät", "totalPrice": None}


def test_application__query__section_price__applicant_sees_after_results_are_sent(graphql: GraphQLClient) -> None:
    user = graphql.login_with_regular_user()
    application = create_handled_application(user=user)
    section = application.application_sections.get(name="Kevät")
    send_results(application)

    global_id = to_global_id("ApplicationSectionNode", section.pk)
    response = graphql(section_query(fields="name totalPrice", id=global_id))

    assert response.has_errors is False, response.errors
    assert response.first_query_object == {"name": "Kevät", "totalPrice": "30.00"}


def test_application__query__prices__unit_staff_sees_before_results_are_sent(graphql: GraphQLClient) -> None:
    application = create_handled_application(user=UserFactory.create())
    unit = unit_of_section(application, name="Kevät")
    staff_user = UserFactory.create_with_unit_role(units=[unit], role=UserRoleChoice.HANDLER)
    graphql.force_login(staff_user)

    response = graphql(applications_query(fields=FIELDS))

    assert response.has_errors is False, response.errors
    assert response.node(0) == {
        "totalPrice": "35.00",
        "requiresConfirmation": True,
        "applicationSections": [
            {"name": "Kevät", "totalPrice": "30.00"},
        ],
    }


def test_application__query__prices__unit_group_staff_sees_before_results_are_sent(graphql: GraphQLClient) -> None:
    application = create_handled_application(user=UserFactory.create())
    unit = unit_of_section(application, name="Kevät")
    unit_group = UnitGroupFactory.create(units=[unit])
    staff_user = UserFactory.create_with_unit_role(unit_groups=[unit_group], role=UserRoleChoice.HANDLER)
    graphql.force_login(staff_user)

    response = graphql(sections_query(fields="name totalPrice"))

    assert response.has_errors is False, response.errors
    assert len(response.edges) == 1
    assert response.node(0) == {"name": "Kevät", "totalPrice": "30.00"}


def test_application__query__section_price__unit_staff_sees_through_allocation(graphql: GraphQLClient) -> None:
    application = create_handled_application(user=UserFactory.create())
    unit = unit_of_section(application, name="Kevät")
    staff_user = UserFactory.create_with_unit_role(units=[unit], role=UserRoleChoice.HANDLER)
    graphql.force_login(staff_user)

    fields = "reservationUnitOption { applicationSection { name totalPrice } }"
    response = graphql(allocations_query(fields=fields))

    assert response.has_errors is False, response.errors
    assert len(response.edges) == 1
    assert response.node(0) == {
        "reservationUnitOption": {"applicationSection": {"name": "Kevät", "totalPrice": "30.00"}},
    }


# ── Query counts ──


def test_application__query__prices_of_many_applications_do_not_grow_queries(graphql: GraphQLClient) -> None:
    first_application = create_handled_application(user=UserFactory.create())
    unit = unit_of_section(first_application, name="Kevät")
    staff_user = UserFactory.create_with_unit_role(units=[unit], role=UserRoleChoice.HANDLER)
    graphql.force_login(staff_user)

    response = graphql(applications_query(fields=FIELDS))
    assert response.has_errors is False, response.errors
    response.assert_query_count(12)

    for _ in range(2):
        application = create_handled_application(user=UserFactory.create())
        move_section_to_unit(application, name="Kevät", unit=unit)

    response = graphql(applications_query(fields=FIELDS))
    assert response.has_errors is False, response.errors
    assert len(response.edges) == 3
    response.assert_query_count(12)


def test_application__query__section_prices_of_many_sections_do_not_grow_queries(graphql: GraphQLClient) -> None:
    first_application = create_handled_application(user=UserFactory.create())
    unit = unit_of_section(first_application, name="Kevät")
    staff_user = UserFactory.create_with_unit_role(units=[unit], role=UserRoleChoice.HANDLER)
    graphql.force_login(staff_user)

    response = graphql(sections_query(fields="name totalPrice application { pk }"))
    assert response.has_errors is False, response.errors
    response.assert_query_count(9)

    for _ in range(2):
        application = create_handled_application(user=UserFactory.create())
        move_section_to_unit(application, name="Kevät", unit=unit)

    response = graphql(sections_query(fields="name totalPrice application { pk }"))
    assert response.has_errors is False, response.errors
    assert len(response.edges) == 3
    response.assert_query_count(9)


def test_application__query__units_of_many_allocations_do_not_grow_queries(graphql: GraphQLClient) -> None:
    first_application = create_handled_application(user=UserFactory.create())
    unit = unit_of_section(first_application, name="Kevät")
    staff_user = UserFactory.create_with_unit_role(units=[unit], role=UserRoleChoice.HANDLER)
    graphql.force_login(staff_user)

    # The application is joined to the allocation. The permission check of the working memo reads its units.
    query = allocations_query(fields="reservationUnitOption { applicationSection { application { workingMemo } } }")
    response = graphql(query)
    assert response.has_errors is False, response.errors
    assert len(response.edges) == 1
    query_count = len(response.queries)

    for _ in range(2):
        application = create_handled_application(user=UserFactory.create())
        move_section_to_unit(application, name="Kevät", unit=unit)

    response = graphql(query)
    assert response.has_errors is False, response.errors
    assert len(response.edges) == 3
    response.assert_query_count(query_count)


def test_application__query__units_of_many_reservation_series_do_not_grow_queries(graphql: GraphQLClient) -> None:
    first_application = create_handled_application(user=UserFactory.create())
    unit = unit_of_section(first_application, name="Kevät")
    staff_user = UserFactory.create_with_unit_role(units=[unit], role=UserRoleChoice.HANDLER)
    graphql.force_login(staff_user)

    fields = """
        allocatedTimeSlot { reservationUnitOption { applicationSection { application { workingMemo } } } }
    """
    query = reservation_series_many_query(fields=fields)
    move_series_to_unit(first_application, unit=unit)
    response = graphql(query)
    assert response.has_errors is False, response.errors
    assert len(response.edges) == 2
    query_count = len(response.queries)

    for _ in range(2):
        application = create_handled_application(user=UserFactory.create())
        move_section_to_unit(application, name="Kevät", unit=unit)
        move_series_to_unit(application, unit=unit)

    response = graphql(query)
    assert response.has_errors is False, response.errors
    assert len(response.edges) == 6
    response.assert_query_count(query_count)


def test_application__query__units_of_many_reservations_do_not_grow_queries(graphql: GraphQLClient) -> None:
    first_application = create_handled_application(user=UserFactory.create())
    unit = unit_of_section(first_application, name="Kevät")
    staff_user = UserFactory.create_with_unit_role(units=[unit], role=UserRoleChoice.HANDLER)
    graphql.force_login(staff_user)

    fields = """
        reservationSeries {
            allocatedTimeSlot { reservationUnitOption { applicationSection { application { workingMemo } } } }
        }
    """
    query = reservations_query(fields=fields)
    move_series_to_unit(first_application, unit=unit)
    response = graphql(query)
    assert response.has_errors is False, response.errors
    assert len(response.edges) == 3
    query_count = len(response.queries)

    for _ in range(2):
        application = create_handled_application(user=UserFactory.create())
        move_section_to_unit(application, name="Kevät", unit=unit)
        move_series_to_unit(application, unit=unit)

    response = graphql(query)
    assert response.has_errors is False, response.errors
    assert len(response.edges) == 9
    assert all(edge["node"]["reservationSeries"] is not None for edge in response.edges)
    response.assert_query_count(query_count)


def test_application__query__units_of_many_rejected_occurrences_are_loaded_once(graphql: GraphQLClient) -> None:
    first_application = create_handled_application(user=UserFactory.create())
    unit = unit_of_section(first_application, name="Kevät")
    second_application = create_handled_application(user=UserFactory.create())
    move_section_to_unit(second_application, name="Kevät", unit=unit)

    for application in (first_application, second_application):
        section = application.application_sections.get(name="Kevät")
        option = section.reservation_unit_options.get()
        series = option.allocated_time_slots.get().reservation_series
        series.reservation_unit = option.reservation_unit
        series.save(update_fields=["reservation_unit"])
        RejectedOccurrenceFactory.create(reservation_series=series)

    staff_user = UserFactory.create_with_unit_role(units=[unit], role=UserRoleChoice.HANDLER)
    graphql.force_login(staff_user)

    fields = """
        reservationSeries {
            allocatedTimeSlot { reservationUnitOption { applicationSection { application { workingMemo } } } }
        }
    """
    response = graphql(rejected_occurrence_query(fields=fields))

    assert response.has_errors is False, response.errors
    assert len(response.edges) == 2
    unit_queries = [
        query
        for query in response.queries
        if 'FROM "unit"' in query and '"application_section"."application_id"' in query
    ]
    assert len(unit_queries) == 1, response.query_log
