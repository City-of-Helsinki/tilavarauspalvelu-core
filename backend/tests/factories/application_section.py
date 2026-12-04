from __future__ import annotations

import datetime
from typing import TYPE_CHECKING, Any, Self

import factory
from factory import fuzzy

from tilavarauspalvelu.enums import ApplicationSectionStatusChoice, Weekday
from tilavarauspalvelu.models import ApplicationSection

from ._base import (
    FakerFI,
    ForeignKeyFactory,
    GenericDjangoModelFactory,
    ModelFactoryBuilder,
    ReverseForeignKeyFactory,
    coerce_date,
)

if TYPE_CHECKING:
    from tilavarauspalvelu.models import Application

__all__ = [
    "ApplicationSectionBuilder",
    "ApplicationSectionFactory",
]


class ApplicationSectionFactory(GenericDjangoModelFactory[ApplicationSection]):
    class Meta:
        model = ApplicationSection

    name = FakerFI("word")
    num_persons = fuzzy.FuzzyInteger(low=1, high=1000)

    reservations_begin_date = factory.LazyAttribute(
        lambda i: coerce_date(i.application.application_round.reservation_period_begin_date),
    )
    reservations_end_date = factory.LazyAttribute(
        lambda i: coerce_date(i.application.application_round.reservation_period_end_date),
    )

    reservation_min_duration = datetime.timedelta(hours=1)
    reservation_max_duration = datetime.timedelta(hours=2)
    applied_reservations_per_week = fuzzy.FuzzyInteger(low=1, high=7)

    application = ForeignKeyFactory("tests.factories.ApplicationFactory")

    purpose = ForeignKeyFactory("tests.factories.ReservationPurposeFactory", required=True)
    age_group = ForeignKeyFactory("tests.factories.AgeGroupFactory", required=True)
    price_option = ForeignKeyFactory("tests.factories.PriceOptionFactory")
    sport = ForeignKeyFactory("tests.factories.SportFactory")
    participant_gender = ForeignKeyFactory("tests.factories.ParticipantGenderFactory")

    reservation_unit_options = ReverseForeignKeyFactory("tests.factories.ReservationUnitOptionFactory")
    suitable_time_ranges = ReverseForeignKeyFactory("tests.factories.SuitableTimeRangeFactory")

    @classmethod
    def create_in_status_unallocated(cls, **kwargs: Any) -> ApplicationSection:
        return ApplicationSectionBuilder().unallocated().create(**kwargs)

    @classmethod
    def create_in_status_in_allocation(cls, **kwargs: Any) -> ApplicationSection:
        return ApplicationSectionBuilder().in_allocation().create(**kwargs)

    @classmethod
    def create_in_status_handled(cls, **kwargs: Any) -> ApplicationSection:
        return ApplicationSectionBuilder().handled().create(**kwargs)

    @classmethod
    def create_in_status_rejected(cls, **kwargs: Any) -> ApplicationSection:
        return ApplicationSectionBuilder().rejected().create(**kwargs)


class ApplicationSectionBuilder(ModelFactoryBuilder[ApplicationSection]):
    factory = ApplicationSectionFactory

    def with_status(self, status: ApplicationSectionStatusChoice) -> Self:
        match status:
            case ApplicationSectionStatusChoice.UNALLOCATED:
                return self.unallocated()
            case ApplicationSectionStatusChoice.IN_ALLOCATION:
                return self.in_allocation()
            case ApplicationSectionStatusChoice.HANDLED:
                return self.handled()
            case ApplicationSectionStatusChoice.REJECTED:
                return self.rejected()

    def unallocated(self) -> Self:
        """
        Create an unallocated application section:
        - in a draft application
        - in an open application round
        - with a single reservation unit option
        """
        from .application import ApplicationBuilder

        for key, value in ApplicationBuilder().draft(sections=False).kwargs.items():
            self.kwargs.setdefault(f"application__{key}", value)

        self.kwargs["reservation_unit_options__is_rejected"] = False
        return self

    def in_allocation(self) -> Self:
        """
        Create an unallocated application section:
        - in an application in allocation
        - in an application round in allocation
        - with a single reservation unit option
        """
        from .application import ApplicationBuilder

        for key, value in ApplicationBuilder().in_allocation(sections=False).kwargs.items():
            self.kwargs.setdefault(f"application__{key}", value)

        self.kwargs["reservation_unit_options__is_rejected"] = False
        return self

    def handled(self, *, allocations: bool = True) -> Self:
        """
        Create a handled application section:
        - in an application in allocation
        - in an application round in allocation
        - with a single reservation unit option with a single allocation
        - with 1 applied reservations per week
        """
        from .application import ApplicationBuilder

        for key, value in ApplicationBuilder().in_allocation(sections=False).kwargs.items():
            self.kwargs.setdefault(f"application__{key}", value)

        self.kwargs["applied_reservations_per_week"] = 1
        self.kwargs["reservation_unit_options__is_rejected"] = False

        if allocations:
            self.kwargs["reservation_unit_options__allocated_time_slots__day_of_the_week"] = Weekday.MONDAY

        return self

    def rejected(self) -> Self:
        """
        Create a rejected application section:
        - in an application in allocation
        - in an application round in allocation
        - without any allocated reservation unit options
        """
        from .application import ApplicationBuilder

        for key, value in ApplicationBuilder().in_allocation(sections=False).kwargs.items():
            self.kwargs.setdefault(f"application__{key}", value)

        self.kwargs["applied_reservations_per_week"] = 1
        self.kwargs["reservation_unit_options__is_rejected"] = True
        self.kwargs["reservation_unit_options__is_locked"] = False
        return self

    def build(self, **kwargs: Any) -> ApplicationSection:
        factory_kwargs = self._factory_kwargs(kwargs)
        return self.factory.build(**factory_kwargs)

    def create(self, **kwargs: Any) -> ApplicationSection:
        factory_kwargs = self._factory_kwargs(kwargs)
        return self.factory.create(**factory_kwargs)

    def build_batch(self, size: int, **kwargs: Any) -> list[ApplicationSection]:
        factory_kwargs = self._factory_kwargs(kwargs)
        return self.factory.build_batch(size, **factory_kwargs)

    def create_batch(self, size: int, **kwargs: Any) -> list[ApplicationSection]:
        factory_kwargs = self._factory_kwargs(kwargs)
        return self.factory.create_batch(size, **factory_kwargs)

    # Internals

    def _factory_kwargs(self, kwargs: dict[str, Any]) -> dict[str, Any]:
        # The factory makes an option from 'reservation_unit_options__*' kwargs even with 'reservation_unit_options=[]'.
        # So the caller's options replace the option that the status methods add.
        builder_kwargs = self.kwargs
        if "reservation_unit_options" in kwargs:
            builder_kwargs = {
                key: value for key, value in self.kwargs.items() if not key.startswith("reservation_unit_options__")
            }

        return builder_kwargs | kwargs

    def in_application(self, application: Application) -> Self:
        for key in list(self.kwargs):
            if key.startswith("application"):
                del self.kwargs[key]

        self.kwargs.setdefault("application", application)
        return self
