import datetime
import itertools
from typing import TYPE_CHECKING, Self, TypeVar

from django.conf import settings
from django.contrib.postgres.aggregates import ArrayAgg
from django.db import IntegrityError, models, transaction
from django.db.models.functions import Coalesce
from lookup_property import L
from whenever import TimeDelta

from tilavarauspalvelu.enums import (
    AccessType,
    OrderStatus,
    ReservationCancelReasonChoice,
    ReservationStateChoice,
    ReservationTypeChoice,
)
from tilavarauspalvelu.integrations.email.main import EmailService
from tilavarauspalvelu.integrations.keyless_entry import PindoraClient
from tilavarauspalvelu.integrations.sentry import SentryLogger
from tilavarauspalvelu.models import Reservation, ReservationStatistic, ReservationUnit, Unit
from tilavarauspalvelu.models._base import ModelManager, ModelQuerySet
from tilavarauspalvelu.models.application.queryset import add_units_for_joined_applications
from tilavarauspalvelu.models.reservation_statistic.queryset import statistics_retention_cutoff
from tilavarauspalvelu.tasks import delete_pindora_reservation_task
from utils.date_utils import local_datetime, utc_datetime
from utils.db import Now
from utils.mixins import SerializableModelManagerMixin

if TYPE_CHECKING:
    from collections.abc import Sequence

    from whenever import Instant

    from tilavarauspalvelu.models import ApplicationRound, ApplicationSection
    from tilavarauspalvelu.typing import AnyUser


__all__ = [
    "ReservationManager",
    "ReservationQuerySet",
]


_TModel_co = TypeVar("_TModel_co", bound=Reservation, covariant=True, default=Reservation)
_TRow_co = TypeVar("_TRow_co", covariant=True, default=Reservation)


