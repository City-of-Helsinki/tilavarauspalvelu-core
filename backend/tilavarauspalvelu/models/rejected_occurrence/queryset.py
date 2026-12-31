from typing import Self, TypeVar

from lookup_property import L

from tilavarauspalvelu.models import RejectedOccurrence
from tilavarauspalvelu.models._base import ModelManager, ModelQuerySet
from tilavarauspalvelu.models.application.queryset import add_units_for_joined_applications

__all__ = [
    "RejectedOccurrenceManager",
    "RejectedOccurrenceQuerySet",
]


_TModel_co = TypeVar("_TModel_co", bound=RejectedOccurrence, covariant=True, default=RejectedOccurrence)
_TRow_co = TypeVar("_TRow_co", covariant=True, default=RejectedOccurrence)


class RejectedOccurrenceQuerySet(ModelQuerySet[_TModel_co, _TRow_co]):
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
        occurrences: list[RejectedOccurrence] = list(self._result_cache or [])  # type: ignore[arg-type]
        path = [
            "reservation_series",
            "allocated_time_slot",
            "reservation_unit_option",
            "application_section",
            "application",
        ]
        add_units_for_joined_applications(occurrences, path=path)

    def order_by_applicant(self, *, desc: bool = False) -> Self:
        applicant_ref = (
            "reservation_series"
            "__allocated_time_slot"
            "__reservation_unit_option"
            "__application_section"
            "__application"
            "__applicant"
        )
        return self.order_by(L(applicant_ref).order_by(descending=desc))

    def order_by_rejection_reason(self, *, desc: bool = False) -> Self:
        return self.order_by(L("rejection_reason_sort_order").order_by(descending=desc))


class RejectedOccurrenceManager(ModelManager[RejectedOccurrence, RejectedOccurrenceQuerySet]): ...
