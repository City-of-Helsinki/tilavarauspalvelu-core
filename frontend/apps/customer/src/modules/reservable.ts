/** Common functions for checking if a reservation is valid
 *  If it can be made, or if it can be changed
 *  Used by both new reservations and editing existing ones.
 */
import { gql } from "@apollo/client";
import {
  differenceInSeconds,
  isValid,
  addMinutes,
  areIntervalsOverlapping,
  startOfDay,
  isAfter,
  addDays,
  isBefore,
  isWithinInterval,
  addSeconds,
  endOfDay,
  isSameDay,
  addMilliseconds,
  differenceInMinutes,
} from "date-fns";
import type { SlotProps } from "ui/src/components/calendar/Calendar";
import { getIntervalMinutes } from "ui/src/modules/conversion";
import {
  formatApiDateInHelsinki,
  formatApiDateUnsafe,
  parseApiDate,
  parseApiDateAsHelsinkiEndOfDay,
  parseApiDateAsHelsinkiStartOfDay,
} from "ui/src/modules/date-utils";
import { dayMax, dayMin } from "ui/src/modules/helpers";
import { ReservationStartInterval, ReservationStateChoice } from "@gql/gql-types";
import type {
  ReservationNode,
  IsReservableFieldsFragment,
  ReservableTimeSpanType,
  Maybe,
  ReservationUnitNode,
  BlockingReservationFieldsFragment,
} from "@gql/gql-types";

export type RoundPeriod = {
  reservationPeriodBeginDate: string;
  reservationPeriodEndDate: string;
};

type BufferCollideCheckReservation = Pick<
  ReservationNode,
  "beginsAt" | "endsAt" | "isBlocked" | "bufferTimeBefore" | "bufferTimeAfter"
>;

export type ReservableMapKey = string; // format: "yyyy-mm-dd"
export type ReservableMap = Map<ReservableMapKey, Array<{ start: Date; end: Date }>>;

export function dateToKey(date: Date): ReservableMapKey {
  return formatApiDateUnsafe(date);
}

/// This function converts a time span array into a map of days with the time spans
// Cases:
// - multiple time spans on the same day
// - single time span spanning multiple days
// - a time span that starts on the previous day and ends on the next day
export function generateReservableMap(reservableTimeSpans: ReadonlyArray<ReservableTimeSpanType>): ReservableMap {
  const converted = reservableTimeSpans
    .map((n) => {
      if (n.startDatetime == null || n.endDatetime == null) {
        return null;
      }
      const end = new Date(n.endDatetime);
      const start = new Date(n.startDatetime);
      if (Number.isNaN(start.getTime()) || Number.isNaN(end.getTime())) {
        return null;
      }
      if (isBefore(end, start)) {
        return null;
      }
      // remove all days that are in the past
      if (isBefore(end, new Date())) {
        return null;
      }
      // remove all past times while preserving today (long interval)
      if (isBefore(start, startOfDay(new Date()))) {
        start.setTime(startOfDay(new Date()).getTime());
      }
      // 00:00 end time breaks comparisons
      if (end.getTime() === startOfDay(end).getTime()) {
        end.setTime(addMilliseconds(end, -1).getTime());
      }
      return { start, end };
    })
    .filter((n): n is NonNullable<typeof n> => n != null);

  const map: ReservableMap = new Map();
  for (const n of converted) {
    if (!isSameDay(n.start, n.end)) {
      const start = startOfDay(n.start);
      const end = endOfDay(n.end);
      for (let i = start; i < end; i = addDays(i, 1)) {
        const day = dateToKey(i);
        const start_ = dayMax([n.start, i]);
        const end_ = dayMin([n.end, endOfDay(i)]);
        if (start_ == null || end_ == null) {
          continue;
        }
        const val = {
          start: start_,
          end: end_,
        };
        const arr = map.get(day) ?? [];
        arr.push(val);
        map.set(day, arr);
      }
    } else {
      // the simplest case is when the start and end are on the same day
      const day = dateToKey(new Date(n.start));
      const arr = map.get(day) ?? [];
      arr.push(n);
      map.set(day, arr);
    }
  }

  return map;
}

