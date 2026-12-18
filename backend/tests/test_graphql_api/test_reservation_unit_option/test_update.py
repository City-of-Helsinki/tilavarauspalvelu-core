from typing import TYPE_CHECKING

import pytest

from tilavarauspalvelu.enums import Weekday
from utils.date_utils import local_start_of_day

from tests.factories import ApplicationSectionFactory

from .helpers import UPDATE_MUTATION

if TYPE_CHECKING:
    from tests.helpers import GraphQLClient

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


# ── Lock ──


def test_reservation_unit_option__update__is_locked(graphql: GraphQLClient) -> None:
    section = ApplicationSectionFactory.create_in_status_in_allocation()
    option = section.reservation_unit_options.get()

    graphql.login_with_superuser()
    response = graphql(UPDATE_MUTATION, input_data={"pk": option.pk, "isLocked": True})

    assert response.has_errors is False, response

    option.refresh_from_db()
    assert option.is_locked is True


def test_reservation_unit_option__update__is_locked__round_handled(graphql: GraphQLClient) -> None:
    section = ApplicationSectionFactory.create_in_status_in_allocation(
        application__application_round__handled_at=local_start_of_day(),
    )
    option = section.reservation_unit_options.get()

    graphql.login_with_superuser()
    response = graphql(UPDATE_MUTATION, input_data={"pk": option.pk, "isLocked": True})

    assert response.field_error_messages() == ["Application round is not in allocation status."]

    option.refresh_from_db()
    assert option.is_locked is False


def test_reservation_unit_option__update__is_locked__round_results_sent(graphql: GraphQLClient) -> None:
    section = ApplicationSectionFactory.create_in_status_in_allocation(
        application__application_round__sent_at=local_start_of_day(),
    )
    option = section.reservation_unit_options.get()

    graphql.login_with_superuser()
    response = graphql(UPDATE_MUTATION, input_data={"pk": option.pk, "isLocked": True})

    assert response.field_error_messages() == ["Application round is not in allocation status."]

    option.refresh_from_db()
    assert option.is_locked is False


# ── Reject ──


def test_reservation_unit_option__update__is_rejected(graphql: GraphQLClient) -> None:
    section = ApplicationSectionFactory.create_in_status_in_allocation()
    option = section.reservation_unit_options.get()

    graphql.login_with_superuser()
    response = graphql(UPDATE_MUTATION, input_data={"pk": option.pk, "isRejected": True})

    assert response.has_errors is False, response

    option.refresh_from_db()
    assert option.is_rejected is True


def test_reservation_unit_option__update__is_rejected__has_allocations(graphql: GraphQLClient) -> None:
    section = ApplicationSectionFactory.create_in_status_in_allocation(
        reservation_unit_options__allocated_time_slots__day_of_the_week=Weekday.MONDAY,
    )
    option = section.reservation_unit_options.get()

    graphql.login_with_superuser()
    response = graphql(UPDATE_MUTATION, input_data={"pk": option.pk, "isRejected": True})

    assert response.field_error_messages("isRejected") == ["Cannot reject a reservation unit option with allocations"]

    option.refresh_from_db()
    assert option.is_rejected is False


def test_reservation_unit_option__update__is_rejected__round_handled(graphql: GraphQLClient) -> None:
    section = ApplicationSectionFactory.create_in_status_in_allocation(
        application__application_round__handled_at=local_start_of_day(),
    )
    option = section.reservation_unit_options.get()

    graphql.login_with_superuser()
    response = graphql(UPDATE_MUTATION, input_data={"pk": option.pk, "isRejected": True})

    assert response.field_error_messages() == ["Application round is not in allocation status."]

    option.refresh_from_db()
    assert option.is_rejected is False


def test_reservation_unit_option__update__is_rejected__round_results_sent(graphql: GraphQLClient) -> None:
    section = ApplicationSectionFactory.create_in_status_in_allocation(
        application__application_round__sent_at=local_start_of_day(),
    )
    option = section.reservation_unit_options.get()

    graphql.login_with_superuser()
    response = graphql(UPDATE_MUTATION, input_data={"pk": option.pk, "isRejected": True})

    assert response.field_error_messages() == ["Application round is not in allocation status."]

    option.refresh_from_db()
    assert option.is_rejected is False


# ── Restore ──


def test_reservation_unit_option__update__restore(graphql: GraphQLClient) -> None:
    section = ApplicationSectionFactory.create_in_status_in_allocation(
        reservation_unit_options__is_rejected=True,
    )
    option = section.reservation_unit_options.get()

    graphql.login_with_superuser()
    response = graphql(UPDATE_MUTATION, input_data={"pk": option.pk, "isRejected": False})

    assert response.has_errors is False, response

    option.refresh_from_db()
    assert option.is_rejected is False


def test_reservation_unit_option__update__restore__round_handled(graphql: GraphQLClient) -> None:
    section = ApplicationSectionFactory.create_in_status_in_allocation(
        application__application_round__handled_at=local_start_of_day(),
        reservation_unit_options__is_rejected=True,
    )
    option = section.reservation_unit_options.get()

    graphql.login_with_superuser()
    response = graphql(UPDATE_MUTATION, input_data={"pk": option.pk, "isRejected": False})

    assert response.field_error_messages() == ["Application round is not in allocation status."]

    option.refresh_from_db()
    assert option.is_rejected is True


def test_reservation_unit_option__update__restore__round_results_sent(graphql: GraphQLClient) -> None:
    section = ApplicationSectionFactory.create_in_status_in_allocation(
        application__application_round__sent_at=local_start_of_day(),
        reservation_unit_options__is_rejected=True,
    )
    option = section.reservation_unit_options.get()

    graphql.login_with_superuser()
    response = graphql(UPDATE_MUTATION, input_data={"pk": option.pk, "isRejected": False})

    assert response.field_error_messages() == ["Application round is not in allocation status."]

    option.refresh_from_db()
    assert option.is_rejected is True
