from __future__ import annotations

import datetime
import uuid
from decimal import Decimal
from typing import TYPE_CHECKING, ClassVar

from django.db import models
from django.db.models import Exists
from django.db.models.functions import Coalesce
from django.utils.translation import gettext_lazy as _
from lazy_managers import LazyModelAttribute, LazyModelManager
from lookup_property import L, lookup_property

from tilavarauspalvelu.enums import ApplicationSectionStatusChoice, ReservationStateChoice, Weekday
from utils.auditlog_util import AuditLogger
from utils.date_utils import utc_datetime
from utils.db import Now, SubqueryCount, SubquerySum
from utils.fields.model import TextChoicesField
from utils.mixins import SerializableModelMixin

if TYPE_CHECKING:
    from lazy_managers import LazyAttribute

    from tilavarauspalvelu.models import ReservationUnitOption, SuitableTimeRange
    from tilavarauspalvelu.models._base import OneToManyRelatedManager
    from tilavarauspalvelu.models.reservation_unit_option.queryset import ReservationUnitOptionQuerySet
    from tilavarauspalvelu.models.suitable_time_range.queryset import SuitableTimeRangeQuerySet

    from .actions import ApplicationSectionActions
    from .queryset import ApplicationSectionManager
    from .validators import ApplicationSectionValidator


__all__ = [
    "ApplicationSection",
]