class ReservationQuerySet(ModelQuerySet[_TModel_co, _TRow_co]):
    def _fetch_all(self) -> None:
        super()._fetch_all()
        if "FETCH_UNITS_FOR_PERMISSIONS_FLAG" in self._hints:
            self._hints.pop("FETCH_UNITS_FOR_PERMISSIONS_FLAG", None)
            self._add_units_for_permissions()
        if "FETCH_APPLICATION_UNITS_FOR_PERMISSIONS_FLAG" in self._hints:
            self._hints.pop("FETCH_APPLICATION_UNITS_FOR_PERMISSIONS_FLAG", None)
            self._add_application_units_for_permissions()

    def with_permissions(self) -> Self:
        """Indicates that we need to fetch units for permissions checks when the queryset is evaluated."""
        self._hints["FETCH_UNITS_FOR_PERMISSIONS_FLAG"] = True
        return self

    def _add_units_for_permissions(self) -> None:
        # This works sort of like a 'prefetch_related', since it makes another query
        # to fetch units and unit groups for the permission checks when the queryset is evaluated,
        # and 'joins' them to the correct model instances in python.

        # Only `with_permissions` sets the flag that runs this, and it is used on model querysets.
        items: list[Reservation] = list(self._result_cache or [])  # type: ignore[arg-type]
        if not items:
            return

        units = (
            Unit.objects
            .prefetch_related("unit_groups")
            .filter(reservation_units__reservations__in=items)
            .annotate(
                reservation_ids=Coalesce(
                    ArrayAgg(
                        "reservation_units__reservations",
                        distinct=True,
                        filter=(
                            models.Q(reservation_units__isnull=False)
                            & models.Q(reservation_units__reservations__isnull=False)
                        ),
                    ),
                    models.Value([]),
                )
            )
            .distinct()
        )

        for item in items:
            item.units_for_permissions = [unit for unit in units if item.pk in unit.reservation_ids]

    def with_application_permissions(self) -> Self:
        """Indicates that we need to fetch the units of the applications for permission checks."""
        self._hints["FETCH_APPLICATION_UNITS_FOR_PERMISSIONS_FLAG"] = True
        return self

    def _add_application_units_for_permissions(self) -> None:
        # Only `with_application_permissions` sets the flag that runs this, and it is used on model querysets.
        reservations: list[Reservation] = list(self._result_cache or [])  # type: ignore[arg-type]
        path = [
            "reservation_series",
            "allocated_time_slot",
            "reservation_unit_option",
            "application_section",
            "application",
        ]
        add_units_for_joined_applications(reservations, path=path)

    def with_buffered_begin_and_end(self) -> Self:
        """Annotate the queryset with buffered begin and end times."""
        return self.annotate(
            buffered_begins_at=models.F("begins_at") - models.F("buffer_time_before"),
            buffered_ends_at=models.F("ends_at") + models.F("buffer_time_after"),
        )

    def total_duration(self) -> datetime.timedelta:
        return (
            self
            .annotate(duration=models.F("ends_at") - models.F("begins_at"))
            .aggregate(total_duration=models.Sum("duration"))
            .get("total_duration")
        ) or datetime.timedelta()

    def total_seconds(self) -> int:
        return int(self.total_duration().total_seconds())

    def overlapping_reservations(
        self,
        *,
        reservation_unit: ReservationUnit,
        begin: Instant,
        end: Instant,
        buffer_time_before: datetime.timedelta | None = None,
        buffer_time_after: datetime.timedelta | None = None,
    ) -> Self:
        """
        All reservations that are going to occur in the given reservation unit
        that overlap with a period, even partially.
        """
        # Whole-day buffers depend on the local time of day.
        if buffer_time_before is None:
            actual_buffer_before = reservation_unit.actions.get_actual_before_buffer(begin)
        else:
            actual_buffer_before = TimeDelta(buffer_time_before)

        if buffer_time_after is None:
            actual_buffer_after = reservation_unit.actions.get_actual_after_buffer(end)
        else:
            actual_buffer_after = TimeDelta(buffer_time_after)

        begin_with_buffer = begin - actual_buffer_before
        end_with_buffer = end + actual_buffer_after

        qs = (
            self
            .with_buffered_begin_and_end()
            .going_to_occur()
            .filter(
                # In any reservation unit related through the reservation unit hierarchy
                models.Q(reservation_unit__in=reservation_unit.actions.reservation_units_with_common_hierarchy),
            )
        )

        return qs.filter(
            models.Case(
                # Don't account for buffers on blocked reservations
                models.When(
                    type=ReservationTypeChoice.BLOCKED,
                    then=models.Q(ends_at__gt=begin.to_stdlib(), begins_at__lt=end.to_stdlib()),
                ),
                default=(
                    # Existing reservations (with buffers) overlap the given period (without buffers)
                    (
                        models.Q(buffered_ends_at__gt=begin.to_stdlib())
                        & models.Q(buffered_begins_at__lt=end.to_stdlib())
                    )
                    # The given period (with buffers) overlap the existing reservations (without buffers)
                    | (
                        models.Q(ends_at__gt=begin_with_buffer.to_stdlib())
                        & models.Q(begins_at__lt=end_with_buffer.to_stdlib())
                    )
                ),
                output_field=models.BooleanField(),
            ),
        )

    def going_to_occur(self) -> Self:
        return self.filter(state__in=ReservationStateChoice.states_going_to_occur)

    def active(self) -> Self:
        """
        Filter reservations that have not ended yet.

        Note:
        - There might be older reservations with buffers that are still active,
          even if the reservation itself is not returned by this queryset.
        - Returned data may contain some 'Inactive' reservations, before they are deleted by a periodic task.
        """
        return self.going_to_occur().filter(ends_at__gte=local_datetime())

    def future(self) -> Self:
        """Filter reservations have yet not begun."""
        return self.going_to_occur().filter(begins_at__gt=local_datetime())

    def unconfirmed(self) -> Self:
        return self.exclude(state=ReservationStateChoice.CONFIRMED)

    def affecting_reservations(self, *, units: Sequence[int] = (), reservation_units: Sequence[int] = ()) -> Self:
        """Filter reservations that affect other reservations in the given units and/or reservation units."""
        qs = ReservationUnit.objects.all()
        if units:
            qs = qs.filter(unit__in=units)
        if reservation_units:
            qs = qs.filter(pk__in=reservation_units)

        return self.filter(
            reservation_unit__in=models.Subquery(qs.affected_reservation_unit_ids),
        ).exclude(
            # Cancelled or denied reservations never affect any reservations
            state__in=[
                ReservationStateChoice.CANCELLED,
                ReservationStateChoice.DENIED,
            ]
        )

    def filter_for_user_num_active_reservations(
        self,
        reservation_unit: ReservationUnit | models.OuterRef,
        user: AnyUser,
    ) -> Self:
        return self.active().filter(
            reservation_unit=reservation_unit,
            user=user,
            type=ReservationTypeChoice.NORMAL.value,
        )

    def requires_active_access_code(self) -> Self:
        return self.filter(L(access_code_should_be_active=True))

    def update_access_code_info(
        self,
        *,
        access_code_generated_at: datetime.datetime | None,
        access_code_is_active: bool,
    ) -> None:
        """
        Sets access code info to reservations in the queryset so that reservation that should have
        active access codes get the given values, and the rest get empty values.
        """
        self.update(
            access_code_generated_at=models.Case(
                models.When(
                    L(access_code_should_be_active=True),
                    then=models.Value(access_code_generated_at),
                ),
                default=models.Value(None),
                output_field=models.DateTimeField(null=True),
            ),
            access_code_is_active=models.Case(
                models.When(
                    L(access_code_should_be_active=True),
                    then=models.Value(access_code_is_active),
                ),
                default=models.Value(False),  # noqa: FBT003
                output_field=models.BooleanField(),
            ),
        )

    def update_access_code_is_active(self) -> None:
        """
        Sets access code info to reservations in the queryset so that reservation that should have
        active access codes get the given values, and the rest get empty values.
        """
        self.update(
            access_code_is_active=models.Case(
                # A reservation without a generated access code cannot be active. See 'no_access_code_but_active'.
                models.When(
                    L(access_code_should_be_active=True) & models.Q(access_code_generated_at__isnull=False),
                    then=models.Value(True),  # noqa: FBT003
                ),
                default=models.Value(False),  # noqa: FBT003
                output_field=models.BooleanField(),
            ),
        )

    def upsert_statistics(self: ReservationQuerySet) -> None:
        reservations = self.select_related(
            "user",
            "reservation_series",
            "reservation_series__allocated_time_slot",
            "deny_reason",
            "purpose",
            "age_group",
            "reservation_unit",
            "reservation_unit__unit",
        ).prefetch_related("price_lines")

        new_statistics: list[ReservationStatistic] = [
            ReservationStatistic.for_reservation(reservation) for reservation in reservations
        ]

        fields_to_update: list[str] = [
            field.name
            for field in ReservationStatistic._meta.get_fields()
            # Update all fields that can be updated
            if field.concrete and not field.many_to_many and not field.primary_key
        ]

        try:
            with transaction.atomic():
                ReservationStatistic.objects.bulk_create(
                    new_statistics,
                    update_conflicts=True,
                    update_fields=fields_to_update,
                    unique_fields=["reservation"],
                )

        except IntegrityError as error:
            # Avoid logging errors in Sentry for situations where the reservation is deleted
            # between the moment a statistic is constructed to when it's created.
            # Background tasks will try to create the statistics again after a while.
            reservation_missing = 'is not present in table "reservation".'
            if reservation_missing not in str(error):
                raise

    def requiring_access_code(self) -> Self:
        """Return all reservations that should have an access code but don't."""
        return self.filter(
            state=ReservationStateChoice.CONFIRMED,
            access_type=AccessType.ACCESS_CODE,
            access_code_generated_at=None,
            ends_at__gt=local_datetime(),
        )

    def has_incorrect_access_code_is_active(self) -> Self:
        """Return all reservations where the access code is active when it should be inactive, or vice versa."""
        return self.filter(
            (
                (models.Q(access_code_is_active=True) & L(access_code_should_be_active=False))
                | (models.Q(access_code_is_active=False) & L(access_code_should_be_active=True))
            ),
            access_code_generated_at__isnull=False,
            ends_at__gt=local_datetime(),
        )

    def future_reservations_in_section(self, ref: ApplicationSection | models.OuterRef) -> Self:
        return self.for_application_section(ref).filter(begins_at__gt=local_datetime())

    def cancellable_reservations_in_section(self, ref: ApplicationSection | models.OuterRef) -> Self:
        return (
            self
            .future_reservations_in_section(ref)
            .filter(
                L(total_price=0),
                type=ReservationTypeChoice.SEASONAL,
                state=ReservationStateChoice.CONFIRMED,
                reservation_unit__cancellation_rule__isnull=False,
            )
            .alias(
                cancellation_time=models.F("reservation_unit__cancellation_rule__can_be_cancelled_time_before"),
                cancellation_cutoff=Now() + models.F("cancellation_time"),
            )
            .filter(
                begins_at__gt=models.F("cancellation_cutoff"),
            )
            .distinct()
        )

    def for_application_section(self, ref: ApplicationSection | models.OuterRef) -> Self:
        """Return all reservations for the given application section."""
        return self.filter(reservation_series__allocated_time_slot__reservation_unit_option__application_section=ref)

    def for_application_round(self, ref: ApplicationRound | models.OuterRef) -> Self:
        """Return all reservations for the given application round."""
        lookup = (
            "reservation_series"  #
            "__allocated_time_slot"
            "__reservation_unit_option"
            "__application_section"
            "__application"
            "__application_round"
        )
        return self.filter(**{lookup: ref})

    def unfinished(self) -> Self:
        """Reservations that have not completed checkout in time."""
        now = utc_datetime()

        max_checkout_time = datetime.timedelta(minutes=settings.PRUNE_RESERVATIONS_OLDER_THAN_MINUTES)
        draft_expires_at = now - max_checkout_time

        order_expiration = datetime.timedelta(minutes=settings.VERKKOKAUPPA_ORDER_EXPIRATION_MINUTES)
        order_expires_at = now - order_expiration

        return self.filter(
            models.Q(
                state=ReservationStateChoice.CREATED,
                created_at__lte=draft_expires_at,
            )
            | models.Q(
                state=ReservationStateChoice.WAITING_FOR_PAYMENT,
                payment_order__isnull=False,
                payment_order__remote_id__isnull=False,
                payment_order__status__in=[OrderStatus.EXPIRED, OrderStatus.CANCELLED],
                payment_order__created_at__lte=order_expires_at,
            )
        )

    def unpaid_handled(self) -> Self:
        """Reservations that where handled by then left unpaid are thus not valid."""
        now = local_datetime()
        return self.filter(
            state=ReservationStateChoice.CONFIRMED,
            type__in=ReservationTypeChoice.types_created_by_the_reservee,
            begins_at__gt=now,
            payment_order__isnull=False,
            payment_order__status__in=[OrderStatus.EXPIRED, OrderStatus.CANCELLED],
            payment_order__handled_payment_due_by__lt=now,
        )


