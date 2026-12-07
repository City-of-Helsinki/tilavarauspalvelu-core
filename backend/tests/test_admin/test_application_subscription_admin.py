import uuid
from typing import TYPE_CHECKING

import pytest
from django.urls import reverse

from tilavarauspalvelu.enums import ApplicationSubscriptionStatus
from tilavarauspalvelu.models import ApplicationSubscription
from utils.date_utils import local_datetime

from tests.factories import ApplicationFactory, ApplicationSubscriptionFactory, UserFactory

if TYPE_CHECKING:
    from rest_framework.test import APIClient

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


# ── Search ──


def test_application_subscription_admin__search__by_remote_id(api_client: APIClient) -> None:
    api_client.force_login(UserFactory.create_superuser())

    subscription = ApplicationSubscriptionFactory.create()
    ApplicationSubscriptionFactory.create()

    url = reverse("admin:tilavarauspalvelu_applicationsubscription_changelist")
    response = api_client.get(url, data={"q": str(subscription.remote_id)})

    assert response.status_code == 200
    assert list(response.context["cl"].result_list) == [subscription]


def test_application_subscription_admin__search__by_subscription_id(api_client: APIClient) -> None:
    api_client.force_login(UserFactory.create_superuser())

    subscription_id = uuid.uuid4()
    subscription = ApplicationSubscriptionFactory.create(
        status=ApplicationSubscriptionStatus.CONFIRMED,
        subscription_id=subscription_id,
        confirmed_at=local_datetime(),
    )
    ApplicationSubscriptionFactory.create()

    url = reverse("admin:tilavarauspalvelu_applicationsubscription_changelist")
    response = api_client.get(url, data={"q": str(subscription_id)})

    assert response.status_code == 200
    assert list(response.context["cl"].result_list) == [subscription]


def test_application_subscription_admin__search__by_application_id(api_client: APIClient) -> None:
    api_client.force_login(UserFactory.create_superuser())

    # The search also matches the subscription ID, so no subscription can have the ID of the application.
    application = ApplicationFactory.create()
    subscription = ApplicationSubscriptionFactory.create(pk=application.pk + 1, application=application)
    ApplicationSubscriptionFactory.create(pk=application.pk + 2)

    url = reverse("admin:tilavarauspalvelu_applicationsubscription_changelist")
    response = api_client.get(url, data={"q": str(application.pk)})

    assert response.status_code == 200
    assert list(response.context["cl"].result_list) == [subscription]


# ── Change page ──


def test_application_subscription_admin__change_page__does_not_save_changes(api_client: APIClient) -> None:
    api_client.force_login(UserFactory.create_superuser())

    subscription = ApplicationSubscriptionFactory.create()

    url = reverse("admin:tilavarauspalvelu_applicationsubscription_change", args=[subscription.pk])
    response = api_client.get(url)

    assert response.status_code == 200
    assert response.context["has_change_permission"] is False

    response = api_client.post(url, data={"status": ApplicationSubscriptionStatus.CONFIRMED.value})

    assert response.status_code == 403

    subscription = ApplicationSubscription.objects.get(pk=subscription.pk)
    assert subscription.status == ApplicationSubscriptionStatus.DRAFT


# ── Add and delete ──


def test_application_subscription_admin__add_page__forbidden(api_client: APIClient) -> None:
    api_client.force_login(UserFactory.create_superuser())

    response = api_client.get(reverse("admin:tilavarauspalvelu_applicationsubscription_add"))

    assert response.status_code == 403


def test_application_subscription_admin__delete_page__forbidden(api_client: APIClient) -> None:
    api_client.force_login(UserFactory.create_superuser())

    subscription = ApplicationSubscriptionFactory.create()

    url = reverse("admin:tilavarauspalvelu_applicationsubscription_delete", args=[subscription.pk])
    response = api_client.post(url, data={"post": "yes"})

    assert response.status_code == 403
    assert ApplicationSubscription.objects.filter(pk=subscription.pk).exists()
