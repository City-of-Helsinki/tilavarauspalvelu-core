import datetime
from typing import TYPE_CHECKING, Any, Literal, Self, TypeVar

from django.conf import settings
from django.contrib.postgres.aggregates import ArrayAgg
from django.db import models
from django.db.models import Exists, OuterRef, Subquery
from django.db.models.functions import Coalesce
from lookup_property import L

from tilavarauspalvelu.enums import (
    ApplicationRoundStatusChoice,
    ApplicationStatusChoice,
    ApplicationSubscriptionStatus,
    ReservationStateChoice,
)
from tilavarauspalvelu.models import Application, ApplicationSection, Reservation, Unit
from tilavarauspalvelu.models._base import ModelManager, ModelQuerySet
from utils.date_utils import local_date, utc_datetime
from utils.mixins import SerializableModelManagerMixin

if TYPE_CHECKING:
    from collections.abc import Iterable

__all__ = [
    "ApplicationManager",
    "ApplicationQuerySet",
    "add_units_for_joined_applications",
    "add_units_for_permissions",
]


_TModel_co = TypeVar("_TModel_co", bound=Application, covariant=True, default=Application)
_TRow_co = TypeVar("_TRow_co", covariant=True, default=Application)


class ApplicationQuerySet(ModelQuerySet[_TModel_co, _TRow_co]):
    def has_status_in(self, statuses: list[str]) -> Self:
        return self.filter(L(status__in=statuses))

    def preferred_unit_name_alias(self, *, lang: Literal["fi", "en", "sv"]) -> Self:
        # Name of the unit of the most preferred reservation unit
        # of the first event created for this application

        return self.alias(
            **{
                f"preferred_unit_name_{lang}": Subquery(
                    queryset=(
                        ApplicationSection.objects
                        .all()
                        .preferred_unit_name_alias(lang=lang)
                        .annotate(preferred_unit_name=models.F(f"preferred_unit_name_{lang}"))
                        .filter(application=models.OuterRef("pk"))
                        .order_by("pk")
                        .values("preferred_unit_name")[:1]
                    ),
                    output_field=models.CharField(),
                ),
            },
        )

    def order_by_preferred_unit_name(self, *, lang: Literal["fi", "en", "sv"], desc: bool = False) -> Self:
        return self.preferred_unit_name_alias(lang=lang).order_by(
            models.OrderBy(models.F(f"preferred_unit_name_{lang}"), descending=desc),
        )

    def order_by_status(self, *, desc: bool = False) -> Self:
        return self.order_by(L("status_sort_order").order_by(descending=desc))

    def order_by_applicant(self, *, desc: bool = False) -> Self:
        return self.order_by(L("applicant").order_by(descending=desc))

    def order_by_applicant_type(self, *, desc: bool = False) -> Self:
        return self.order_by(L("applicant_type_sort_order").order_by(descending=desc))

    def _fetch_all(self) -> None:
        super()._fetch_all()
        if "FETCH_UNITS_FOR_PERMISSIONS_FLAG" in self._hints:
            self._hints.pop("FETCH_UNITS_FOR_PERMISSIONS_FLAG", None)
            self._add_units_for_permissions()

    def with_permissions(self) -> Self:
        """Indicates that we need to fetch units for permissions checks when the queryset is evaluated."""
        self._hints["FETCH_UNITS_FOR_PERMISSIONS_FLAG"] = True
        return self

    def _add_units_for_permissions(self) -> None:
        # Only `with_permissions` sets the flag that runs this, and it is used on model querysets.
        items: list[Application] = list(self._result_cache or [])  # type: ignore[arg-type]
        add_units_for_permissions(items)

    def should_send_in_allocation_email(self) -> Self:
        """Get all applications that need the "application in allocation" notification to be sent."""
        return self.filter(
            L(application_round__status=ApplicationRoundStatusChoice.IN_ALLOCATION.value),
            L(status=ApplicationStatusChoice.IN_ALLOCATION.value),
            in_allocation_notification_sent_at__isnull=True,
            application_sections__isnull=False,
        )

    def should_send_handled_email(self) -> Self:
        """Get all applications that need the "application handled" notification to be sent."""
        sections = ApplicationSection.objects.filter(application=OuterRef("pk"))
        return self.filter(
            L(application_round__status=ApplicationRoundStatusChoice.RESULTS_SENT.value),
            L(status=ApplicationStatusChoice.RESULTS_SENT.value),
            Exists(sections),
            results_ready_notification_sent_at__isnull=True,
        )

    def delete_expired_applications(self) -> None:
        cutoff_date = local_date() - datetime.timedelta(days=settings.REMOVE_EXPIRED_APPLICATIONS_OLDER_THAN_DAYS)
        self.filter(
            L(status__in=[ApplicationStatusChoice.EXPIRED, ApplicationStatusChoice.CANCELLED])
            & L(application_round__status=ApplicationRoundStatusChoice.RESULTS_SENT)
            & models.Q(application_round__application_period_ends_at__date__lte=cutoff_date)
        ).delete()


