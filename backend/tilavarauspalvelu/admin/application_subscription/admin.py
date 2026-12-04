from __future__ import annotations

from typing import TYPE_CHECKING

from django import forms
from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from tilavarauspalvelu.admin.log_entry.mixins import TVPAuditlogHistoryAdminMixin
from tilavarauspalvelu.models import ApplicationSubscription

if TYPE_CHECKING:
    from django.http import HttpRequest


__all__ = [
    "ApplicationSubscriptionAdmin",
]


class ApplicationSubscriptionForm(forms.ModelForm):
    class Meta:
        model = ApplicationSubscription
        fields: list[str] = []  # Use fields from ModelAdmin
        labels = {
            "application": _("Application"),
            "merchant": _("Merchant"),
            "remote_id": _("Remote order ID"),
            "subscription_id": _("Subscription ID"),
            "checkout_url": _("Checkout URL"),
            "status": _("Status"),
            "language": _("Language"),
            "created_at": _("Created at"),
            "confirmed_at": _("Confirmed at"),
        }
        help_texts = {
            "merchant": _("The merchant of the application round when the subscription was created"),
            "remote_id": _("eCommerce order ID"),
            "subscription_id": _("eCommerce subscription ID. Available only when the application is confirmed"),
        }


@admin.register(ApplicationSubscription)
class ApplicationSubscriptionAdmin(TVPAuditlogHistoryAdminMixin, admin.ModelAdmin):
    # Functions
    search_fields = [
        "id__exact",
        "application__id__exact",
        "remote_id__exact",
        "subscription_id__exact",
    ]
    search_help_text = _("Search by Application Subscription ID, Application ID, Remote Order ID or Subscription ID")

    # List
    list_display = [
        "id",
        "application_id",
        "remote_id",
        "subscription_id",
        "status",
        "created_at",
        "confirmed_at",
    ]
    list_filter = [
        "status",
    ]

    # Form
    form = ApplicationSubscriptionForm
    fields = [
        "application",
        "merchant",
        "remote_id",
        "subscription_id",
        "checkout_url",
        "status",
        "language",
        "created_at",
        "confirmed_at",
    ]
    readonly_fields = [
        "created_at",
    ]

    # The confirmation flow and the Verkkokauppa webhooks keep subscriptions in sync with Verkkokauppa.
    # A change by hand would make the states differ, so the admin only shows subscriptions.
    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: ApplicationSubscription | None = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: ApplicationSubscription | None = None) -> bool:
        return False
