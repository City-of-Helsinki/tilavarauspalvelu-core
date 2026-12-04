from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from django.contrib import admin
from django.test import Client
from django.urls import reverse

from tilavarauspalvelu.integrations.email.typing import EmailType
from tilavarauspalvelu.integrations.verkkokauppa.verkkokauppa_api_client import VerkkokauppaAPIClient
from tilavarauspalvelu.models import ApplicationSubscription, EmailMessage, PaymentOrder, Reservation
from utils.date_utils import local_datetime

from tests import factories
from tests.helpers import ResponseMock, patch_method
from tests.test_admin.helpers import count_queries
from tests.test_integrations.test_verkkokauppa.test_merchant_requests import get_merchant_response

if TYPE_CHECKING:
    from django.urls import URLPattern

    from tests.factories._base import GenericDjangoModelFactory


pytestmark = [
    pytest.mark.django_db,
]


@pytest.fixture
def create_all_models() -> None:
    create_one_of_each_model()


def create_one_of_each_model() -> None:
    """Create a model instance for each factory in tests.factories."""
    for factory_name in factories.__all__:
        model_factory: GenericDjangoModelFactory = getattr(factories, factory_name)

        if model_factory is factories.ReservableTimeSpanFactory:
            model_factory.create(
                start_datetime=local_datetime(2024, 1, 1, 12),
                end_datetime=local_datetime(2024, 1, 1, 22),
            )
        else:
            model_factory.create()

        Reservation.objects.all().upsert_statistics()


@patch_method(
    VerkkokauppaAPIClient.request,
    return_value=ResponseMock(status_code=200, json_data=get_merchant_response),
)
@pytest.mark.slow
@pytest.mark.usefixtures("create_all_models")
def test_django_admin_site__pages_load__model_admins() -> None:
    """Test that all Django admin pages load without errors."""
    user = factories.UserFactory.create_superuser()
    client = Client()
    client.force_login(user)

    email_message = EmailMessage.objects.get()
    payment_order = PaymentOrder.objects.get()
    application_subscription = ApplicationSubscription.objects.get()
    page_status = {
        "/admin/tilavarauspalvelu/applicationsubscription/add/": HTTPStatus.FORBIDDEN,
        f"/admin/tilavarauspalvelu/applicationsubscription/{application_subscription.pk}/delete/": HTTPStatus.FORBIDDEN,
        "/admin/tilavarauspalvelu/emailmessage/add/": HTTPStatus.FORBIDDEN,
        f"/admin/tilavarauspalvelu/emailmessage/{email_message.pk}/delete/": HTTPStatus.FORBIDDEN,
        "/admin/tilavarauspalvelu/paymentorder/add/": HTTPStatus.FORBIDDEN,
        f"/admin/tilavarauspalvelu/paymentorder/{payment_order.pk}/delete/": HTTPStatus.FORBIDDEN,
    }

    # Loop over all models that are registered to the admin site
    for model, model_admin in admin.site._registry.items():
        # Only test models from tilavarauspalvelu app
        if model._meta.app_label != "tilavarauspalvelu":
            continue

        url_pattern: URLPattern
        for url_pattern in model_admin.urls:
            # List & Add new views
            if url_pattern.lookup_str.endswith((".changelist_view", ".add_view")):
                admin_url = reverse(f"admin:{url_pattern.name}")

                assert client.get(admin_url).status_code == page_status.get(admin_url, HTTPStatus.OK), admin_url

            # Edit & Delete views
            elif url_pattern.lookup_str.endswith((".change_view", ".delete_view")):
                first_object = model._default_manager.first()
                if first_object is None:
                    pytest.fail(f"Did not find any objects for model '{model}'")

                admin_url = reverse(f"admin:{url_pattern.name}", args=[first_object.pk])

                assert client.get(admin_url).status_code == page_status.get(admin_url, HTTPStatus.OK), admin_url

            # Skipped views
            elif (
                # History & Redirect to Edit view
                url_pattern.lookup_str.endswith((".history_view", ".auditlog_history_view", ".RedirectView"))
                # Custom views
                or url_pattern.lookup_str.startswith((
                    "adminsortable2.",  # Updating the rank field order when moving instances in the list view
                    "admin_extra_buttons.",  # Custom admin views
                    "import_export.",  # Import/export views
                ))
            ):
                continue
            else:
                pytest.fail(f"Unknown lookup_str={url_pattern.lookup_str} ({url_pattern.name}) [{url_pattern.pattern}]")


@pytest.mark.slow
def test_django_admin_site__pages_load__data_views() -> None:
    """Test that all Django Admin data views load"""
    user = factories.UserFactory.create_superuser()
    client = Client()
    client.force_login(user)

    url_pattern: URLPattern
    # The 'admin_data_views' package adds this method to the admin site at runtime.
    for url_pattern in admin.site.get_admin_data_urls():  # type: ignore[attr-defined]
        # Views that we don't really want to test
        if url_pattern.lookup_str.endswith((
            ".download_json",  # Doesn't accept GET requests
            ".download_csv",  # Doesn't accept GET requests
            ".text_search_list_view",  # Does not work with LocMemCache
            "_redirect_view",
        )):
            continue

        # Handle views that take arguments
        if url_pattern.pattern.converters:
            converter = next(iter(url_pattern.pattern.converters))
            if converter == "email_type":
                # Test with all email types
                for email_type in EmailType.options:
                    admin_url = reverse(f"admin:{url_pattern.name}", args=[email_type.value])
                    assert client.get(admin_url).status_code == 200, admin_url
            else:
                msg = f"Unknown converter = {converter}"
                raise pytest.fail(msg)

        # Views that don't take arguments
        else:
            admin_url = reverse(f"admin:{url_pattern.name}")

            assert client.get(admin_url).status_code == 200, admin_url


@patch_method(
    VerkkokauppaAPIClient.request,
    return_value=ResponseMock(status_code=200, json_data=get_merchant_response),
)
@pytest.mark.slow
@pytest.mark.usefixtures("create_all_models")
def test_django_admin_site__query_counts__same_for_more_objects() -> None:
    user = factories.UserFactory.create_superuser()
    client = Client()
    client.force_login(user)

    admin_urls: list[str] = []
    for model in admin.site._registry:
        # Only test models from tilavarauspalvelu app
        if model._meta.app_label != "tilavarauspalvelu":
            continue

        url_prefix = f"admin:{model._meta.app_label}_{model._meta.model_name}"
        first_object = model._default_manager.order_by("pk").first()
        assert first_object is not None
        changelist_url = reverse(f"{url_prefix}_changelist")
        change_url = reverse(f"{url_prefix}_change", args=[first_object.pk])
        admin_urls.extend([changelist_url, change_url])

    query_counts = {admin_url: count_queries(client, admin_url) for admin_url in admin_urls}

    create_one_of_each_model()

    changed_query_counts = {}
    for admin_url in admin_urls:
        query_count = count_queries(client, admin_url)
        if query_count != query_counts[admin_url]:
            changed_query_counts[admin_url] = (query_counts[admin_url], query_count)

    assert changed_query_counts == {}
