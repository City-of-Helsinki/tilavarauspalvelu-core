from typing import TYPE_CHECKING

import pytest

from tilavarauspalvelu.enums import UserRoleChoice

from tests.factories import (
    AllocatedTimeSlotFactory,
    RejectedOccurrenceFactory,
    ReservationFactory,
    ReservationSeriesFactory,
    ReservationUnitFactory,
    UnitGroupFactory,
    UserFactory,
)
from tests.test_graphql_api.test_allocated_time_slot.helpers import allocations_query
from tests.test_graphql_api.test_rejected_occurrence.helpers import rejected_occurrence_query
from tests.test_graphql_api.test_reservation.helpers import reservations_query

from .helpers import reservation_series_many_query

if TYPE_CHECKING:
    from tilavarauspalvelu.models import ReservationSeries, Unit

    from tests.helpers import GraphQLClient

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


# ── Helpers ──


def create_allocated_series(*, unit: Unit, name: str) -> ReservationSeries:
    reservation_unit = ReservationUnitFactory.create(unit=unit)
    allocation = AllocatedTimeSlotFactory.create(reservation_unit_option__reservation_unit=reservation_unit)
    return ReservationSeriesFactory.create(
        name=name,
        user=UserFactory.create(),
        reservation_unit=reservation_unit,
        allocated_time_slot=allocation,
    )


# ── Visible series ──


def test_reservation_series__query__regular_user__can_only_see_own(graphql: GraphQLClient) -> None:
    user = graphql.login_with_regular_user()

    reservation_series = ReservationSeriesFactory.create(user=user)
    ReservationSeriesFactory.create()

    query = reservation_series_many_query()
    response = graphql(query)

    assert response.has_errors is False

    assert len(response.edges) == 1
    assert response.node(0) == {"pk": reservation_series.pk}


def test_reservation_series__query__general_admin(graphql: GraphQLClient) -> None:
    user = UserFactory.create_with_general_role()
    reservation_series_1 = ReservationSeriesFactory.create(name="1", user=user)
    reservation_series_2 = ReservationSeriesFactory.create(name="2")

    graphql.force_login(user)

    query = reservation_series_many_query()
    response = graphql(query)

    assert response.has_errors is False

    assert len(response.edges) == 2
    assert response.node(0) == {"pk": reservation_series_1.pk}
    assert response.node(1) == {"pk": reservation_series_2.pk}