class ApplicationManager(SerializableModelManagerMixin, ModelManager[Application, ApplicationQuerySet]):
    def cancel_reservations_of_unconfirmed_applications(self) -> None:
        """
        Cancel the future reservations of paid applications that the applicants did not confirm
        before the confirmation deadline of their round.
        """
        now = utc_datetime()

        # The past paid reservations of a cancelled application still require confirmation.
        # Without this filter, the task would check the application again on every run.
        application_pk = OuterRef("pk")
        future_reservations = Reservation.objects.filter(
            reservation_series__allocated_time_slot__reservation_unit_option__application_section__application=application_pk,
            begins_at__gt=now,
            state__in=ReservationStateChoice.states_going_to_occur,
        )

        applications = (
            self
            .filter(
                L(requires_confirmation=True),
                Exists(future_reservations),
                application_round__confirmation_deadline__lte=now,
            )
            .filter(
                models.Q(subscription__isnull=True)
                | models.Q(subscription__status=ApplicationSubscriptionStatus.CANCELLED),
            )
            .select_related("application_round")
        )

        for application in applications:
            application.actions.cancel_reservations_if_not_confirmed()


def add_units_for_permissions(applications: list[Application]) -> None:
    """
    Fetch the units and unit groups for the permission checks of the applications in one query.
    This works like a 'prefetch_related' for 'units_for_permissions'.
    """
    if not applications:
        return

    units = (
        Unit.objects
        .prefetch_related("unit_groups")
        .filter(reservation_units__reservation_unit_options__application_section__application__in=applications)
        .annotate(
            application_ids=Coalesce(
                ArrayAgg(
                    "reservation_units__reservation_unit_options__application_section__application",
                    distinct=True,
                    filter=(
                        models.Q(reservation_units__isnull=False)
                        & models.Q(reservation_units__reservation_unit_options__isnull=False)
                    ),
                ),
                models.Value([]),
            )
        )
        .distinct()
    )

    for application in applications:
        application.units_for_permissions = [unit for unit in units if application.pk in unit.application_ids]


def add_units_for_joined_applications(instances: Iterable[models.Model], *, path: list[str]) -> None:
    """
    Fetch the units for the permission checks of the applications that a queryset loaded with a join.
    The path has the names of the relations from the instances to the application.
    """
    applications: list[Application] = []
    for instance in instances:
        related: Any = instance
        for name in path:
            # Reading a relation that is not loaded would make a query for each row.
            related = related._meta.get_field(name).get_cached_value(related, default=None)
            if related is None:
                break

        # A prefetched application has its units already, see 'ApplicationQuerySet.with_permissions'.
        if related is not None and not hasattr(related, "_units_for_permissions"):
            applications.append(related)

    add_units_for_permissions(applications)
