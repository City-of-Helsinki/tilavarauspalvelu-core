from __future__ import annotations

from typing import TYPE_CHECKING, Literal, Self, TypeVar

from django.db import models
from django.db.models import Subquery
from lookup_property import L

from tilavarauspalvelu.enums import AccessType, ReservationStateChoice
from tilavarauspalvelu.models import ApplicationSection, Reservation, ReservationUnitOption
from tilavarauspalvelu.models._base import ModelManager, ModelQuerySet
from tilavarauspalvelu.models.application.queryset import add_units_for_permissions
from utils.date_utils import local_datetime
from utils.db import Now
from utils.mixins import SerializableModelManagerMixin

if TYPE_CHECKING:
    from tilavarauspalvelu.models import Application

__all__ = [
    "ApplicationSectionManager",
    "ApplicationSectionQuerySet",
]


_TModel_co = TypeVar("_TModel_co", bound=ApplicationSection, covariant=True, default=ApplicationSection)
_TRow_co = TypeVar("_TRow_co", covariant=True, default=ApplicationSection)


class ApplicationSectionQuerySet(ModelQuerySet[_TModel_co, _TRow_co]):
    def has_status_in(self, statuses: list[str]) -> Self:
        return self.filter(L(status__in=statuses))

    def has_application_status_in(self, statuses: list[str]) -> Self:
        return self.filter(L(application__status__in=statuses))

    def order_by_status(self, *, desc: bool = False) -> Self:
        return self.order_by(L("status_sort_order").order_by(descending=desc))

    def order_by_application_status(self, *, desc: bool = False) -> Self:
        return self.order_by(L("application__status_sort_order").order_by(descending=desc))

    def order_by_applicant(self, *, desc: bool = False) -> Self:
        return self.order_by(L("application__applicant").order_by(descending=desc))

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
        sections: list[ApplicationSection] = list(self._result_cache or [])  # type: ignore[arg-type]
        application_field = ApplicationSection._meta.get_field("application")

        # Reading an application that is not loaded would make a query for each row.
        # A prefetched application has its units already, see 'ApplicationQuerySet.with_permissions'.
        applications: list[Application] = []
        for section in sections:
            application: Application | None = application_field.get_cached_value(section, default=None)  # type: ignore[assignment]
            if application is not None and not hasattr(application, "_units_for_permissions"):
                applications.append(application)

        add_units_for_permissions(applications)

    def preferred_unit_name_alias(self, *, lang: Literal["fi", "en", "sv"]) -> Self:
        return self.alias(
            **{
                f"preferred_unit_name_{lang}": Subquery(
                    queryset=(
                        ReservationUnitOption.objects.filter(
                            application_section=models.OuterRef("pk"),
                            preferred_order=0,
                        ).values(f"reservation_unit__unit__name_{lang}")[:1]
                    ),
                    output_field=models.CharField(),
                ),
            },
        )

    def order_by_preferred_unit_name(self, *, lang: Literal["fi", "en", "sv"], desc: bool = False) -> Self:
        return self.preferred_unit_name_alias(lang=lang).order_by(
            models.OrderBy(models.F(f"preferred_unit_name_{lang}"), descending=desc),
        )

    def requiring_access_code(self) -> Self:
        """Return all application sections that should have an access code but don't."""
        return self.alias(
            has_missing_access_codes=models.Exists(
                queryset=(
                    Reservation.objects
                    .all()
                    .for_application_section(models.OuterRef("pk"))
                    .filter(
                        state=ReservationStateChoice.CONFIRMED,
                        access_type=AccessType.ACCESS_CODE,
                        access_code_generated_at=None,
                        ends_at__gt=Now(),
                    )
                ),
            )
        ).filter(has_missing_access_codes=True)

    def has_incorrect_access_code_is_active(self) -> Self:
        """
        Return all application sections where the access code is active
        when it should be inactive, or vice versa.
        """
        return self.alias(
            has_incorrect_access_codes=models.Exists(
                queryset=(
                    Reservation.objects
                    .all()
                    .for_application_section(models.OuterRef("pk"))
                    .filter(
                        (
                            (models.Q(access_code_is_active=True) & L(access_code_should_be_active=False))
                            | (models.Q(access_code_is_active=False) & L(access_code_should_be_active=True))
                        ),
                        access_code_generated_at__isnull=False,
                        ends_at__gt=local_datetime(),
                    )
                ),
            )
        ).filter(has_incorrect_access_codes=True)


class ApplicationSectionManager(
    SerializableModelManagerMixin,
    ModelManager[ApplicationSection, ApplicationSectionQuerySet],
): ...