class ApplicationSection(SerializableModelMixin, models.Model):
    """
    Represents a section of an application, which contains the reservation unit options
    and suitable time ranges that can be used fulfill the slot request included in it.
    """

    ext_uuid = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)  # ID for external systems

    name = models.CharField(max_length=100)
    num_persons = models.PositiveIntegerField()
    reservations_begin_date = models.DateField()
    reservations_end_date = models.DateField()

    # Slot request
    reservation_min_duration = models.DurationField()
    reservation_max_duration = models.DurationField()
    applied_reservations_per_week = models.PositiveIntegerField()

    # Sports application form
    sport_other = models.CharField(max_length=255, blank=True, default="")
    league_level = models.CharField(max_length=255, blank=True, default="")
    multiple_reservations_per_day_wish = models.TextField(blank=True, default="")

    application = models.ForeignKey(
        "tilavarauspalvelu.Application",
        related_name="application_sections",
        on_delete=models.CASCADE,
    )
    purpose = models.ForeignKey(
        "tilavarauspalvelu.ReservationPurpose",
        related_name="application_sections",
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
    )
    age_group = models.ForeignKey(
        "tilavarauspalvelu.AgeGroup",
        related_name="application_sections",
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
    )
    price_option = models.ForeignKey(
        "tilavarauspalvelu.PriceOption",
        related_name="application_sections",
        on_delete=models.PROTECT,
        blank=True,
        null=True,
    )
    sport = models.ForeignKey(
        "tilavarauspalvelu.Sport",
        related_name="application_sections",
        on_delete=models.PROTECT,
        blank=True,
        null=True,
    )
    participant_gender = models.ForeignKey(
        "tilavarauspalvelu.ParticipantGender",
        related_name="application_sections",
        on_delete=models.PROTECT,
        blank=True,
        null=True,
    )

    objects: ClassVar[ApplicationSectionManager] = LazyModelManager.new()
    actions: LazyAttribute[ApplicationSectionActions] = LazyModelAttribute.new()
    validators: LazyAttribute[ApplicationSectionValidator] = LazyModelAttribute.new()

    reservation_unit_options: OneToManyRelatedManager[ReservationUnitOption, ReservationUnitOptionQuerySet]
    suitable_time_ranges: OneToManyRelatedManager[SuitableTimeRange, SuitableTimeRangeQuerySet]

    class Meta:
        db_table = "application_section"
        base_manager_name = "objects"
        verbose_name = _("application section")
        verbose_name_plural = _("application sections")
        ordering = ["pk"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(reservations_begin_date__lte=models.F("reservations_end_date")),
                name="begin_date_before_end_date",
                violation_error_message=_("Reservations begin date must be before reservations end date."),
            ),
            models.CheckConstraint(
                condition=models.Q(reservation_min_duration__lte=models.F("reservation_max_duration")),
                name="min_duration_not_greater_than_max_duration",
                violation_error_message=_("Reservation min duration cannot be greater than reservation max duration."),
            ),
            models.CheckConstraint(
                condition=models.Q(applied_reservations_per_week__gte=1),
                name="applied_reservations_per_week_at_least_1",
                violation_error_message=_("Must apply for at least 1 reservation per week."),
            ),
            models.CheckConstraint(
                condition=models.Q(
                    # 1440 minutes = 24 hours (1 extra minute to include 24 hours exactly)
                    reservation_min_duration__in=[
                        datetime.timedelta(minutes=minutes) for minutes in range(15, 1441, 15)
                    ],
                    reservation_max_duration__in=[
                        datetime.timedelta(minutes=minutes) for minutes in range(15, 1441, 15)
                    ],
                ),
                name="durations_multiple_of_15_minutes_max_24_hours",
                violation_error_message=_(
                    "Reservation min and max durations must be multiples of 15 minutes, up to a maximum of 24 hours."
                ),
            ),
        ]

    # For GDPR API
    serialize_fields = (
        {"name": "name"},
        {"name": "multiple_reservations_per_day_wish"},
    )

    def __str__(self) -> str:
        return self.name

    @property
    def suitable_days_of_the_week(self) -> list[Weekday]:
        suitable = (
            self.suitable_time_ranges
            .distinct()
            .order_by(L("day_of_the_week_number").order_by())
            .values_list("day_of_the_week", flat=True)
        )
        return [Weekday(day) for day in suitable]

    @lookup_property
    def status() -> ApplicationSectionStatusChoice:
        return models.Case(  # type: ignore[return-value]
            models.When(
                # The application round has not yet moved to the allocation stage
                models.Q(application__application_round__application_period_ends_at__gte=Now()),
                then=models.Value(ApplicationSectionStatusChoice.UNALLOCATED.value),
            ),
            models.When(
                # Application Section has no allocations
                #  AND Application round has moved to handled stage
                #  OR all reservation unit options have been rejected
                condition=(
                    models.Q(
                        L(allocations=0)
                        & (
                            models.Q(application__application_round__handled_at__isnull=False)
                            | L(usable_reservation_unit_options=0)
                        )
                    )
                ),
                then=models.Value(ApplicationSectionStatusChoice.REJECTED.value),
            ),
            models.When(
                # The number of allocations equals the number of applied reservations per week
                # OR Section has at least one allocation
                #   AND Application round has moved to handled stage
                #   OR all reservation unit options have been rejected
                condition=(
                    L(allocations__gte=models.F("applied_reservations_per_week"))
                    | (
                        L(allocations__gt=0)
                        & (
                            models.Q(application__application_round__handled_at__isnull=False)
                            | L(usable_reservation_unit_options=0)
                        )
                    )
                ),
                then=models.Value(ApplicationSectionStatusChoice.HANDLED.value),
            ),
            # Otherwise, the section is still in allocation
            default=models.Value(ApplicationSectionStatusChoice.IN_ALLOCATION.value),
            output_field=TextChoicesField(enum=ApplicationSectionStatusChoice),
        )

    @status.override
    def _(self) -> ApplicationSectionStatusChoice:
        now = utc_datetime()
        if self.application.application_round.application_period_ends_at > now:
            return ApplicationSectionStatusChoice.UNALLOCATED

        reservation_unit_options = list(
            self.reservation_unit_options.annotate(
                num_of_allocations=Coalesce(
                    models.Count("allocated_time_slots"),
                    models.Value(0),
                ),
            ).all()
        )
        total_allocations = sum(option.num_of_allocations for option in reservation_unit_options)
        all_locked_or_rejected = all(option.is_locked or option.is_rejected for option in reservation_unit_options)

        if total_allocations >= self.applied_reservations_per_week:
            return ApplicationSectionStatusChoice.HANDLED

        is_application_round_handled = self.application.application_round.handled_at is not None
        if is_application_round_handled or all_locked_or_rejected:
            if total_allocations > 0:
                return ApplicationSectionStatusChoice.HANDLED
            return ApplicationSectionStatusChoice.REJECTED

        return ApplicationSectionStatusChoice.IN_ALLOCATION

    @lookup_property
    def allocations() -> int:
        from tilavarauspalvelu.models import AllocatedTimeSlot

        return Coalesce(  # type: ignore[return-value]
            SubqueryCount(
                queryset=(
                    AllocatedTimeSlot.objects.filter(
                        reservation_unit_option__application_section=models.OuterRef("id")
                    ).values("id")
                )
            ),
            models.Value(0),
        )

    @allocations.override
    def _(self) -> int:
        return sum(
            self.reservation_unit_options.annotate(
                num_of_allocations=Coalesce(
                    models.Count("allocated_time_slots"),
                    models.Value(0),
                ),
            ).values_list("num_of_allocations", flat=True)
        )

    @lookup_property
    def total_price() -> Decimal:
        """
        The sum of the prices of the reservations of this section that are going to occur.
        The reservations exist after the application round is handled.
        """
        from tilavarauspalvelu.models import ReservationPriceLine

        price_lines = (
            ReservationPriceLine.objects
            .filter(
                reservation__reservation_series__allocated_time_slot__reservation_unit_option__application_section=(
                    models.OuterRef("pk")
                ),
                reservation__state__in=ReservationStateChoice.states_going_to_occur,
            )
            .annotate(final_amount=Coalesce("override_amount", "amount"))
            .values("final_amount")
        )
        return Coalesce(  # type: ignore[return-value]
            SubquerySum(
                queryset=price_lines,
                aggregate_field="final_amount",
                output_field=models.DecimalField(max_digits=10, decimal_places=2),
            ),
            models.Value(Decimal("0.00")),
            output_field=models.DecimalField(max_digits=10, decimal_places=2),
        )

    @total_price.override
    def _(self) -> Decimal:
        from tilavarauspalvelu.models import ReservationPriceLine

        price_lines = ReservationPriceLine.objects.filter(
            reservation__reservation_series__allocated_time_slot__reservation_unit_option__application_section=self,
            reservation__state__in=ReservationStateChoice.states_going_to_occur,
        )
        result = price_lines.aggregate(
            total=Coalesce(
                models.Sum(Coalesce("override_amount", "amount")),
                models.Value(Decimal("0.00")),
                output_field=models.DecimalField(max_digits=10, decimal_places=2),
            ),
        )
        return result["total"]

    @lookup_property
    def usable_reservation_unit_options() -> int:
        from tilavarauspalvelu.models import ReservationUnitOption

        return Coalesce(  # type: ignore[return-value]
            SubqueryCount(
                queryset=(
                    ReservationUnitOption.objects
                    .filter(application_section=models.OuterRef("pk"))
                    .filter(is_rejected=False, is_locked=False)
                    .values("id")
                )
            ),
            models.Value(0),
        )

    @usable_reservation_unit_options.override
    def _(self) -> int:
        return self.reservation_unit_options.filter(is_rejected=False, is_locked=False).count()

    @lookup_property
    def status_sort_order() -> int:
        return models.Case(  # type: ignore[return-value]
            models.When(
                models.Q(L(status=ApplicationSectionStatusChoice.UNALLOCATED.value)),
                then=models.Value(1),
            ),
            models.When(
                models.Q(L(status=ApplicationSectionStatusChoice.IN_ALLOCATION.value)),
                then=models.Value(2),
            ),
            models.When(
                models.Q(L(status=ApplicationSectionStatusChoice.REJECTED.value)),
                then=models.Value(3),
            ),
            models.When(
                models.Q(L(status=ApplicationSectionStatusChoice.HANDLED.value)),
                then=models.Value(4),
            ),
            default=models.Value(5),
            output_field=models.IntegerField(),
        )

    @lookup_property
    def should_have_active_access_code() -> bool:
        """Should at least one reservation in this application section contain an active access code?"""
        from tilavarauspalvelu.models import Reservation

        exists = Exists(
            queryset=(
                Reservation.objects
                .all()
                .for_application_section(models.OuterRef("pk"))
                .filter(L(access_code_should_be_active=True))
            ),
        )
        return exists  # type: ignore[return-value]  # noqa: RET504

    @should_have_active_access_code.override
    def _(self) -> bool:
        from tilavarauspalvelu.models import Reservation

        return Reservation.objects.for_application_section(self).filter(L(access_code_should_be_active=True)).exists()

    @lookup_property
    def is_access_code_is_active_correct() -> bool:
        """Check if all reservations in the section have their access code's "is_active" state correctly set."""
        from tilavarauspalvelu.models import Reservation

        exists = ~Exists(
            queryset=Reservation.objects.for_application_section(models.OuterRef("pk")).filter(
                L(is_access_code_is_active_correct=False),
            ),
        )
        return exists  # type: ignore[return-value]  # noqa: RET504

    @is_access_code_is_active_correct.override
    def _(self) -> bool:
        from tilavarauspalvelu.models import Reservation

        return (
            not Reservation.objects
            .for_application_section(self)
            .filter(L(is_access_code_is_active_correct=False))
            .exists()
        )


AuditLogger.register(ApplicationSection)
