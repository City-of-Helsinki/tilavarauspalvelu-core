import datetime

from factory import fuzzy

from tilavarauspalvelu.enums import Priority, Weekday
from tilavarauspalvelu.models import SuitableTimeRange

from ._base import ForeignKeyFactory, GenericDjangoModelFactory, ModelFactoryBuilder

__all__ = [
    "SuitableTimeRangeFactory",
]


class SuitableTimeRangeFactory(GenericDjangoModelFactory[SuitableTimeRange]):
    class Meta:
        model = SuitableTimeRange

    priority = fuzzy.FuzzyChoice(choices=Priority.values)
    day_of_the_week = fuzzy.FuzzyChoice(choices=Weekday.values)
    begin_time = datetime.time(12, 0)
    end_time = datetime.time(14, 0)

    application_section = ForeignKeyFactory("tests.factories.ApplicationSectionFactory")


class SuitableTimeRangeBuilder(ModelFactoryBuilder[SuitableTimeRange]):
    factory = SuitableTimeRangeFactory
