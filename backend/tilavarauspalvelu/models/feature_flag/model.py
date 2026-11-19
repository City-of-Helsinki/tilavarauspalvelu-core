from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _
from lazy_managers import LazyModelAttribute, LazyModelManager

from tilavarauspalvelu.enums import FeatureFlagState
from utils.fields.model import TextChoicesField

if TYPE_CHECKING:
    from lazy_managers import LazyAttribute

    from .actions import FeatureFlagActions
    from .queryset import FeatureFlagManager
    from .validators import FeatureFlagValidator


__all__ = [
    "FeatureFlag",
]


class FeatureFlag(models.Model):
    # Not a choice field, because each new flag name would then need a migration.
    name = models.CharField(
        max_length=100,
        unique=True,
        verbose_name=_("Name"),
    )
    note = models.TextField(
        blank=True,
        default="",
        verbose_name=_("Note"),
        help_text=_("Where the flag is used and what it changes."),
    )
    state = TextChoicesField(
        enum=FeatureFlagState,
        default=FeatureFlagState.USE_THE_RULES,
        verbose_name=_("State"),
        help_text=_(
            "'Off for everyone' turns the flag off for every user, also after the start time. "
            "'On for everyone' turns the flag on for every user. "
            "'Use the rules' turns the flag on from the start time, for superusers if selected, "
            "and for the selected users."
        ),
    )
    active_for_everyone_from = models.DateTimeField(
        null=True,
        blank=True,
        default=None,
        verbose_name=_("Active for everyone from"),
        help_text=_("From this time, the flag is on for every user, unless the state is 'Off for everyone'."),
    )
    active_for_superusers = models.BooleanField(
        default=False,
        verbose_name=_("Superusers"),
        help_text=_("Turn the flag on for superusers."),
    )
    users = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        blank=True,
        related_name="feature_flags",
        verbose_name=_("Users"),
        help_text=_("Turn the flag on for these users."),
    )

    created_at = models.DateTimeField(auto_now_add=True, verbose_name=_("Created at"))
    updated_at = models.DateTimeField(auto_now=True, verbose_name=_("Updated at"))

    objects: ClassVar[FeatureFlagManager] = LazyModelManager.new()
    actions: LazyAttribute[FeatureFlagActions] = LazyModelAttribute.new()
    validators: LazyAttribute[FeatureFlagValidator] = LazyModelAttribute.new()

    class Meta:
        db_table = "feature_flag"
        base_manager_name = "objects"
        verbose_name = _("feature flag")
        verbose_name_plural = _("feature flags")
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name
