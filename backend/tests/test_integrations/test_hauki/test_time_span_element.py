import copy
import datetime
from typing import TYPE_CHECKING, Any, NamedTuple

import pytest
from graphene_django_extensions.testing.utils import parametrize_helper
from whenever import Instant, TimeDelta

from tilavarauspalvelu.enums import HaukiResourceState
from tilavarauspalvelu.integrations.opening_hours.time_span_element import TimeSpanElement
from utils.date_utils import DEFAULT_TIMEZONE

from tests.test_integrations.test_hauki.test_reservable_time_spans_client import _get_date

if TYPE_CHECKING:
    from tilavarauspalvelu.integrations.opening_hours.hauki_api_types import HaukiAPIOpeningHoursResponseTime


class TimeSpanElementParams(NamedTuple):
    time_element_changes: dict[str, Any]
    expected: TimeSpanElement | None


@pytest.mark.parametrize(
    **parametrize_helper(
        {
            "Status: Open": TimeSpanElementParams(
                time_element_changes={"resource_state": HaukiResourceState.OPEN},
                expected=None,
            ),
            "Start time greater than end time": TimeSpanElementParams(
                time_element_changes={
                    "start_time": "10:00:00",
                    "end_time": "08:00:00",
                },
                expected=None,
            ),
            "Valid reservable": TimeSpanElementParams(
                time_element_changes={
                    "resource_state": HaukiResourceState.OPEN_AND_RESERVABLE,
                    "start_time": "10:00:00",
                    "end_time": "12:00:00",
                },
                expected=TimeSpanElement(
                    start_datetime=Instant(_get_date(day=1, hour=10)),
                    end_datetime=Instant(_get_date(day=1, hour=12)),
                    is_reservable=True,
                ),
            ),
            "Valid closed": TimeSpanElementParams(
                time_element_changes={
                    "resource_state": HaukiResourceState.CLOSED,
                    "start_time": "10:00:00",
                    "end_time": "12:00:00",
                },
                expected=TimeSpanElement(
                    start_datetime=Instant(_get_date(day=1, hour=10)),
                    end_datetime=Instant(_get_date(day=1, hour=12)),
                    is_reservable=False,
                ),
            ),
            "End time on the next day": TimeSpanElementParams(
                time_element_changes={
                    "resource_state": HaukiResourceState.CLOSED,
                    "start_time": "10:00:00",
                    "end_time": "12:00:00",
                    "end_time_on_next_day": True,
                },
                expected=TimeSpanElement(
                    start_datetime=Instant(_get_date(day=1, hour=10)),
                    end_datetime=Instant(_get_date(day=2, hour=12)),
                    is_reservable=False,
                ),
            ),
            "Full day reservation": TimeSpanElementParams(
                time_element_changes={
                    "resource_state": HaukiResourceState.OPEN_AND_RESERVABLE,
                    "start_time": None,
                    "end_time": None,
                    "end_time_on_next_day": True,
                },
                expected=TimeSpanElement(
                    start_datetime=Instant(_get_date(day=1, hour=0)),
                    end_datetime=Instant(_get_date(day=2, hour=0)),
                    is_reservable=True,
                ),
            ),
        },
    )
)
def test__TimeSpanElement__create_from_time_element(
    time_element_changes: dict[str, Any], expected: TimeSpanElement | None
) -> None:
    time_element_kwargs: dict[str, Any] = {
        "name": "",
        "description": "",
        "start_time": None,
        "end_time": None,
        "end_time_on_next_day": False,
        "resource_state": HaukiResourceState.UNDEFINED,
        "full_day": False,
        "periods": [],
    }
    time_element_kwargs.update(time_element_changes)
    # The parameters change only some keys of the full time element above.
    time_element: HaukiAPIOpeningHoursResponseTime = time_element_kwargs  # type: ignore[assignment]

    time_span = TimeSpanElement.create_from_time_element(
        date=datetime.date(2023, 1, 1),
        timezone=DEFAULT_TIMEZONE,
        time_element=time_element,
    )

    assert time_span == expected


def test__TimeSpanElement__copy() -> None:
    time_span = TimeSpanElement(
        start_datetime=Instant(_get_date(day=1, hour=10)),
        end_datetime=Instant(_get_date(day=2, hour=12)),
        is_reservable=False,
        buffer_time_before=TimeDelta(minutes=15),
        buffer_time_after=TimeDelta(minutes=30),
    )
    copied = copy.copy(time_span)

    assert copied is not time_span
    assert copied == time_span
    assert copied.buffer_time_before == TimeDelta(minutes=15)
    assert copied.buffer_time_after == TimeDelta(minutes=30)


# The clocks move from 04:00 back to 03:00 on the night of 2026-10-25, so the hour from 03:00 to 04:00 occurs twice.
def test__TimeSpanElement__overlaps_with__in_the_repeated_hour_of_a_daylight_saving_time_change() -> None:
    time_span_in_first_hour = TimeSpanElement(
        start_datetime=Instant(datetime.datetime(2026, 10, 25, 3, 0, tzinfo=DEFAULT_TIMEZONE, fold=0)),
        end_datetime=Instant(datetime.datetime(2026, 10, 25, 3, 50, tzinfo=DEFAULT_TIMEZONE, fold=0)),
        is_reservable=False,
    )
    time_span_in_second_hour = TimeSpanElement(
        start_datetime=Instant(datetime.datetime(2026, 10, 25, 3, 10, tzinfo=DEFAULT_TIMEZONE, fold=1)),
        end_datetime=Instant(datetime.datetime(2026, 10, 25, 3, 20, tzinfo=DEFAULT_TIMEZONE, fold=1)),
        is_reservable=True,
    )

    assert time_span_in_first_hour.overlaps_with(time_span_in_second_hour) is False
    assert time_span_in_second_hour.overlaps_with(time_span_in_first_hour) is False
    assert time_span_in_first_hour.duration_minutes == 50
