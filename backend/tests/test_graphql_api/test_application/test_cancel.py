from typing import TYPE_CHECKING

import pytest

from tilavarauspalvelu.api.graphql.types.application.serializers import ApplicationCancelSerializer
from tilavarauspalvelu.enums import ApplicationStatusChoice
from tilavarauspalvelu.models import Application

from tests.factories import ApplicationFactory
from tests.factories.application import ApplicationBuilder

from .helpers import CANCEL_MUTATION

if TYPE_CHECKING:
    from tests.helpers import GraphQLClient

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


def test_application__cancel(graphql: GraphQLClient) -> None:
    # given:
    # - There is a draft application in an open application round with a single application section
    # - A superuser is using the system
    application = ApplicationFactory.create_in_status_draft()
    graphql.login_with_superuser()

    # when:
    # - The user tries to cancel the application
    response = graphql(CANCEL_MUTATION, input_data={"pk": application.pk})

    # then:
    # - The response contains no errors
    # - The application is cancelled
    assert response.has_errors is False, response
    application.refresh_from_db()
    assert application.cancelled_at is not None


def test_application__cancel__keeps_parallel_change() -> None:
    application = ApplicationFactory.create_in_status_draft()
    updated_at = application.updated_at
    serializer = ApplicationCancelSerializer(instance=application, data={"pk": application.pk})
    serializer.is_valid(raise_exception=True)
    Application.objects.filter(pk=application.pk).update(working_memo="Changed")

    serializer.save()

    application.refresh_from_db()
    assert application.cancelled_at is not None
    assert application.working_memo == "Changed"
    assert application.updated_at > updated_at


@pytest.mark.parametrize(
    "status",
    [
        ApplicationStatusChoice.IN_ALLOCATION,
        ApplicationStatusChoice.HANDLED,
        ApplicationStatusChoice.RESULTS_SENT,
        ApplicationStatusChoice.EXPIRED,
        ApplicationStatusChoice.CANCELLED,
    ],
)
def test_application__cancel__wrong_status(graphql: GraphQLClient, status: ApplicationStatusChoice) -> None:
    # given:
    # - There is a draft application in a certain status
    # - A superuser is using the system
    application = ApplicationBuilder().with_status(status).create()
    graphql.login_with_superuser()

    # when:
    # - The user tries to cancel the application
    response = graphql(CANCEL_MUTATION, input_data={"pk": application.pk})

    # then:
    # - The response contains errors about the state of the application
    assert response.has_errors is True
    assert response.field_error_messages() == [
        f"Application in status '{status.value}' cannot be cancelled.",
    ]
