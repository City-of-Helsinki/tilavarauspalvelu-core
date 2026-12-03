from __future__ import annotations

import uuid
from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
from freezegun import freeze_time

from tilavarauspalvelu.enums import ApplicationSubscriptionStatus, ReservationStateChoice, UserRoleChoice

from tests.factories import (
    ApplicationSectionFactory,
    ApplicationSubscriptionFactory,
    ReservationFactory,
    ReservationSeriesFactory,
    UserFactory,
)
from tests.factories.application import ApplicationBuilder

from .helpers import applications_query

if TYPE_CHECKING:
    from tilavarauspalvelu.models import Application

    from tests.helpers import GraphQLClient

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


FIELDS = "requiresConfirmation subscriptionStatus subscriptionConfirmedAt"


# ── Helpers ──


def add_paid_reservation(application: Application) -> None:
    section = ApplicationSectionFactory.create(application=application)
    series = ReservationSeriesFactory.create(allocated_time_slot__reservation_unit_option__application_section=section)
    ReservationFactory.create(
        reservation_series=series,
        state=ReservationStateChoice.CONFIRMED,
        price_lines__amount=Decimal(10),
    )


# ── Confirmation ──


def test_application__query__subscription__not_confirmed_without_subscription(graphql: GraphQLClient) -> None:
    user = graphql.login_with_regular_user()
    application = ApplicationBuilder().results_sent(sections=False).create(user=user)
    add_paid_reservation(application)

    response = graphql(applications_query(fields=FIELDS))

    assert response.has_errors is False, response.errors
    assert response.node(0) == {
        "requiresConfirmation": True,
        "subscriptionStatus": None,
        "subscriptionConfirmedAt": None,
    }


def test_application__query__subscription__not_confirmed_with_draft_subscription(graphql: GraphQLClient) -> None:
    user = graphql.login_with_regular_user()
    application = ApplicationBuilder().results_sent(sections=False).create(user=user)
    add_paid_reservation(application)
    ApplicationSubscriptionFactory.create(application=application)

    response = graphql(applications_query(fields=FIELDS))

    assert response.has_errors is False, response.errors
    assert response.node(0) == {
        "requiresConfirmation": True,
        "subscriptionStatus": ApplicationSubscriptionStatus.DRAFT,
        "subscriptionConfirmedAt": None,
    }


@freeze_time("2024-01-01T12:00:00+02:00")
def test_application__query__subscription__confirmed_after_confirm(graphql: GraphQLClient) -> None:
    user = graphql.login_with_regular_user()
    application = ApplicationBuilder().results_sent(sections=False).create(user=user)
    add_paid_reservation(application)
    subscription = ApplicationSubscriptionFactory.create(application=application)

    subscription.actions.confirm(subscription_id=uuid.uuid4())

    response = graphql(applications_query(fields=FIELDS))

    assert response.has_errors is False, response.errors
    assert response.node(0) == {
        "requiresConfirmation": True,
        "subscriptionStatus": ApplicationSubscriptionStatus.CONFIRMED,
        "subscriptionConfirmedAt": "2024-01-01T10:00:00+00:00",
    }


# ── Permissions ──


def test_application__query__subscription__applicant_does_not_see_before_results_are_sent(
    graphql: GraphQLClient,
) -> None:
    user = graphql.login_with_regular_user()
    application = ApplicationBuilder().handled(sections=False).create(user=user)
    add_paid_reservation(application)
    ApplicationSubscriptionFactory.create(application=application)

    response = graphql(applications_query(fields=FIELDS))

    assert response.has_errors is False, response.errors
    assert response.node(0) == {
        "requiresConfirmation": None,
        "subscriptionStatus": None,
        "subscriptionConfirmedAt": None,
    }


def test_application__query__subscription__staff_sees_before_results_are_sent(graphql: GraphQLClient) -> None:
    application = ApplicationBuilder().handled(sections=False).create(user=UserFactory.create())
    add_paid_reservation(application)
    ApplicationSubscriptionFactory.create(application=application)

    graphql.login_user_with_role(role=UserRoleChoice.HANDLER)
    response = graphql(applications_query(fields=FIELDS))

    assert response.has_errors is False, response.errors
    assert response.node(0) == {
        "requiresConfirmation": True,
        "subscriptionStatus": ApplicationSubscriptionStatus.DRAFT,
        "subscriptionConfirmedAt": None,
    }


# ── Query counts ──


def test_application__query__subscriptions_of_many_applications_do_not_grow_queries(graphql: GraphQLClient) -> None:
    application = ApplicationBuilder().results_sent(sections=False).create(user=UserFactory.create())
    add_paid_reservation(application)
    ApplicationSubscriptionFactory.create(application=application)

    graphql.login_with_superuser()
    response = graphql(applications_query(fields=FIELDS))
    assert response.has_errors is False, response.errors
    response.assert_query_count(5)

    for _ in range(2):
        application = ApplicationBuilder().results_sent(sections=False).create(user=UserFactory.create())
        add_paid_reservation(application)
        ApplicationSubscriptionFactory.create(application=application)

    response = graphql(applications_query(fields=FIELDS))
    assert response.has_errors is False, response.errors
    assert len(response.edges) == 3
    response.assert_query_count(5)
