from __future__ import annotations

import datetime
from contextlib import contextmanager
from decimal import Decimal
from typing import TYPE_CHECKING
from unittest.mock import patch

import pytest

from tilavarauspalvelu.enums import ApplicationRoundStatusChoice
from utils.date_utils import local_datetime

from tests.factories import (
    ApplicationFactory,
    ApplicationRoundFactory,
    PaymentMerchantFactory,
    PriceComponentFactory,
    PricingGroupFactory,
    ReservationUnitFactory,
    ReservationUnitPricingGroupFactory,
)
from tests.test_graphql_api.test_application_round.helpers import SET_RESULTS_SENT_MUTATION

if TYPE_CHECKING:
    from collections.abc import Generator
    from unittest.mock import NonCallableMock

    from tilavarauspalvelu.models import ReservationUnit

    from tests.helpers import GraphQLClient

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


# ── Helpers ──


@contextmanager
def mock_send_application_handled_email_task() -> Generator[NonCallableMock]:
    from tilavarauspalvelu.tasks import send_application_handled_email_task

    path = "tilavarauspalvelu.api.graphql.types.application_round.serializers."
    path += send_application_handled_email_task.__name__
    path += ".delay"

    with patch(path) as mock:
        yield mock


def create_unit_with_price(amount: Decimal) -> ReservationUnit:
    pricing_group = PricingGroupFactory.create()
    PriceComponentFactory.create(pricing_group=pricing_group, valid_from=datetime.date(2021, 1, 1), amount=amount)

    reservation_unit = ReservationUnitFactory.create()
    ReservationUnitPricingGroupFactory.create(
        reservation_unit=reservation_unit,
        pricing_group=pricing_group,
        begins=datetime.date(2021, 1, 1),
    )
    return reservation_unit


# ── Results sent ──


def test_application_round__set_results_sent(graphql: GraphQLClient) -> None:
    application_round = ApplicationRoundFactory.create_in_status_handled()
    ApplicationFactory.create_in_status_handled(application_round=application_round)

    data = {"pk": application_round.pk}

    graphql.login_with_superuser()

    with mock_send_application_handled_email_task() as mock:
        response = graphql(SET_RESULTS_SENT_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    application_round.refresh_from_db()
    assert application_round.status == ApplicationRoundStatusChoice.RESULTS_SENT

    assert mock.call_count == 1


def test_application_round__set_results_sent__not_handled(graphql: GraphQLClient) -> None:
    application_round = ApplicationRoundFactory.create_in_status_in_allocation()
    ApplicationFactory.create_in_status_handled(application_round=application_round)

    data = {"pk": application_round.pk}

    graphql.login_with_superuser()

    with mock_send_application_handled_email_task() as mock:
        response = graphql(SET_RESULTS_SENT_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == ["Application round is not in handled status."]

    application_round.refresh_from_db()
    assert application_round.status == ApplicationRoundStatusChoice.IN_ALLOCATION

    assert mock.call_count == 0


# ── Paid application rounds ──


def test_application_round__set_results_sent__paid_round(graphql: GraphQLClient) -> None:
    reservation_unit = create_unit_with_price(amount=Decimal(10))
    application_round = ApplicationRoundFactory.create_in_status_handled(
        reservation_units=[reservation_unit],
        confirmation_deadline=local_datetime() + datetime.timedelta(days=14),
        subscription_merchant=PaymentMerchantFactory.create(),
    )
    ApplicationFactory.create_in_status_handled(application_round=application_round)

    data = {"pk": application_round.pk}

    graphql.login_with_superuser()

    with mock_send_application_handled_email_task() as mock:
        response = graphql(SET_RESULTS_SENT_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    application_round.refresh_from_db()
    assert application_round.status == ApplicationRoundStatusChoice.RESULTS_SENT

    assert mock.call_count == 1


def test_application_round__set_results_sent__free_round_needs_no_deadline_or_merchant(graphql: GraphQLClient) -> None:
    reservation_unit = create_unit_with_price(amount=Decimal(0))
    application_round = ApplicationRoundFactory.create_in_status_handled(reservation_units=[reservation_unit])
    ApplicationFactory.create_in_status_handled(application_round=application_round)

    data = {"pk": application_round.pk}

    graphql.login_with_superuser()

    with mock_send_application_handled_email_task() as mock:
        response = graphql(SET_RESULTS_SENT_MUTATION, input_data=data)

    assert response.has_errors is False, response.errors

    application_round.refresh_from_db()
    assert application_round.status == ApplicationRoundStatusChoice.RESULTS_SENT

    assert mock.call_count == 1


def test_application_round__set_results_sent__paid_round_without_deadline_and_merchant(graphql: GraphQLClient) -> None:
    reservation_unit = create_unit_with_price(amount=Decimal(10))
    application_round = ApplicationRoundFactory.create_in_status_handled(reservation_units=[reservation_unit])
    ApplicationFactory.create_in_status_handled(application_round=application_round)

    data = {"pk": application_round.pk}

    graphql.login_with_superuser()

    with mock_send_application_handled_email_task() as mock:
        response = graphql(SET_RESULTS_SENT_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == [
        "Application round has paid reservation units but no confirmation deadline.",
        "Application round has paid reservation units but no subscription merchant.",
    ]

    application_round.refresh_from_db()
    assert application_round.status == ApplicationRoundStatusChoice.HANDLED

    assert mock.call_count == 0


def test_application_round__set_results_sent__paid_round_with_passed_deadline(graphql: GraphQLClient) -> None:
    reservation_unit = create_unit_with_price(amount=Decimal(10))
    application_round = ApplicationRoundFactory.create_in_status_handled(
        reservation_units=[reservation_unit],
        confirmation_deadline=local_datetime() - datetime.timedelta(minutes=1),
        subscription_merchant=PaymentMerchantFactory.create(),
    )
    ApplicationFactory.create_in_status_handled(application_round=application_round)

    data = {"pk": application_round.pk}

    graphql.login_with_superuser()

    with mock_send_application_handled_email_task() as mock:
        response = graphql(SET_RESULTS_SENT_MUTATION, input_data=data)

    assert response.error_message() == "Mutation was unsuccessful."
    assert response.field_error_messages() == ["The confirmation deadline of the application round has passed."]

    application_round.refresh_from_db()
    assert application_round.status == ApplicationRoundStatusChoice.HANDLED

    assert mock.call_count == 0
