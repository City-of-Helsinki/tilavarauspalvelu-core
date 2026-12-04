"""
Signal receivers.

Note: All signal functions must have names, since Django's signal handlers only store weak references to them.
This means that a using "_" as the name (meaning we don't care about the name of the function) is not enough,
as this module must hold strong references to the signal functions.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Unpack
from weakref import WeakKeyDictionary

from celery.exceptions import TimeLimitExceeded, WorkerLostError
from celery.signals import task_failure
from django.conf import settings
from django.contrib.auth import user_logged_in
from django.core.signals import got_request_exception
from django.db import transaction
from django.db.models.signals import m2m_changed, post_delete, post_save, pre_save
from django.dispatch import receiver
from easy_thumbnails.files import get_thumbnailer
from graphene_django_extensions.errors import (
    GQLCodeError,
    GQLCreatePermissionDeniedError,
    GQLDeletePermissionDeniedError,
    GQLFieldPermissionDeniedError,
    GQLFilterPermissionDeniedError,
    GQLMutationPermissionDeniedError,
    GQLNodePermissionDeniedError,
    GQLNotFoundError,
    GQLUpdatePermissionDeniedError,
    GQLValidationError,
)
from rest_framework.exceptions import ValidationError
from sentry_sdk.integrations.django import _got_request_exception  # noqa: PLC2701
from social_core.exceptions import AuthCanceled, AuthCredentialError, AuthResponseError, AuthSessionError

from tilavarauspalvelu.integrations.sentry import SentryLogger
from tilavarauspalvelu.models import (
    IntendedUse,
    PaymentAccounting,
    Reservation,
    ReservationUnit,
    ReservationUnitImage,
    ReservationUnitPricingGroup,
    SalesItem,
    Space,
    Unit,
)
from tilavarauspalvelu.tasks import (
    create_statistics_for_reservations_task,
    purge_image_cache_task,
    refresh_reservation_unit_accounting_task,
    refresh_reservation_unit_product_mapping_task,
    update_reservation_unit_hierarchy_task,
    update_reservation_unit_image_urls_task,
    update_reservation_unit_search_vectors_task,
)
from tilavarauspalvelu.typing import error_codes
from utils.date_utils import local_datetime

if TYPE_CHECKING:
    from celery import Task
    from django.db.backends.base.base import BaseDatabaseWrapper

    from tilavarauspalvelu.models import User
    from tilavarauspalvelu.typing import M2MChangedKwargs, PostDeleteKwargs, PostSaveKwargs, PreSaveKwargs, WSGIRequest


# --- Pre save signals --------------------------------------------------------------------------------------------


@receiver(pre_save, sender=IntendedUse, dispatch_uid="intended_uses_pre_save")
def _intended_uses_pre_save(sender: Any, **kwargs: Unpack[PreSaveKwargs[IntendedUse]]) -> None:
    instance = kwargs["instance"]

    if settings.IMAGE_CACHE_ENABLED and instance.pk is not None:
        previous: IntendedUse | None = IntendedUse.objects.filter(pk=instance.pk).first()
        if previous is not None and previous.image is not None:
            aliases = settings.THUMBNAIL_ALIASES[""]
            for conf_key in list(aliases.keys()):
                image_path = get_thumbnailer(previous.image)[conf_key].url
                purge_image_cache_task.delay(image_path)


@receiver(pre_save, sender=ReservationUnitImage, dispatch_uid="reservation_unit_image_pre_save")
def _reservation_unit_image_pre_save(sender: Any, **kwargs: Unpack[PreSaveKwargs[ReservationUnitImage]]) -> None:
    instance = kwargs["instance"]

    if settings.UPDATE_RESERVATION_UNIT_THUMBNAILS and settings.IMAGE_CACHE_ENABLED and instance.pk is not None:
        previous: ReservationUnitImage | None = ReservationUnitImage.objects.filter(pk=instance.pk).first()
        if previous is not None and previous.image is not None:
            aliases = settings.THUMBNAIL_ALIASES[""]
            for conf_key in list(aliases.keys()):
                image_path = get_thumbnailer(previous.image)[conf_key].url
                purge_image_cache_task.delay(image_path)


# --- Post save signals -------------------------------------------------------------------------------------------


@receiver(post_save, sender=Space, dispatch_uid="space_post_save")
def _space_post_save(sender: Any, **kwargs: Unpack[PostSaveKwargs[Space]]) -> None:
    using = kwargs["using"]

    if settings.REBUILD_SPACE_HIERARCHY:
        Space.objects.rebuild()

    if settings.UPDATE_RESERVATION_UNIT_HIERARCHY:
        update_reservation_unit_hierarchy_task.delay_on_commit(using=using)


@receiver(post_save, sender=Reservation, dispatch_uid="reservation_post_save")
def _reservation_post_save(sender: Any, **kwargs: Unpack[PostSaveKwargs[Reservation]]) -> None:
    instance = kwargs["instance"]
    using = kwargs["using"]

    if settings.SAVE_RESERVATION_STATISTICS:
        _create_statistics_on_commit(reservation_pk=instance.pk, using=using)

    # TODO: Disabled for now, since it might contribute to timeouts in production.
    #  Refresh still happens on a background task every 2 minutes.
    #  if settings.UPDATE_AFFECTING_TIME_SPANS:
    #      update_affecting_time_spans_task.delay(using=using)  # noqa: ERA001


@receiver(post_save, sender=ReservationUnit, dispatch_uid="reservation_unit_post_save")
def _reservation_unit_post_save(sender: Any, **kwargs: Unpack[PostSaveKwargs[ReservationUnit]]) -> None:
    instance: ReservationUnit = kwargs["instance"]
    created: bool = kwargs["created"]
    using = kwargs["using"]

    if settings.UPDATE_PRODUCT_MAPPING:
        refresh_reservation_unit_product_mapping_task.delay_on_commit(instance.pk)

    if settings.UPDATE_RESERVATION_UNIT_HIERARCHY and created:
        update_reservation_unit_hierarchy_task.delay_on_commit(using=using)

    if settings.UPDATE_SEARCH_VECTORS:
        update_reservation_unit_search_vectors_task.delay(pks=[instance.pk])


@receiver(post_save, sender=ReservationUnitImage, dispatch_uid="reservation_unit_image_post_save")
def _reservation_unit_image_post_save(sender: Any, **kwargs: Unpack[PostSaveKwargs[ReservationUnitImage]]) -> None:
    instance = kwargs["instance"]

    if settings.UPDATE_RESERVATION_UNIT_THUMBNAILS:
        update_reservation_unit_image_urls_task.delay(instance.pk)


@receiver(post_save, sender=Unit, dispatch_uid="unit_post_save")
def _unit_post_save(sender: Any, **kwargs: Unpack[PostSaveKwargs[Unit]]) -> None:
    instance = kwargs["instance"]

    if settings.UPDATE_SEARCH_VECTORS:
        pks = list(instance.reservation_units.values_list("pk", flat=True))
        update_reservation_unit_search_vectors_task.delay(pks=pks)


@receiver(post_save, sender=PaymentAccounting, dispatch_uid="payment_accounting_post_save")
def _payment_accounting_post_save(sender: Any, **kwargs: Unpack[PostSaveKwargs[PaymentAccounting]]) -> None:
    instance = kwargs["instance"]

    if settings.UPDATE_ACCOUNTING:
        reservation_units_from_units = ReservationUnit.objects.filter(unit__in=instance.units.all())
        reservation_units = reservation_units_from_units.union(instance.reservation_units.all())
        for reservation_unit in reservation_units:
            refresh_reservation_unit_accounting_task.delay_on_commit(reservation_unit.pk)


@receiver(post_save, sender=SalesItem, dispatch_uid="sales_item_post_save")
def _sales_item_post_save(sender: Any, **kwargs: Unpack[PostSaveKwargs[SalesItem]]) -> None:
    instance = kwargs["instance"]

    if settings.UPDATE_ACCOUNTING:
        reservation_unit_pks = (
            ReservationUnitPricingGroup.objects
            .filter(pricing_group__components__sales_item=instance)
            .order_by("reservation_unit_id")
            .values_list("reservation_unit_id", flat=True)
            .distinct()
        )
        for reservation_unit_pk in reservation_unit_pks:
            refresh_reservation_unit_accounting_task.delay_on_commit(reservation_unit_pk)


@receiver(post_save, sender=ReservationUnitPricingGroup, dispatch_uid="reservation_unit_pricing_group_post_save")
def _reservation_unit_pricing_group_post_save(
    sender: Any,
    **kwargs: Unpack[PostSaveKwargs[ReservationUnitPricingGroup]],
) -> None:
    instance = kwargs["instance"]

    if settings.UPDATE_ACCOUNTING:
        refresh_reservation_unit_accounting_task.delay_on_commit(instance.reservation_unit_id)


# --- Post delete signals -----------------------------------------------------------------------------------------


@receiver(post_delete, sender=ReservationUnitPricingGroup, dispatch_uid="reservation_unit_pricing_group_post_delete")
def _reservation_unit_pricing_group_post_delete(
    sender: Any,
    **kwargs: Unpack[PostDeleteKwargs[ReservationUnitPricingGroup]],
) -> None:
    instance = kwargs["instance"]

    if settings.UPDATE_ACCOUNTING:
        refresh_reservation_unit_accounting_task.delay_on_commit(instance.reservation_unit_id)


@receiver(post_delete, sender=Space, dispatch_uid="space_post_delete")
def _space_post_delete(sender: Any, **kwargs: Unpack[PostDeleteKwargs[Space]]) -> None:
    using = kwargs["using"]

    if settings.REBUILD_SPACE_HIERARCHY:
        Space.objects.rebuild()

    if settings.UPDATE_RESERVATION_UNIT_HIERARCHY:
        update_reservation_unit_hierarchy_task.delay_on_commit(using=using)


@receiver(post_delete, sender=Reservation, dispatch_uid="reservation_post_delete")
def _reservation_post_delete(sender: Any, **kwargs: Unpack[PostDeleteKwargs[Reservation]]) -> None:
    _using = kwargs["using"]

    # TODO: Disabled for now, since it might contribute to timeouts in production.
    #  Refresh still happens on a background task every 2 minutes.
    #  if settings.UPDATE_AFFECTING_TIME_SPANS:
    #      update_affecting_time_spans_task.delay(using=using)  # noqa: ERA001


@receiver(post_delete, sender=ReservationUnit, dispatch_uid="reservation_unit_post_delete")
def _reservation_unit_post_delete(sender: Any, **kwargs: Unpack[PostDeleteKwargs[ReservationUnit]]) -> None:
    using = kwargs["using"]

    if settings.UPDATE_RESERVATION_UNIT_HIERARCHY:
        update_reservation_unit_hierarchy_task.delay_on_commit(using=using)


# --- M2M changed signals -----------------------------------------------------------------------------------------


@receiver(m2m_changed, sender=ReservationUnit.spaces.through, dispatch_uid="reservation_unit_spaces_m2m")
def _reservation_unit_spaces_m2m(sender: Any, **kwargs: Unpack[M2MChangedKwargs[ReservationUnit]]) -> None:
    action = kwargs["action"]
    instance = kwargs["instance"]
    using = kwargs["using"]

    post_modify = action in {"post_add", "post_remove", "post_clear"}

    if settings.UPDATE_RESERVATION_UNIT_HIERARCHY and post_modify:
        update_reservation_unit_hierarchy_task.delay_on_commit(using=using)

    if settings.UPDATE_SEARCH_VECTORS and post_modify:
        update_reservation_unit_search_vectors_task.delay(pks=[instance.pk])


@receiver(m2m_changed, sender=ReservationUnit.resources.through, dispatch_uid="reservation_unit_resources_m2m")
def _reservation_unit_resources_m2m(sender: Any, **kwargs: Unpack[M2MChangedKwargs[ReservationUnit]]) -> None:
    action = kwargs["action"]
    instance = kwargs["instance"]
    using = kwargs["using"]

    post_modify = action in {"post_add", "post_remove", "post_clear"}

    if settings.UPDATE_RESERVATION_UNIT_HIERARCHY and post_modify:
        update_reservation_unit_hierarchy_task.delay_on_commit(using=using)

    if settings.UPDATE_SEARCH_VECTORS and post_modify:
        update_reservation_unit_search_vectors_task.delay(pks=[instance.pk])


@receiver(m2m_changed, sender=ReservationUnit.intended_uses.through, dispatch_uid="reservation_unit_intended_uses_m2m")
def _reservation_unit_intended_uses_m2m(sender: Any, **kwargs: Unpack[M2MChangedKwargs[ReservationUnit]]) -> None:
    action = kwargs["action"]
    instance = kwargs["instance"]

    post_modify = action in {"post_add", "post_remove", "post_clear"}

    if settings.UPDATE_SEARCH_VECTORS and post_modify:
        update_reservation_unit_search_vectors_task.delay(pks=[instance.pk])


@receiver(m2m_changed, sender=ReservationUnit.equipments.through, dispatch_uid="reservation_unit_equipments_m2m")
def _reservation_unit_equipments_m2m(sender: Any, **kwargs: Unpack[M2MChangedKwargs[ReservationUnit]]) -> None:
    action = kwargs["action"]
    instance = kwargs["instance"]

    post_modify = action in {"post_add", "post_remove", "post_clear"}

    if settings.UPDATE_SEARCH_VECTORS and post_modify:
        update_reservation_unit_search_vectors_task.delay(pks=[instance.pk])


# --- Misc signals ------------------------------------------------------------------------------------------------


@receiver(user_logged_in, dispatch_uid="user_logged_in")
def _user_logged_in(user: User, **kwargs: Any) -> None:
    user.last_login = local_datetime()
    user.sent_email_about_deactivating_permissions = False
    user.sent_email_about_anonymization = False
    user.save(
        update_fields=[
            "last_login",
            "sent_email_about_deactivating_permissions",
            "sent_email_about_anonymization",
        ]
    )


@receiver(task_failure, dispatch_uid="celery_task_failure")
def _celery_task_failure(sender: Task, task_id: str, exception: BaseException, **kwargs: Any) -> None:
    # The main worker process sends these failures after the task process is gone.
    # Sentry's Celery integration reports only the exceptions raised inside the task process.
    if isinstance(exception, TimeLimitExceeded):
        reason = "hard time limit exceeded"
    elif isinstance(exception, WorkerLostError):
        reason = "worker process exited unexpectedly"
    else:
        return

    SentryLogger.log_killed_celery_task(task_name=sender.name, task_id=task_id, reason=reason)


sentry_disconnected = got_request_exception.disconnect(_got_request_exception)
if sentry_disconnected:

    @receiver(got_request_exception, dispatch_uid="sentry_log_exception")
    def _sentry_log_exception(request: WSGIRequest, **kwargs: Any) -> None:
        """
        Replace Sentry's default request exception handler with our own.
        This allows us to conditionally log exceptions differently.
        """
        _exception_class, exception, _traceback = sys.exc_info()

        # Social auth errors

        # The message of a social auth error is generic. The provider's message is in `detail`.

        if isinstance(exception, AuthCredentialError):
            msg = "Authentication failed"
            details = {"code": exception.code, "stage": exception.stage, "detail": exception.detail}
            SentryLogger.log_message(msg, details=details, level="info")
            return

        if isinstance(exception, AuthCanceled):
            msg = "Authentication cancelled"
            details = {"code": exception.code, "stage": exception.stage, "detail": exception.detail}
            SentryLogger.log_message(msg, details=details, level="info")
            return

        if isinstance(exception, AuthResponseError):
            msg = "Authentication token is invalid"
            details = {"code": exception.code, "stage": exception.stage, "detail": exception.detail}
            SentryLogger.log_message(msg, details=details, level="info")
            return

        if isinstance(exception, AuthSessionError):
            msg = "Authentication state is invalid"
            details = {"code": exception.code, "stage": exception.stage, "detail": exception.detail}
            SentryLogger.log_message(msg, details=details, level="info")
            return

        # Validation errors

        if isinstance(exception, ValidationError | GQLValidationError):
            # No need to log these as they are handled errors
            return

        if (
            isinstance(exception, GQLCodeError)
            and exception.extensions is not None
            and exception.extensions.get("code")
            == error_codes.RESERVATION_UNIT_FIRST_RESERVABLE_DATETIME_NOT_CALCULATED
        ):
            # This code indicates incorrect API usage. The query requests calculated fields
            # without enabling their calculation.
            return

        # Permission errors

        if isinstance(
            exception,
            (
                GQLNodePermissionDeniedError
                | GQLFilterPermissionDeniedError
                | GQLCreatePermissionDeniedError
                | GQLUpdatePermissionDeniedError
                | GQLDeletePermissionDeniedError
                | GQLMutationPermissionDeniedError
                | GQLFieldPermissionDeniedError
            ),
        ):
            # No need to log these as they are handled errors
            return

        # Not found errors

        if isinstance(exception, GQLNotFoundError):
            return

        _got_request_exception(request, **kwargs)


# --- Internals ---------------------------------------------------------------------------------------------------


@dataclass
class _StatisticsBatch:
    """Reservations that are saved in one transaction. One statistics task starts for all of them on commit."""

    reservation_pks: set[int] = field(default_factory=set)

    # Test helpers like 'captureOnCommitCallbacks(execute=True)' run the callbacks but leave them in
    # 'connection.run_on_commit'. Without this flag, a later save in the same test joins a batch that already ran.
    task_started: bool = False

    def start_task(self) -> None:
        self.task_started = True
        create_statistics_for_reservations_task.delay(reservation_pks=sorted(self.reservation_pks))


# The statistics batch of the current transaction, for each database connection.
_statistics_batches: WeakKeyDictionary[BaseDatabaseWrapper, _StatisticsBatch] = WeakKeyDictionary()


def _create_statistics_on_commit(*, reservation_pk: int, using: str | None) -> None:
    """
    Start one statistics task for all reservations that are saved in the same transaction.
    Bulk writes send 'post_save' for each reservation, and one task for each would start thousands of tasks.
    """
    connection = transaction.get_connection(using)
    batch = _statistics_batches.get(connection)

    # A rollback removes the callback of the batch from the connection. The next save then starts a new batch.
    # A save in a rolled back savepoint can stay in the batch of the outer transaction.
    # The task skips created rows that no longer exist, and recomputes updated rows from committed data.
    # 'connection.run_on_commit' is a Django internal. Its tuple shape can change in a Django upgrade.
    registered_callbacks = [callback for _, callback, _ in connection.run_on_commit]
    if batch is not None and not batch.task_started and batch.start_task in registered_callbacks:
        batch.reservation_pks.add(reservation_pk)
        return

    batch = _StatisticsBatch()
    batch.reservation_pks.add(reservation_pk)
    _statistics_batches[connection] = batch

    # Outside a transaction, 'on_commit' runs the callback at once. So add the pk before this.
    transaction.on_commit(batch.start_task, using=using)
