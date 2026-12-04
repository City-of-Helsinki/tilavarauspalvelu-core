from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

from django.db import models
from django.utils.translation import gettext_lazy as _
from lazy_managers import LazyModelAttribute, LazyModelManager

from tilavarauspalvelu.enums import ApplicationSubscriptionStatus, Language
from utils.auditlog_util import AuditLogger
from utils.fields.model import TextChoicesField

if TYPE_CHECKING:
    from lazy_managers import LazyAttribute

    from .actions import ApplicationSubscriptionActions
    from .queryset import ApplicationSubscriptionManager
    from .validators import ApplicationSubscriptionValidator


__all__ = [
    "ApplicationSubscription",
]


class ApplicationSubscription(models.Model):
    """The webshop subscription with which the applicant confirms a paid application."""

    application = models.OneToOneField(
        "tilavarauspalvelu.Application",
        related_name="subscription",
        on_delete=models.CASCADE,
    )
    # The merchant of the application round when the subscription was created.
    # Renewals use this merchant, even if the merchant of the round changes.
    merchant = models.ForeignKey(
        "tilavarauspalvelu.PaymentMerchant",
        related_name="application_subscriptions",
        on_delete=models.PROTECT,
    )

    remote_id = models.UUIDField(unique=True)
    subscription_id = models.UUIDField(unique=True, blank=True, null=True)
    checkout_url = models.CharField(blank=True, default="", max_length=512)
    status = TextChoicesField(enum=ApplicationSubscriptionStatus, default=ApplicationSubscriptionStatus.DRAFT)
    language = TextChoicesField(enum=Language)

    created_at = models.DateTimeField(auto_now_add=True)
    confirmed_at = models.DateTimeField(blank=True, null=True)

    objects: ClassVar[ApplicationSubscriptionManager] = LazyModelManager.new()
    actions: LazyAttribute[ApplicationSubscriptionActions] = LazyModelAttribute.new()
    validators: LazyAttribute[ApplicationSubscriptionValidator] = LazyModelAttribute.new()

    class Meta:
        db_table = "application_subscription"
        base_manager_name = "objects"
        verbose_name = _("application subscription")
        verbose_name_plural = _("application subscriptions")
        ordering = ["pk"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    ~models.Q(status=ApplicationSubscriptionStatus.CONFIRMED)
                    | (models.Q(confirmed_at__isnull=False) & models.Q(subscription_id__isnull=False))
                ),
                name="confirmed_application_subscription_has_subscription_id_and_time",
                violation_error_message=(
                    "A confirmed application subscription must have a subscription ID and a confirmation time."
                ),
            ),
        ]

    def __str__(self) -> str:
        return f"ApplicationSubscription {self.pk}"


AuditLogger.register(ApplicationSubscription)
