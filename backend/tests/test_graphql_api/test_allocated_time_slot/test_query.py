from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from graphene_django_extensions.testing import build_query

from tilavarauspalvelu.enums import UserRoleChoice
from tilavarauspalvelu.models import ReservationUnitHierarchy

from tests.factories import (
    AllocatedTimeSlotFactory,
    ReservationSeriesFactory,
    ReservationUnitFactory,
    SpaceFactory,
    UserFactory,
)

from .helpers import allocations_query

if TYPE_CHECKING:
    from tests.helpers import GraphQLClient

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


def test_allocated_time_slot__query__all_fields(graphql: GraphQLClient) -> None:
    # given:
    # - There is an allocated time slot
    allocation = AllocatedTimeSlotFactory.create()
    ReservationSeriesFactory.create(allocated_time_slot=allocation)
    graphql.login_with_superuser()

    fields = """
        pk
        dayOfTheWeek
        beginTime
        endTime
        reservationUnitOption {
            pk
            preferredOrder
            isLocked
            isRejected
            reservationUnit {
                pk
                nameFi
            }
        }
        reservationSeries {
            pk
            name
            reservations {
                pk
            }
        }
    """

    # when:
    # - User tries to search all fields for allocations
    query = allocations_query(fields=fields)
    response = graphql(query)

    # then:
    # - The response contains the selected fields from the allocated time slots
    assert len(response.edges) == 1
    assert response.node(0) == {
        "pk": allocation.pk,
        "dayOfTheWeek": allocation.day_of_the_week,
        "beginTime": allocation.begin_time.isoformat(),
        "endTime": allocation.end_time.isoformat(),
        "reservationUnitOption": {
            "pk": allocation.reservation_unit_option.pk,
            "preferredOrder": allocation.reservation_unit_option.preferred_order,
            "isLocked": allocation.reservation_unit_option.is_locked,
            "isRejected": allocation.reservation_unit_option.is_rejected,
            "reservationUnit": {
                "pk": allocation.reservation_unit_option.reservation_unit.pk,
                "nameFi": allocation.reservation_unit_option.reservation_unit.name,
            },
        },
        "reservationSeries": {
            "pk": allocation.reservation_series.pk,
            "name": allocation.reservation_series.name,
            "reservations": [],
        },
    }


def test_allocated_time_slot__query__affecting_reservation_unit(graphql: GraphQLClient) -> None:
    # given:
    # - There is a timeslot in the system
    space = SpaceFactory.create()
    reservation_unit = ReservationUnitFactory.create(spaces=[space])
    allocation = AllocatedTimeSlotFactory.create(reservation_unit_option__reservation_unit=reservation_unit)
    AllocatedTimeSlotFactory.create()
    ReservationUnitHierarchy.refresh()

    graphql.login_with_superuser()

    fields = """
        pk
        dayOfTheWeek
        beginTime
        endTime
    """

    # when:
    # - User tries to query timeslots that affect the given reservation unit
    query = build_query(
        "affectingAllocatedTimeSlots",
        fields=fields,
        reservation_unit=allocation.reservation_unit_option.reservation_unit.pk,
        begin_date=allocation.reservation_unit_option.application_section.reservations_begin_date.isoformat(),
        end_date=allocation.reservation_unit_option.application_section.reservations_end_date.isoformat(),
    )
    response = graphql(query)

    # then:
    # - The response contains the allocations that affect the given reservation unit
    assert len(response.first_query_object) == 1
    assert response.first_query_object[0] == {
        "pk": allocation.pk,
        "dayOfTheWeek": allocation.day_of_the_week,
        "beginTime": allocation.begin_time.isoformat(),
        "endTime": allocation.end_time.isoformat(),
    }


def test_allocated_time_slot__query__affecting_reservation_unit__unit_staff_sees_other_units(
    graphql: GraphQLClient,
) -> None:
    space = SpaceFactory.create()
    own_reservation_unit = ReservationUnitFactory.create(spaces=[space])
    other_reservation_unit = ReservationUnitFactory.create(spaces=[space])
    allocation = AllocatedTimeSlotFactory.create(reservation_unit_option__reservation_unit=other_reservation_unit)
    ReservationUnitHierarchy.refresh()

    staff_user = UserFactory.create_with_unit_role(units=[own_reservation_unit.unit], role=UserRoleChoice.HANDLER)
    graphql.force_login(staff_user)

    section = allocation.reservation_unit_option.application_section
    query = build_query(
        "affectingAllocatedTimeSlots",
        fields="pk",
        reservation_unit=own_reservation_unit.pk,
        begin_date=section.reservations_begin_date.isoformat(),
        end_date=section.reservations_end_date.isoformat(),
    )
    response = graphql(query)

    assert response.has_errors is False, response.errors
    assert response.first_query_object == [{"pk": allocation.pk}]


def test_allocated_time_slot__query__affecting_reservation_unit__user_without_role(graphql: GraphQLClient) -> None:
    space = SpaceFactory.create()
    own_reservation_unit = ReservationUnitFactory.create(spaces=[space])
    other_reservation_unit = ReservationUnitFactory.create(spaces=[space])
    allocation = AllocatedTimeSlotFactory.create(reservation_unit_option__reservation_unit=other_reservation_unit)
    ReservationUnitHierarchy.refresh()

    graphql.login_with_regular_user()

    section = allocation.reservation_unit_option.application_section
    query = build_query(
        "affectingAllocatedTimeSlots",
        fields="pk",
        reservation_unit=own_reservation_unit.pk,
        begin_date=section.reservations_begin_date.isoformat(),
        end_date=section.reservations_end_date.isoformat(),
    )
    response = graphql(query)

    assert response.has_errors is False, response.errors
    assert response.first_query_object == []