export function isSlotWithinReservationTime({
  start,
  reservationBeginsAt,
  reservationEndsAt,
}: {
  start: Date;
  reservationBeginsAt?: Date;
  reservationEndsAt?: Date;
}): boolean {
  // Same rule as `is_reservable_at` in the backend.
  // If the window begins after it ends, the unit is closed between the two times.
  const isAfterBegin = reservationBeginsAt == null || !isBefore(start, reservationBeginsAt);
  const isBeforeEnd = reservationEndsAt == null || isBefore(start, reservationEndsAt);
  if (reservationBeginsAt == null || reservationEndsAt == null) {
    return isAfterBegin && isBeforeEnd;
  }
  if (reservationBeginsAt.getTime() === reservationEndsAt.getTime()) {
    return false;
  }
  if (isBefore(reservationBeginsAt, reservationEndsAt)) {
    return isAfterBegin && isBeforeEnd;
  }
  return isAfterBegin || isBeforeEnd;
}

export type ReservationUnitReservableProps = {
  range: {
    start: Date;
    end: Date;
  };
  reservationUnit: Omit<IsReservableFieldsFragment, "reservableTimeSpans">;
  reservableTimes: ReservableMap;
  blockingReservations: ReadonlyArray<BlockingReservationFieldsFragment>;
  activeApplicationRounds: ReadonlyArray<RoundPeriod>;
};

export const IS_RESERVABLE_FRAGMENT = gql`
  fragment IsReservableFields on ReservationUnitNode {
    id
    bufferTimeBefore
    bufferTimeAfter
    reservableTimeSpans(startDate: $beginDate, endDate: $endDate) {
      startDatetime
      endDatetime
    }
    maxReservationDuration
    minReservationDuration
    reservationStartInterval
    reservationsMaxDaysBefore
    reservationsMinDaysBefore
    reservationBeginsAt
    reservationEndsAt
  }
`;

const shouldReservationBlock = (r: Pick<ReservationNode, "state">) => {
  return r.state !== ReservationStateChoice.Denied && r.state !== ReservationStateChoice.Cancelled;
};

export function isRangeReservable({
  range,
  reservationUnit,
  activeApplicationRounds,
  reservableTimes,
  blockingReservations,
}: ReservationUnitReservableProps): boolean {
  const {
    bufferTimeBefore,
    bufferTimeAfter,
    maxReservationDuration,
    minReservationDuration,
    reservationStartInterval,
    reservationsMaxDaysBefore,
    reservationsMinDaysBefore,
    reservationBeginsAt,
    reservationEndsAt,
  } = reservationUnit;
  const { start, end } = range;

  if (!isValid(start) || !isValid(end)) {
    return false;
  }

  const normalizedEnd = addMilliseconds(end, -1);
  if (isBefore(normalizedEnd, start)) {
    return false;
  }

  // check interval length
  // can't use normalized end because that would make the interval 1ms shorter
  const intervalMinutes = getIntervalMinutes(reservationStartInterval);
  if (differenceInMinutes(end, start) % intervalMinutes !== 0) {
    return false;
  }

  if (minReservationDuration) {
    const dur = differenceInSeconds(new Date(end), new Date(start));
    if (!(dur >= minReservationDuration)) {
      return false;
    }
  }
  if (maxReservationDuration) {
    const dur = differenceInSeconds(new Date(end), new Date(start));
    if (!(dur <= maxReservationDuration)) {
      return false;
    }
  }

  if (!isStartTimeValid(start, reservableTimes, reservationStartInterval)) {
    return false;
  }

  if (
    !isRangeReservable_({
      range: [start, end],
      reservableTimes,
      reservationBeginsAt: reservationBeginsAt ? new Date(reservationBeginsAt) : undefined,
      reservationEndsAt: reservationEndsAt ? new Date(reservationEndsAt) : undefined,
      reservationsMaxDaysBefore: reservationsMaxDaysBefore ?? 0,
      reservationsMinDaysBefore: reservationsMinDaysBefore ?? 0,
      activeApplicationRounds,
    })
  ) {
    return false;
  }

  // This is the slowest part of the function => run it last
  // because the reservationSet includes every reservation not just for the selected day
  const others = blockingReservations
    .filter((x) => shouldReservationBlock(x))
    .filter((r) => {
      const rStart = new Date(r.beginsAt);
      const rEnd = new Date(r.endsAt);
      if (addDays(rEnd, 1) < start || addDays(rStart, -1) >= end) {
        return false;
      }
      return true;
    });
  const reservation = {
    start,
    end,
    bufferTimeBefore,
    bufferTimeAfter,
  };
  const isBufferCollision = others.some((r) => hasCollisions(r, reservation));
  if (isBufferCollision) {
    return false;
  }

  return true;
}

