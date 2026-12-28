from typing import TYPE_CHECKING, Self, TypeVar

from django.db import models
from lookup_property import L

from tilavarauspalvelu.enums import AccessCodeState, AccessType
from tilavarauspalvelu.models import AllocatedTimeSlot, ReservationUnit
from tilavarauspalvelu.models._base import ModelManager, ModelQuerySet
from tilavarauspalvelu.models.application.queryset import add_units_for_joined_applications
from utils.date_utils import end_time_as_timedelta, merge_time_slots, time_as_timedelta

if TYPE_CHECKING:
    import datetime

    from tilavarauspalvelu.enums import Weekday
    from tilavarauspalvelu.models import ApplicationRound, ReservationUnitOption
    from utils.date_utils import TimeSlot


__all__ = [
    "AllocatedTimeSlotManager",
    "AllocatedTimeSlotQuerySet",
]


_TModel_co = TypeVar("_TModel_co", bound=AllocatedTimeSlot, covariant=True, default=AllocatedTimeSlot)
_TRow_co = TypeVar("_TRow_co", covariant=True, default=AllocatedTimeSlot)


class AllocatedTimeSlotQuerySet(ModelQuerySet[_TModel_co, _TRow_co]):
    def _fetch_all(self) -> None:
        super()._fetch_all()
        if "FETCH_APPLICATION_UNITS_FOR_PERMISSIONS_FLAG" in self._hints:
            self._hints.pop("FETCH_APPLICATION_UNITS_FOR_PERMISSIONS_FLAG", None)
            self._add_application_units_for_permissions()

    def with_application_permissions(self) -> Self:
        """Indicates that we need to fetch the units of the applications for permission checks."""
        self._hints["FETCH_APPLICATION_UNITS_FOR_PERMISSIONS_FLAG"] = True
        return self

    def _add_application_units_for_permissions(self) -> None:
        # Only `with_application_permissions` sets the flag that runs this, and it is used on model querysets.
        slots: list[AllocatedTimeSlot] = list(self._result_cache or [])  # type: ignore[arg-type]
        path = ["reservation_unit_option", "application_section", "application"]
        add_units_for_joined_applications(slots, path=path)

    def has_section_status_in(self, statuses: list[str]) -> Self:
        order = L("reservation_unit_option__application_section__status")
        return self.alias(application_section_status=order).filter(application_section_status__in=statuses)

    def order_by_allocated_time_of_week(self, *, desc: bool = False) -> Self:
        order = L("allocated_time_of_week")
        return self.alias(allocated_time_of_week=order).order_by(
            models.OrderBy(models.F("allocated_time_of_week"), descending=desc),
        )

    def order_by_application_status(self, *, desc: bool = False) -> Self:
        order = L("reservation_unit_option__application_section__application__status_sort_order")
        return self.alias(
            application_status_sort_order=order,
        ).order_by(
            models.OrderBy(models.F("application_status_sort_order"), descending=desc),
        )

    def order_by_application_section_status(self, *, desc: bool = False) -> Self:
        order = L("reservation_unit_option__application_section__status_sort_order")
        return self.alias(
            application_section_status_sort_order=order,
        ).order_by(
            models.OrderBy(models.F("application_section_status_sort_order"), descending=desc),
        )

    def order_by_applicant(self, *, desc: bool = False) -> Self:
        order = L("reservation_unit_option__application_section__application__applicant")
        return self.alias(applicant=order).order_by(models.OrderBy(models.F("applicant"), descending=desc))

    def order_by_day_of_the_week(self, *, desc: bool = False) -> Self:
        return self.alias(day_of_the_week_number=L("day_of_the_week_number")).order_by(
            models.OrderBy(models.F("day_of_the_week_number"), descending=desc)
        )

    def has_overlapping_allocations(
        self: AllocatedTimeSlotQuerySet,
        *,
        reservation_unit_option: ReservationUnitOption,
        begin_date: datetime.date,
        end_date: datetime.date,
        day_of_the_week: Weekday,
        begin_time: datetime.time,
        end_time: datetime.time,
    ) -> bool:
        """Check existing allocations for overlapping time slots."""
        time_slots: list[TimeSlot] = list(
            self
            .filter(
                day_of_the_week=day_of_the_week,
                reservation_unit_option__application_section__reservations_begin_date__lte=end_date,
                reservation_unit_option__application_section__reservations_end_date__gte=begin_date,
                reservation_unit_option__reservation_unit__in=(
                    reservation_unit_option.reservation_unit.actions.reservation_units_with_common_hierarchy
                ),
            )
            .order_by("begin_time")
            .values("begin_time", "end_time")
        )
        merged = merge_time_slots(time_slots)

        # If the allocated period overlaps with any of the merged periods,
        # it cannot be allocated. Otherwise, it can be allocated.
        begin = time_as_timedelta(begin_time)
        end = end_time_as_timedelta(end_time)
        return any(
            end_time_as_timedelta(slot["end_time"]) > begin and time_as_timedelta(slot["begin_time"]) < end
            for slot in merged
        )

    def affecting_allocations(
        self, *, reservation_unit: int, begin_date: datetime.date, end_date: datetime.date
    ) -> Self:
        return (
            self
            .distinct()
            .alias(
                affected_reservation_unit_ids=models.Subquery(
                    queryset=ReservationUnit.objects.filter(id=reservation_unit).affected_reservation_unit_ids,
                ),
            )
            .filter(
                # Allocated to any reservation unit in the given one's "space hierarchy".
                reservation_unit_option__reservation_unit__id__in=models.F("affected_reservation_unit_ids"),
                # Allocation period overlaps with the given period.
                reservation_unit_option__application_section__reservations_begin_date__lte=end_date,
                reservation_unit_option__application_section__reservations_end_date__gte=begin_date,
            )
        )

    def for_application_round(self, ref: ApplicationRound | models.OuterRef) -> Self:
        return self.filter(reservation_unit_option__application_section__application__application_round=ref)

    def has_access_code_state_in(self, states: list[str]) -> Self:
        return self.alias(
            access_code_state=models.Case(
                models.When(
                    ~L(reservation_series__used_access_types__contains=[AccessType.ACCESS_CODE]),
                    then=models.Value(AccessCodeState.ACCESS_CODE_NOT_REQUIRED.value),
                ),
                models.When(
                    L(reservation_series__is_access_code_is_active_correct=True),
                    then=models.Value(AccessCodeState.ACCESS_CODE_CREATED.value),
                ),
                default=models.Value(AccessCodeState.ACCESS_CODE_PENDING.value),
                output_field=models.CharField(),
            ),
        ).filter(access_code_state__in=states)


class AllocatedTimeSlotManager(ModelManager[AllocatedTimeSlot, AllocatedTimeSlotQuerySet]): ...