class ReservationManager(SerializableModelManagerMixin, ModelManager[Reservation, ReservationQuerySet]):
    def delete_unfinished(self) -> None:
        """Delete any reservations that have not completed checkout in time. Handle required integrations."""
        with transaction.atomic():
            # Lock the rows, so that a checkout that completes at the same time is not deleted.
            qs = self.all().unfinished().select_for_update(of=("self",))
            reservations: list[Reservation] = list(qs)

            pks = [reservation.pk for reservation in reservations]
            self.filter(pk__in=pks).delete()

        for reservation in reservations:
            if reservation.access_code_generated_at is not None:
                try:
                    PindoraClient.delete_reservation(reservation=reservation.ext_uuid)
                except Exception:  # noqa: BLE001
                    delete_pindora_reservation_task.delay(str(reservation.ext_uuid))

    def cancel_handled_with_payment_overdue(self) -> None:
        """Cancel all unpaid handled reservations that were not paid on time. Handle required integrations."""
        qs = self.all().unpaid_handled()

        reservation: Reservation
        for reservation in qs:
            if reservation.access_code_generated_at is not None:
                try:
                    PindoraClient.delete_reservation(reservation=reservation)
                except Exception:  # noqa: BLE001
                    delete_pindora_reservation_task.delay(str(reservation.ext_uuid))

            reservation.state = ReservationStateChoice.CANCELLED
            reservation.cancel_reason = ReservationCancelReasonChoice.NOT_PAID
            reservation.save(update_fields=["state", "cancel_reason"])

            EmailService.send_reservation_cancelled_email(reservation=reservation)

    def create_missing_statistics(self, *, limit: int, batch_size: int) -> None:
        """
        Create missing statistics for at most `limit` reservations that don't have any.
        Each batch is saved in its own transaction. A failed batch is logged, and the next batch is still run.
        """
        # Statistics for older reservations are pruned as expired. Creating them again would only get them pruned again.
        retention_cutoff = statistics_retention_cutoff()

        missing_statistics = (
            self
            .all()
            .filter(reservation_statistic__isnull=True)
            .exclude(created_at__lte=retention_cutoff)
            .order_by("pk")
        )
        reservation_pks = list(missing_statistics.values_list("pk", flat=True)[:limit])

        for batch in itertools.batched(reservation_pks, batch_size, strict=False):
            try:
                self.model.objects.filter(pk__in=batch).upsert_statistics()
            except IntegrityError as error:
                SentryLogger.log_exception(
                    error,
                    details="Failed to create missing reservation statistics.",
                    reservation_pks=list(batch),
                )