export type TimeFrameSlot = { start: Date; end: Date };
/// checks that the start time is valid for the interval of the reservation unit
export function isStartTimeValid(date: Date, timeSlots: ReservableMap, interval: ReservationStartInterval): boolean {
  const slotsForDay = timeSlots.get(dateToKey(date));
  if (slotsForDay == null) {
    return false;
  }
  const intervalMins = getIntervalMinutes(interval);
  return slotsForDay
    .filter((x) => x.start <= date && x.end > date)
    .some((x) => differenceInMinutes(date, x.start) % intervalMins === 0);
}

function isRangeReservable_({
  range,
  reservableTimes,
  reservationBeginsAt,
  reservationEndsAt,
  reservationsMinDaysBefore,
  reservationsMaxDaysBefore,
  activeApplicationRounds,
}: {
  range: Date[];
  reservableTimes: ReservableMap;
  reservationsMinDaysBefore: number;
  reservationsMaxDaysBefore: number;
  reservationBeginsAt?: Date;
  reservationEndsAt?: Date;
  activeApplicationRounds: ReadonlyArray<RoundPeriod>;
}): boolean {
  const start = range[0];
  const end = range[1];
  if (!start || !end) {
    return false;
  }
  const slots = generateSlots(start, end, ReservationStartInterval.Interval_15Minutes);

  const res = slots.map((slot) => areReservableTimesAvailable(reservableTimes, slot));
  if (!res.every(Boolean)) {
    return false;
  }

  // The backend checks the reservation window and the days before for the begin time only.
  const isInFrame = isSlotWithinTimeframe(
    start,
    helsinkiStartOfDayFromToday(reservationsMinDaysBefore),
    reservationsMaxDaysBefore,
    reservationBeginsAt,
    reservationEndsAt
  );
  // The end is checked too. A reservation that ends at midnight when a round begins is not reservable.
  // The backend does the same: it compares the date of the end with the round days.
  const collides = range.some((slot) => doesSlotCollideWithApplicationRounds(slot, activeApplicationRounds));
  return isInFrame && !collides;
}

function getBufferedEventTimes(
  start: Date,
  end: Date,
  bufferTimeBefore: number,
  bufferTimeAfter: number,
  isBlocked?: Maybe<boolean>
): { start: Date; end: Date } {
  if (isBlocked) {
    return { start, end };
  }
  return {
    start: addSeconds(start, -bufferTimeBefore),
    end: addSeconds(end, bufferTimeAfter),
  };
}

/// check if a reservation or it's buffer would collide with a new reservation
/// buffer overlap is allowed but neither buffer can overlap with another reservation
function hasCollisions(
  reservation: BufferCollideCheckReservation,
  newReservation: {
    start: Date;
    end: Date;
    bufferTimeBefore: number;
    bufferTimeAfter: number;
  }
): boolean {
  const unbuf = {
    start: new Date(reservation.beginsAt),
    end: new Date(reservation.endsAt),
  };
  const bufferedNewReservation = getBufferedEventTimes(
    newReservation.start,
    newReservation.end,
    newReservation.bufferTimeBefore,
    newReservation.bufferTimeAfter
  );
  if (areIntervalsOverlapping(unbuf, bufferedNewReservation)) {
    return true;
  }
  const bufferedReservation = getBufferedEventTimes(
    new Date(reservation.beginsAt),
    new Date(reservation.endsAt),
    reservation.bufferTimeBefore,
    reservation.bufferTimeAfter,
    reservation.isBlocked
  );
  return areIntervalsOverlapping(bufferedReservation, newReservation);
}