def test_reservation_series__query__unit_admin(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create()

    user = UserFactory.create_with_unit_role(units=[reservation_unit.unit])
    reservation_series_1 = ReservationSeriesFactory.create(name="1", user=user)
    reservation_series_2 = ReservationSeriesFactory.create(name="2", reservation_unit=reservation_unit)
    reservation_series_3 = ReservationSeriesFactory.create(name="3")

    graphql.force_login(user)

    query = reservation_series_many_query()
    response = graphql(query)

    assert response.has_errors is False

    assert len(response.edges) == 3
    assert response.node(0) == {"pk": reservation_series_1.pk}
    assert response.node(1) == {"pk": reservation_series_2.pk}
    assert response.node(2) == {"pk": reservation_series_3.pk}


# ── Restricted fields ──


def test_reservation_series__query__restricted_fields__only_for_series_of_own_unit(graphql: GraphQLClient) -> None:
    own_series = ReservationSeriesFactory.create(name="1")
    ReservationSeriesFactory.create(name="2")
    user = UserFactory.create_with_unit_role(units=[own_series.reservation_unit.unit], role=UserRoleChoice.VIEWER)

    graphql.force_login(user)
    response = graphql(reservation_series_many_query(fields="name"))

    assert len(response.edges) == 2
    assert response.node(0) == {"name": "1"}
    assert response.node(1) is None
    assert response.error_message("name") == "No permission to access field."


def test_reservation_series__query__restricted_fields__only_for_series_of_own_unit_group(
    graphql: GraphQLClient,
) -> None:
    own_series = ReservationSeriesFactory.create(name="1")
    other_series = ReservationSeriesFactory.create(name="2")
    own_unit_group = UnitGroupFactory.create(units=[own_series.reservation_unit.unit])
    UnitGroupFactory.create(units=[other_series.reservation_unit.unit])
    user = UserFactory.create_with_unit_role(unit_groups=[own_unit_group], role=UserRoleChoice.VIEWER)

    graphql.force_login(user)
    response = graphql(reservation_series_many_query(fields="name"))

    assert len(response.edges) == 2
    assert response.node(0) == {"name": "1"}
    assert response.node(1) is None
    assert response.error_message("name") == "No permission to access field."


def test_reservation_series__query__restricted_fields__own_series_without_role(graphql: GraphQLClient) -> None:
    user = graphql.login_with_regular_user()
    ReservationSeriesFactory.create(name="1", user=user)

    response = graphql(reservation_series_many_query(fields="name user { pk }"))

    assert response.has_errors is False, response.errors
    assert len(response.edges) == 1
    assert response.node(0) == {"name": "1", "user": {"pk": user.pk}}


def test_reservation_series__query__restricted_fields__archived_reservation_unit(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create(is_archived=True)
    allocation = AllocatedTimeSlotFactory.create(reservation_unit_option__reservation_unit=reservation_unit)
    ReservationSeriesFactory.create(name="1", reservation_unit=reservation_unit, allocated_time_slot=allocation)
    user = UserFactory.create_with_unit_role(units=[reservation_unit.unit], role=UserRoleChoice.HANDLER)

    graphql.force_login(user)
    response = graphql(allocations_query(fields="reservationSeries { name }"))

    assert response.has_errors is False, response.errors
    assert len(response.edges) == 1
    assert response.node(0) == {"reservationSeries": {"name": "1"}}


def test_reservation_series__query__restricted_fields__reservation_without_series(graphql: GraphQLClient) -> None:
    series = ReservationSeriesFactory.create(name="1")
    reservation = ReservationFactory.create(reservation_unit=series.reservation_unit, reservation_series=series)
    single_reservation = ReservationFactory.create(reservation_unit=series.reservation_unit)
    user = UserFactory.create_with_unit_role(units=[series.reservation_unit.unit], role=UserRoleChoice.VIEWER)

    graphql.force_login(user)
    response = graphql(reservations_query(fields="pk reservationSeries { name }", order_by="pkAsc"))

    assert response.has_errors is False, response.errors
    assert len(response.edges) == 2
    assert response.node(0) == {"pk": reservation.pk, "reservationSeries": {"name": "1"}}
    assert response.node(1) == {"pk": single_reservation.pk, "reservationSeries": None}


# ── Query counts ──


def test_reservation_series__query__many_series_do_not_grow_queries(graphql: GraphQLClient) -> None:
    unit = ReservationUnitFactory.create().unit
    user = UserFactory.create_with_unit_role(units=[unit], role=UserRoleChoice.VIEWER)
    graphql.force_login(user)
    query = reservation_series_many_query(fields="name description user { pk }")

    create_allocated_series(unit=unit, name="1")
    response = graphql(query)
    assert response.has_errors is False, response.errors
    query_count = len(response.queries)

    create_allocated_series(unit=unit, name="2")
    create_allocated_series(unit=unit, name="3")
    response = graphql(query)

    assert response.has_errors is False, response.errors
    assert [response.node(index)["name"] for index in range(3)] == ["1", "2", "3"]
    response.assert_query_count(query_count)


def test_reservation_series__query__many_allocations_do_not_grow_queries(graphql: GraphQLClient) -> None:
    unit = ReservationUnitFactory.create().unit
    user = UserFactory.create_with_unit_role(units=[unit], role=UserRoleChoice.HANDLER)
    graphql.force_login(user)
    query = allocations_query(fields="reservationSeries { name shouldHaveActiveAccessCode reservations { pk } }")

    create_allocated_series(unit=unit, name="1")
    response = graphql(query)
    assert response.has_errors is False, response.errors
    query_count = len(response.queries)

    create_allocated_series(unit=unit, name="2")
    create_allocated_series(unit=unit, name="3")
    response = graphql(query)

    assert response.has_errors is False, response.errors
    assert [response.node(index)["reservationSeries"]["name"] for index in range(3)] == ["1", "2", "3"]
    response.assert_query_count(query_count)


def test_reservation_series__query__many_rejected_occurrences_do_not_grow_queries(graphql: GraphQLClient) -> None:
    unit = ReservationUnitFactory.create().unit
    user = UserFactory.create_with_unit_role(units=[unit], role=UserRoleChoice.VIEWER)
    graphql.force_login(user)
    query = rejected_occurrence_query(fields="reservationSeries { name allocatedTimeSlot { pk } }")

    first_series = create_allocated_series(unit=unit, name="1")
    RejectedOccurrenceFactory.create(reservation_series=first_series)
    response = graphql(query)
    assert response.has_errors is False, response.errors
    query_count = len(response.queries)

    second_series = create_allocated_series(unit=unit, name="2")
    RejectedOccurrenceFactory.create(reservation_series=second_series)
    third_series = create_allocated_series(unit=unit, name="3")
    RejectedOccurrenceFactory.create(reservation_series=third_series)
    response = graphql(query)

    assert response.has_errors is False, response.errors
    assert [response.node(index)["reservationSeries"]["name"] for index in range(3)] == ["1", "2", "3"]
    response.assert_query_count(query_count)
