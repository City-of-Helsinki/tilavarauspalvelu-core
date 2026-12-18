from typing import TYPE_CHECKING

import pytest

from tilavarauspalvelu.enums import Weekday
from utils.date_utils import local_start_of_day

from tests.factories import ApplicationFactory, ReservationUnitOptionFactory, UserFactory

from .helpers import REJECT_MUTATION

if TYPE_CHECKING:
    from tests.helpers import GraphQLClient

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


def test_application__reject_all_options(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_in_status_in_allocation()
    section = application.application_sections.get()
    option = section.reservation_unit_options.get()
    assert option.is_rejected is False

    graphql.login_with_superuser()
    response = graphql(REJECT_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is False, response

    option.refresh_from_db()
    assert option.is_rejected is True


def test_application__reject_all_options__has_allocations(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_in_status_in_allocation(
        application_sections__reservation_unit_options__is_rejected=False,
        application_sections__reservation_unit_options__allocated_time_slots__day_of_the_week=Weekday.MONDAY,
    )
    section = application.application_sections.get()
    option = section.reservation_unit_options.get()
    assert option.is_rejected is False
    assert option.allocated_time_slots.exists()

    graphql.login_with_superuser()
    response = graphql(REJECT_MUTATION, input_data={"pk": application.pk})

    assert response.error_message() == "Mutation was unsuccessful.", response
    assert response.field_error_messages() == [
        "Application has allocated time slots and cannot be rejected.",
    ]


def test_application__reject_all_options__round_handled(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_in_status_in_allocation(
        application_round__handled_at=local_start_of_day(),
    )
    option = application.application_sections.get().reservation_unit_options.get()

    graphql.login_with_superuser()
    response = graphql(REJECT_MUTATION, input_data={"pk": application.pk})

    assert response.field_error_messages() == ["Application round is not in allocation status."]

    option.refresh_from_db()
    assert option.is_rejected is False


def test_application__reject_all_options__round_results_sent(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_in_status_in_allocation(
        application_round__sent_at=local_start_of_day(),
    )
    option = application.application_sections.get().reservation_unit_options.get()

    graphql.login_with_superuser()
    response = graphql(REJECT_MUTATION, input_data={"pk": application.pk})

    assert response.field_error_messages() == ["Application round is not in allocation status."]

    option.refresh_from_db()
    assert option.is_rejected is False


def test_application__reject_all_options__general_admin(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_in_status_in_allocation()
    option = application.application_sections.get().reservation_unit_options.get()

    admin = UserFactory.create_with_general_role()
    graphql.force_login(admin)

    response = graphql(REJECT_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is False

    option.refresh_from_db()
    assert option.is_rejected is True


def test_application__reject_all_options__unit_admin(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_in_status_in_allocation()

    option = application.application_sections.get().reservation_unit_options.get()
    admin = UserFactory.create_with_unit_role(units=[option.reservation_unit.unit])
    graphql.force_login(admin)

    response = graphql(REJECT_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is False

    option.refresh_from_db()
    assert option.is_rejected is True


def test_application__reject_all_options__unit_admin__no_permission_for_all_units(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_in_status_in_allocation()
    section = application.application_sections.get()

    ReservationUnitOptionFactory.create(application_section=section)

    first_option = section.reservation_unit_options.first()
    assert first_option is not None
    unit = first_option.reservation_unit.unit
    admin = UserFactory.create_with_unit_role(units=[unit])
    graphql.force_login(admin)

    response = graphql(REJECT_MUTATION, input_data={"pk": application.pk})

    assert response.error_message() == "No permission to update."


def test_application__reject_all_options__unit_admin__has_permission_for_all_units(graphql: GraphQLClient) -> None:
    application = ApplicationFactory.create_in_status_in_allocation()
    section = application.application_sections.get()

    option_1 = section.reservation_unit_options.get()
    option_2 = ReservationUnitOptionFactory.create(application_section=section)

    unit_1 = option_1.reservation_unit.unit
    unit_2 = option_2.reservation_unit.unit

    admin = UserFactory.create_with_unit_role(units=[unit_1, unit_2])
    graphql.force_login(admin)

    response = graphql(REJECT_MUTATION, input_data={"pk": application.pk})

    assert response.has_errors is False, response.errors

    option_1.refresh_from_db()
    option_2.refresh_from_db()
    assert option_1.is_rejected is True
    assert option_2.is_rejected is True
