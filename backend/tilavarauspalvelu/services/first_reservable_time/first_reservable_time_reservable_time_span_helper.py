import math
from typing import TYPE_CHECKING

from whenever import Instant

from tilavarauspalvelu.exceptions import FirstReservableTimeError
from tilavarauspalvelu.integrations.opening_hours.time_span_element_utils import (
    find_time_spans_near_period,
    override_reservable_with_closed_time_spans,
)
from tilavarauspalvelu.services.first_reservable_time.utils import ReservableTimeOutput
from utils.date_utils import DEFAULT_TIMEZONE_ID

if TYPE_CHECKING:
    import datetime

    from tilavarauspalvelu.integrations.opening_hours.time_span_element import TimeSpanElement
    from tilavarauspalvelu.models import ReservableTimeSpan
    from tilavarauspalvelu.services.first_reservable_time.first_reservable_time_reservation_unit_helper import (
        ReservationUnitFirstReservableTimeHelper,
    )


class ReservableTimeSpanFirstReservableTimeHelper:
    """
    Helper class for finding the first reservable time for a ReservationUnit in a single ReservableTimeSpan.

    This helper is meant to be used only together with the `ReservationUnitFirstReservableTimeHelper` class.
    """

    parent: ReservationUnitFirstReservableTimeHelper
    reservable_time_span: ReservableTimeSpan

    start_datetime: Instant
    end_datetime: Instant

    def __init__(
        self,
        parent: ReservationUnitFirstReservableTimeHelper,
        reservable_time_span: ReservableTimeSpan,
    ) -> None:
        self.parent = parent
        self.reservable_time_span = reservable_time_span
        self.start_datetime = Instant(reservable_time_span.start_datetime)
        self.end_datetime = Instant(reservable_time_span.end_datetime)

    def calculate_first_reservable_time(self) -> ReservableTimeOutput:
        current_time_span = self.reservable_time_span.as_time_span_element()

        # Remove hard closed time spans from given reservable time span.
        # This might split it into multiple time spans, thus the list.
        normalised_time_spans: list[TimeSpanElement] = self._hard_normalise_time_span(current_time_span)

        # If there are no reservable time spans left, the ReservationUnit is closed during this time span.
        if not normalised_time_spans:
            return ReservableTimeOutput(is_closed=True, first_reservable_time=None)

        # The reservation unit is open here. If its maximum duration is shorter than
        # the minimum duration, no reservation fits in any time span.
        if self.parent.is_reservation_unit_max_duration_too_short:
            return ReservableTimeOutput(is_closed=False, first_reservable_time=None)

        # Next, remove all soft-closed time spans from the reservable time span.
        normalised_time_spans = self._soft_normalise_time_span(normalised_time_spans)
        if not normalised_time_spans:
            return ReservableTimeOutput(is_closed=False, first_reservable_time=None)

        # At this point we have removed all the closed time spans from the reservable time span.
        # Finally, try to find the first reservable time span from the left over reservable time spans.
        nearby_reservation_time_spans = self._find_closed_time_spans_near_reservable_time_span(
            self.parent.reservation_closed_time_spans,
        )
        first_reservable_time: datetime.datetime | None = self._find_first_reservable_time_span(
            normalised_reservable_time_spans=normalised_time_spans,
            reservation_time_spans=nearby_reservation_time_spans,
        )

        return ReservableTimeOutput(is_closed=False, first_reservable_time=first_reservable_time)

    def _hard_normalise_time_span(self, current_time_span: TimeSpanElement) -> list[TimeSpanElement]:
        """Remove Hard-Closed time spans from a TimeSpanElement."""
        nearby_hard_closed_time_spans = self._find_closed_time_spans_near_reservable_time_span(
            self.parent.hard_closed_time_spans,
        )
        combined_hard_closed_time_spans: list[TimeSpanElement] = (
            nearby_hard_closed_time_spans
            + current_time_span.generate_closed_time_spans_outside_filter(
                filter_time_start=self.parent.parent.filter_time_start,
                filter_time_end=self.parent.parent.filter_time_end,
            )
        )

        return override_reservable_with_closed_time_spans(
            reservable_time_spans=[current_time_span],
            closed_time_spans=combined_hard_closed_time_spans,
        )

    def _soft_normalise_time_span(self, hard_normalised_time_spans: list[TimeSpanElement]) -> list[TimeSpanElement]:
        """Remove Soft-Closed time spans from the reservable time span."""
        nearby_soft_closed_time_spans = self._find_closed_time_spans_near_reservable_time_span(
            self.parent.soft_closed_time_spans,
        )
        return override_reservable_with_closed_time_spans(
            reservable_time_spans=hard_normalised_time_spans,
            closed_time_spans=nearby_soft_closed_time_spans,
        )

    def _find_closed_time_spans_near_reservable_time_span(
        self,
        closed_time_spans: list[TimeSpanElement],
    ) -> list[TimeSpanElement]:
        """
        Skip the closed time spans that cannot affect this reservable time span.
        A busy reservation unit can have thousands of closed time spans, but only a few are near each day.
        """
        return find_time_spans_near_period(
            time_spans=closed_time_spans,
            start_datetime=self.start_datetime,
            end_datetime=self.end_datetime,
            longest_buffer=self.parent.longest_buffer,
        )

    def _find_first_reservable_time_span(
        self,
        *,
        normalised_reservable_time_spans: list[TimeSpanElement],
        reservation_time_spans: list[TimeSpanElement],
    ) -> datetime.datetime | None:
        """
        Find the first reservable time span for the ReservationUnit.

        Due to earlier normalisation, we know that `normalised_reservable_time_spans` (without buffers) and
        `reservation_time_spans` (with buffers) can never overlap.

        However, because the `normalised_reservable_time_spans` (with buffers from reservation_unit) and
        `reservation_time_spans` (without buffers) can overlap, so we need to process
        the `normalised_reservable_time_spans` one-by-one and check if they overlap with `reservation_time_spans`.

        If they do overlap, we need to shorten the `reservable_time_span` so that its buffer doesn't overlap with
        the `reservation`, while leaving the buffer size unchanged.

        After processing, we can check if the reservable_time_span is still long enough to fit the minimum duration.
        """
        minimum_duration_minutes = self.parent.minimum_duration_minutes

        for reservable_time_span in normalised_reservable_time_spans:
            if reservable_time_span is None:
                continue

            # The reservable time span inherits the buffer times from the ReservationUnit
            reservable_time_span.buffer_time_before = self.parent.buffer_time_before
            reservable_time_span.buffer_time_after = self.parent.buffer_time_after

            for reservation in reservation_time_spans:
                # Reservation (with buffers) can not overlap with the reservable time span (without buffers).
                if reservable_time_span.overlaps_with(reservation):
                    msg = "Reservable Time Span overlaps with Reservation buffer. This should never happen."
                    raise FirstReservableTimeError(msg)

                # Only continue forward if a buffered time span overlaps with a reservation (without buffers)
                if not reservation.overlaps_with(reservable_time_span):
                    continue  # No overlapping, skip

                # Reservation is inside the Before-buffer, shorten the reservable time span from the start
                # ┌────────────────────────────────────────────────────────────────┐
                # │ █ = Existing Reservation                                       │
                # │ ▁ = Reservable Time Span                                       │
                # │ ▄ = Reservable Time Span Buffer                                │
                # ├──────────────────────────┬─────────────────────────────────────┤
                # │ ▄▄▄▄▁▁▁▁▁▁ ->     ▄▄▄▄▁▁ │ Reservation starts in Before-buffer │
                # │ ████       -> ████       │                                     │
                # ├──────────────────────────┼─────────────────────────────────────┤
                # │     ▄▄▁▁▁▁ ->       ▄▄▁▁ │ Reservation ends in Before-buffer   │
                # │   ████     ->   ████     │                                     │
                # └──────────────────────────┴─────────────────────────────────────┘
                if (
                    reservable_time_span.buffered_start_datetime
                    <= reservation.end_datetime
                    <= reservable_time_span.start_datetime
                ):
                    overlap = reservation.end_datetime - reservable_time_span.buffered_start_datetime
                    reservable_time_span.start_datetime += overlap

                # Reservation is inside the After-buffer, shorten the reservable time span from the end
                # ┌──────────────────────────┬─────────────────────────────────────┐
                # │ ▁▁▁▁▄▄▄▄   -> ▁▁▄▄▄▄     │ Reservation starts in After-buffer  │
                # │       ████ ->       ████ │                                     │
                # ├──────────────────────────┼─────────────────────────────────────┤
                # │ ▁▁▁▁▁▁▄▄▄▄ -> ▁▁▄▄▄▄     │ Reservation ends in After-buffer    │
                # │       ████ ->       ████ │                                     │
                # └──────────────────────────┴─────────────────────────────────────┘
                elif (
                    reservable_time_span.end_datetime
                    <= reservation.start_datetime
                    <= reservable_time_span.buffered_end_datetime
                ):
                    overlap = reservable_time_span.buffered_end_datetime - reservation.start_datetime
                    reservable_time_span.end_datetime -= overlap

                # Reservable Time Span is now shorter than the minimum duration, so we can't use it.
                if reservable_time_span.duration_minutes < minimum_duration_minutes:
                    break

            # In case of an invalid start time due to normalisation, move to the next valid start time
            self._move_time_span_to_next_valid_start_time(reservable_time_span)

            if self._can_reservation_fit_inside_time_span(reservable_time_span):
                return reservable_time_span.start_datetime.to_tz(DEFAULT_TIMEZONE_ID).to_stdlib()

        return None

    def _move_time_span_to_next_valid_start_time(self, time_span: TimeSpanElement) -> None:
        """
        Move the given reservable time spans start time to the next valid start time based on the
        given reservation unit's settings and filter time start.

        ---

        For the start time to be valid, it must be at an interval that is valid for the ReservationUnit starting
        from the beginning of the ReservableTimeSpan. On the days after the first day of the ReservableTimeSpan,
        the intervals start from local midnight, like in the start time check of a new reservation.

        Examples:
        1.
          - ReservationUnit.reservation_start_interval is 30 minutes.
          - ReservableTimeSpan.start_datetime is 10:00.
          - A new reservation must start at 10:00, 10:30, 11:00, 11:30 etc.
        2.
          - ReservationUnit.reservation_start_interval is 90 minutes.
          - ReservableTimeSpan.start_datetime is 11:15.
          - A new reservation must start at 11:15, 12:45, 14:15, 15:45 etc.
        """
        reservation_unit = self.parent.reservation_unit
        interval_minutes = reservation_unit.actions.start_interval_minutes

        time_span.round_start_time_to_next_minute()

        local_start = time_span.start_datetime.to_tz(DEFAULT_TIMEZONE_ID)
        local_opening = self.start_datetime.to_tz(DEFAULT_TIMEZONE_ID)
        intervals_begin_at = max(local_opening, local_start.start_of("day"))

        # The intervals follow the wall clock, like in the start time check of a new reservation.
        wall_clock_start = local_start.to_plain()
        difference = wall_clock_start.difference(intervals_begin_at.to_plain(), naive_arithmetic_ok=True)
        difference_minutes = difference.total("minutes")

        minutes_past_interval = math.ceil(difference_minutes % interval_minutes)
        if minutes_past_interval == 0:
            return

        # Move the start time to the next valid interval by adding the difference between
        # interval_minutes and minutes_past_interval to the start time.
        # e.g. interval=30, overflow_minutes=15, start_time += (30-15 = 15) minutes
        next_wall_clock_start = wall_clock_start.add(
            minutes=interval_minutes - minutes_past_interval,
            naive_arithmetic_ok=True,
        )
        next_start = next_wall_clock_start.assume_tz(DEFAULT_TIMEZONE_ID, disambiguation="compatible")

        # A start time in the spring gap does not exist, so use the first interval after the gap.
        while next_start.to_plain() != next_wall_clock_start:
            next_wall_clock_start = next_wall_clock_start.add(minutes=interval_minutes, naive_arithmetic_ok=True)
            next_start = next_wall_clock_start.assume_tz(DEFAULT_TIMEZONE_ID, disambiguation="compatible")

        # "compatible" uses the first repeated autumn hour. It is too early if the time span starts in the second one.
        if next_start < local_start:
            next_start = next_wall_clock_start.assume_tz(DEFAULT_TIMEZONE_ID, disambiguation="later")

        time_span.start_datetime = next_start.to_instant()

    def _can_reservation_fit_inside_time_span(self, time_span: TimeSpanElement) -> bool:
        """
        Can the given TimeSpanElement fit a reservation for the ReservationUnit?

        We need to validate front, back and total duration separately because the buffers can be of different lengths.
        """
        minimum_duration_minutes = self.parent.minimum_duration_minutes

        # If this time span's duration is less than the minimum duration, it obviously can't fit.
        if time_span.duration_minutes < minimum_duration_minutes:
            return False

        # Validate duration with front buffers
        buffer_front_minutes = 0.0
        if self.parent.buffer_time_before:
            buffer_front_minutes = self.parent.buffer_time_before.total("minutes")
            if time_span.front_buffered_duration_minutes < (buffer_front_minutes + minimum_duration_minutes):
                return False

        # Validate duration with back buffers
        buffer_back_minutes = 0.0
        if self.parent.buffer_time_after:
            buffer_back_minutes = self.parent.buffer_time_after.total("minutes")
            if time_span.back_buffered_duration_minutes < (minimum_duration_minutes + buffer_back_minutes):
                return False

        # Validate duration with front and back buffers together
        buffered_minimum_duration_minutes = minimum_duration_minutes + buffer_front_minutes + buffer_back_minutes
        return buffered_minimum_duration_minutes <= time_span.buffered_duration_minutes