function generateSlots(start: Date, end: Date, reservationStartInterval: ReservationStartInterval): Date[] {
  if (!start || !end || !reservationStartInterval) return [];

  const slots = [];
  const intervalMinutes = getIntervalMinutes(reservationStartInterval);

  for (let i = new Date(start); i < end; i = addMinutes(i, intervalMinutes)) {
    slots.push(i);
  }

  return slots;
}

function areReservableTimesAvailable(reservableTimes: ReservableMap, slotDate: Date): boolean {
  const reservableTimesForDay = reservableTimes.get(dateToKey(slotDate));
  if (reservableTimesForDay == null) {
    return false;
  }
  return reservableTimesForDay.some((slot) => {
    const startDate = slot.start;
    const endDate = slot.end;
    return startDate <= slotDate && endDate > slotDate;
  });
}

/**
 * The start of the day in Helsinki, the given number of calendar days from today in Helsinki.
 * The backend checks the min days before from the start of today in Helsinki (`validate_reservation_days_before`).
 * So a browser in another zone must not use `startOfDay`.
 */
function helsinkiStartOfDayFromToday(days: number): Date {
  const today = parseApiDate(formatApiDateInHelsinki(new Date()) ?? "");
  if (today == null) {
    return startOfDay(addDays(new Date(), days));
  }
  // Local midnight is only a carrier for the calendar day here. addDays keeps the day correct over DST changes.
  const day = formatApiDateUnsafe(addDays(today, days));
  return parseApiDateAsHelsinkiStartOfDay(day) ?? startOfDay(addDays(new Date(), days));
}

/// @param minStart the earliest allowed start, from `helsinkiStartOfDayFromToday`.
/// Calculate it once for all slots, not for each slot.
function isSlotWithinTimeframe(
  start: Date,
  minStart: Date,
  maxDaysBefore: number,
  reservationBeginsAt?: Date,
  reservationEndsAt?: Date
) {
  const isLegalTimeframe =
    isAfter(start, new Date()) && isSlotWithinReservationTime({ start, reservationBeginsAt, reservationEndsAt });
  const maxDay = addDays(new Date(), maxDaysBefore);
  // if max days === 0 => latest = today
  const isBeforeMaxDaysBefore = maxDaysBefore === 0 || !isAfter(start, maxDay);
  const isAfterMinDaysBefore = !isBefore(start, minStart);
  return isLegalTimeframe && isAfterMinDaysBefore && isBeforeMaxDaysBefore;
}

function doesSlotCollideWithApplicationRounds(slot: Date, rounds: ReadonlyArray<RoundPeriod>): boolean {
  if (rounds.length === 0) return false;

  return rounds.some((round) => {
    const start = parseApiDateAsHelsinkiStartOfDay(round.reservationPeriodBeginDate);
    const end = parseApiDateAsHelsinkiEndOfDay(round.reservationPeriodEndDate);
    if (!start || !end) {
      return false;
    }
    return isWithinInterval(slot, { start, end });
  });
}

function areSlotsReservable(
  slots: Date[],
  reservableTimes: ReservableMap,
  minStart: Date,
  reservationsMaxDaysBefore: number,
  reservationBeginsAt?: Date,
  reservationEndsAt?: Date,
  activeApplicationRounds: ReadonlyArray<RoundPeriod> = []
): boolean {
  return slots.every(
    (slotDate) =>
      // NOTE seems that the order of checks improves performance
      isSlotWithinTimeframe(slotDate, minStart, reservationsMaxDaysBefore, reservationBeginsAt, reservationEndsAt) &&
      areReservableTimesAvailable(reservableTimes, slotDate) &&
      !doesSlotCollideWithApplicationRounds(slotDate, activeApplicationRounds)
  );
}

