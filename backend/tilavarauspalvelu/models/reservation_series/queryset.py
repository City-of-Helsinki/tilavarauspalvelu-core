from typing import TYPE_CHECKING, Self, TypeVar

from django.db import models
from lookup_property import L

from tilavarauspalvelu.enums import AccessType, ReservationStateChoice
from tilavarauspalvelu.models import Reservation, ReservationSeries
from tilavarauspalvelu.models._base import ModelManager, ModelQuerySet
from tilavarauspalvelu.models.application.queryset import add_units_for_joined_applications
from utils.date_utils import local_datetime
from utils.db import Now

if TYPE_CHECKING:
    from tilavarauspalvelu.models import ApplicationRound

__all__ = [
    "ReservationSeriesManager",
    "ReservationSeriesQuerySet",
]


_TModel_co = TypeVar("_TModel_co", bound=ReservationSeries, covariant=True, default=ReservationSeries)
_TRow_co = TypeVar("_TRow_co", covariant=True, default=ReservationSeries)


class ReservationSeriesQuerySet(ModelQuerySet[_TModel_co, _TRow_co]):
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
        all_series: list[ReservationSeries] = list(self._result_cache or [])  # type: ignore[arg-type]
        path = ["allocated_time_slot", "reservation_unit_option", "application_section", "application"]
        add_units_for_joined_applications(all_series, path=path)

    def requiring_access_code(self) -> Self:
        """Return all reservation series that should have an access code but don't."""
        return self.alias(
            has_missing_access_codes=models.Exists(
                queryset=Reservation.objects.filter(
                    reservation_series=models.OuterRef("pk"),
                    state=ReservationStateChoice.CONFIRMED,
                    access_type=AccessType.ACCESS_CODE,
                    access_code_generated_at=None,
                    ends_at__gt=Now(),
                ),
            )
        ).filter(has_missing_access_codes=True)

    def should_have_active_access_code(self) -> Self:
        """Return all reservation series should have an active access code."""
        return self.filter(L(should_have_active_access_code=True))

    def has_incorrect_access_code_is_active(self) -> Self:
        """
        Return all reservation series where the access code is active
        when it should be inactive, or vice versa.
        """
        return self.alias(
            has_incorrect_access_codes=models.Exists(
                queryset=Reservation.objects.filter(
                    (
                        (models.Q(access_code_is_active=True) & L(access_code_should_be_active=False))
                        | (models.Q(access_code_is_active=False) & L(access_code_should_be_active=True))
                    ),
                    access_code_generated_at__isnull=False,
                    ends_at__gt=local_datetime(),
                    reservation_series=models.OuterRef("pk"),
                ),
            )
        ).filter(has_incorrect_access_codes=True)

    def for_application_round(self, ref: ApplicationRound | models.OuterRef) -> Self:
        """Return all reservations series for the given application round."""
        lookup = "allocated_time_slot__reservation_unit_option__application_section__application__application_round"
        return self.filter(**{lookup: ref})


class ReservationSeriesManager(ModelManager[ReservationSeries, ReservationSeriesQuerySet]): ...