type PropGetterProps = {
  reservableTimes: ReservableMap;
  activeApplicationRounds: ReadonlyArray<RoundPeriod>;
  reservationsMinDaysBefore: number;
  reservationsMaxDaysBefore: number;
  customValidation?: (arg: Date) => boolean;
  reservationBeginsAt?: Date;
  reservationEndsAt?: Date;
};
export const getSlotPropGetter = ({
  reservableTimes,
  activeApplicationRounds,
  reservationBeginsAt,
  reservationEndsAt,
  reservationsMinDaysBefore,
  reservationsMaxDaysBefore,
  customValidation,
}: PropGetterProps) => {
  // Calculate this once, not for each of the hundreds of calendar slots.
  // The caller memoizes the getter. If the page stays open past midnight, the value is one day old.
  // The backend still rejects a reservation that starts too early.
  const minStart = helsinkiStartOfDayFromToday(reservationsMinDaysBefore);
  return (date: Date): SlotProps => {
    if (
      areSlotsReservable(
        [date],
        reservableTimes,
        minStart,
        reservationsMaxDaysBefore,
        reservationBeginsAt,
        reservationEndsAt,
        activeApplicationRounds
      ) &&
      (customValidation ? customValidation(date) : true)
    ) {
      return {};
    }

    return {
      className: "rbc-timeslot-inactive",
    };
  };
};

/// Clamp the user selected start time and duration to the nearest interval
export function getBoundCheckedReservation({
  start,
  end,
  reservationUnit,
  durationOptions,
}: {
  start: Date;
  end: Date;
  reservationUnit: Pick<
    ReservationUnitNode,
    "minReservationDuration" | "maxReservationDuration" | "reservationStartInterval"
  >;
  durationOptions: Array<{ label: string; value: number }>;
}): { start: Date; end: Date } | null {
  // the next check is going to systematically fail unless the times are at least minReservationDuration apart
  const { minReservationDuration, reservationStartInterval } = reservationUnit;
  const minReservationDurationMinutes = getMinReservationDuration(reservationUnit);
  const maxReservationDurationMinutes = getMaxReservationDuration(reservationUnit);

  const minEnd = addSeconds(start, minReservationDuration ?? 0);
  // duration should never be smaller than the minimum duration option
  const originalDuration = differenceInMinutes(end, start);

  // start time and duration needs to be snapped to the nearest interval
  // i.e. case where the options are 60 mins apart but the drag and drop allows 30 mins increments
  // this causes backend validation errors
  const interval = getIntervalMinutes(reservationStartInterval);
  const newStart = start;
  let duration = clampDuration(
    originalDuration,
    minReservationDurationMinutes,
    maxReservationDurationMinutes,
    durationOptions
  );
  if (duration % interval !== 0) {
    duration = Math.ceil(duration / interval) * interval;
  }
  const newEnd = dayMax([end, minEnd, addMinutes(newStart, duration)]);
  if (newEnd == null || newStart == null) {
    return null;
  }
  return { start: newStart, end: newEnd };
}

// technically can be left empty (backend allows it)
export function getMinReservationDuration(
  reservationUnit: Pick<ReservationUnitNode, "minReservationDuration">
): number {
  return reservationUnit.minReservationDuration ? reservationUnit.minReservationDuration / 60 : 30;
}

// technically can be left empty (backend allows it)
export function getMaxReservationDuration(
  reservationUnit: Pick<ReservationUnitNode, "maxReservationDuration">
): number {
  return reservationUnit.maxReservationDuration ? reservationUnit.maxReservationDuration / 60 : Number.MAX_SAFE_INTEGER;
}

// Duration needs to always be within the bounds of the reservation unit
// and be defined otherwise the Duration select breaks (visual bugs)
export function clampDuration(
  duration: number,
  minReservationDurationMinutes: number,
  maxReservationDurationMinutes: number,
  durationOptions: Array<{ label: string; value: number }>
): number {
  const initialDuration = Math.max(minReservationDurationMinutes, durationOptions[0]?.value ?? 0);
  return Math.min(Math.max(duration, initialDuration), maxReservationDurationMinutes);
}
