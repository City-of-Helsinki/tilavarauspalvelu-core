/** Checks if a reservation can be made or changed. New reservations and edits both use these functions. */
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

/// Converts time spans into a map of days with their time spans.
/// A day can have many time spans, and a time span can cover many days.
export function generateReservableMap(reservableTimeSpanList: ReadonlyArray<ReservableTimeSpanType>): ReservableMap {
  const converted = reservableTimeSpanList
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
      if (isBefore(end, new Date())) {
        return null;
      }
      // A long time span that began in the past starts from the start of today.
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
  for (const timeRange of converted) {
    if (!isSameDay(timeRange.start, timeRange.end)) {
      const start = startOfDay(timeRange.start);
      const end = endOfDay(timeRange.end);
      for (let i = start; i < end; i = addDays(i, 1)) {
        const day = dateToKey(i);
        const start_ = dayMax([timeRange.start, i]);
        const end_ = dayMin([timeRange.end, endOfDay(i)]);
        if (start_ == null || end_ == null) {
          continue;
        }
        const value = {
          start: start_,
          end: end_,
        };
        const list = map.get(day) ?? [];
        list.push(value);
        map.set(day, list);
      }
    } else {
      const day = dateToKey(new Date(timeRange.start));
      const list = map.get(day) ?? [];
      list.push(timeRange);
      map.set(day, list);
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
  activeApplicationRounds: activeApplicationRoundList,
  reservableTimes: reservableTimeMap,
  blockingReservations: blockingReservationList,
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

  // Use the real end. The normalized end makes the interval 1 ms shorter.
  const intervalMinutes = getIntervalMinutes(reservationStartInterval);
  if (differenceInMinutes(end, start) % intervalMinutes !== 0) {
    return false;
  }

  if (minReservationDuration) {
    const duration = differenceInSeconds(new Date(end), new Date(start));
    if (!(duration >= minReservationDuration)) {
      return false;
    }
  }
  if (maxReservationDuration) {
    const duration = differenceInSeconds(new Date(end), new Date(start));
    if (!(duration <= maxReservationDuration)) {
      return false;
    }
  }

  if (!isStartTimeValid(start, reservableTimeMap, reservationStartInterval)) {
    return false;
  }

  if (
    !isRangeReservable_({
      range: [start, end],
      reservableTimes: reservableTimeMap,
      reservationBeginsAt: reservationBeginsAt ? new Date(reservationBeginsAt) : undefined,
      reservationEndsAt: reservationEndsAt ? new Date(reservationEndsAt) : undefined,
      reservationsMaxDaysBefore: reservationsMaxDaysBefore ?? 0,
      reservationsMinDaysBefore: reservationsMinDaysBefore ?? 0,
      activeApplicationRounds: activeApplicationRoundList,
    })
  ) {
    return false;
  }

  // This is the slowest check, so run it last. blockingReservations has the reservations of all days.
  const otherList = blockingReservationList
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
  const isBufferCollision = otherList.some((r) => hasCollisions(r, reservation));
  if (isBufferCollision) {
    return false;
  }

  return true;
}

export type TimeFrameSlot = { start: Date; end: Date };
export function isStartTimeValid(date: Date, timeSlotMap: ReservableMap, interval: ReservationStartInterval): boolean {
  const slotsForDay = timeSlotMap.get(dateToKey(date));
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
  reservableTimes: reservableTimeMap,
  reservationBeginsAt,
  reservationEndsAt,
  reservationsMinDaysBefore,
  reservationsMaxDaysBefore,
  activeApplicationRounds: activeApplicationRoundList,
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
  const slotList = generateSlots(start, end, ReservationStartInterval.Interval_15Minutes);

  const resultList = slotList.map((slot) => areReservableTimesAvailable(reservableTimeMap, slot));
  if (!resultList.every(Boolean)) {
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
  const collides = range.some((slot) => doesSlotCollideWithApplicationRounds(slot, activeApplicationRoundList));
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

/// Buffers can overlap each other, but a buffer cannot overlap the other reservation.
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

  const slotList = [];
  const intervalMinutes = getIntervalMinutes(reservationStartInterval);

  for (let i = new Date(start); i < end; i = addMinutes(i, intervalMinutes)) {
    slotList.push(i);
  }

  return slotList;
}

function areReservableTimesAvailable(reservableTimeMap: ReservableMap, slotDate: Date): boolean {
  const reservableTimesForDay = reservableTimeMap.get(dateToKey(slotDate));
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
  // A max days before of 0 means no limit.
  const isBeforeMaxDaysBefore = maxDaysBefore === 0 || !isAfter(start, maxDay);
  const isAfterMinDaysBefore = !isBefore(start, minStart);
  return isLegalTimeframe && isAfterMinDaysBefore && isBeforeMaxDaysBefore;
}

function doesSlotCollideWithApplicationRounds(slot: Date, roundList: ReadonlyArray<RoundPeriod>): boolean {
  if (roundList.length === 0) return false;

  return roundList.some((round) => {
    const start = parseApiDateAsHelsinkiStartOfDay(round.reservationPeriodBeginDate);
    const end = parseApiDateAsHelsinkiEndOfDay(round.reservationPeriodEndDate);
    if (!start || !end) {
      return false;
    }
    return isWithinInterval(slot, { start, end });
  });
}

function areSlotsReservable(
  slotList: Date[],
  reservableTimeMap: ReservableMap,
  minStart: Date,
  reservationsMaxDaysBefore: number,
  reservationBeginsAt?: Date,
  reservationEndsAt?: Date,
  activeApplicationRoundList: ReadonlyArray<RoundPeriod> = []
): boolean {
  return slotList.every(
    (slotDate) =>
      isSlotWithinTimeframe(slotDate, minStart, reservationsMaxDaysBefore, reservationBeginsAt, reservationEndsAt) &&
      areReservableTimesAvailable(reservableTimeMap, slotDate) &&
      !doesSlotCollideWithApplicationRounds(slotDate, activeApplicationRoundList)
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
  reservableTimes: reservableTimeMap,
  activeApplicationRounds: activeApplicationRoundList,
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
        reservableTimeMap,
        minStart,
        reservationsMaxDaysBefore,
        reservationBeginsAt,
        reservationEndsAt,
        activeApplicationRoundList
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
  durationOptions: durationOptionList,
}: {
  start: Date;
  end: Date;
  reservationUnit: Pick<
    ReservationUnitNode,
    "minReservationDuration" | "maxReservationDuration" | "reservationStartInterval"
  >;
  durationOptions: Array<{ label: string; value: number }>;
}): { start: Date; end: Date } | null {
  const { minReservationDuration, reservationStartInterval } = reservationUnit;
  const minReservationDurationMinutes = getMinReservationDuration(reservationUnit);
  const maxReservationDurationMinutes = getMaxReservationDuration(reservationUnit);

  const minEnd = addSeconds(start, minReservationDuration ?? 0);
  const originalDuration = differenceInMinutes(end, start);

  // Snap the duration to the interval. The drag and drop can give 30 minute steps
  // when the interval is 60 minutes, and the backend rejects them.
  const interval = getIntervalMinutes(reservationStartInterval);
  const newStart = start;
  let duration = clampDuration(
    originalDuration,
    minReservationDurationMinutes,
    maxReservationDurationMinutes,
    durationOptionList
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

// The backend allows an empty value, so use a default.
export function getMinReservationDuration(
  reservationUnit: Pick<ReservationUnitNode, "minReservationDuration">
): number {
  return reservationUnit.minReservationDuration ? reservationUnit.minReservationDuration / 60 : 30;
}

// The backend allows an empty value, so use a default.
export function getMaxReservationDuration(
  reservationUnit: Pick<ReservationUnitNode, "maxReservationDuration">
): number {
  return reservationUnit.maxReservationDuration ? reservationUnit.maxReservationDuration / 60 : Number.MAX_SAFE_INTEGER;
}

// The Duration select breaks if the value is undefined or outside the bounds of the reservation unit.
export function clampDuration(
  duration: number,
  minReservationDurationMinutes: number,
  maxReservationDurationMinutes: number,
  durationOptionList: Array<{ label: string; value: number }>
): number {
  const initialDuration = Math.max(minReservationDurationMinutes, durationOptionList[0]?.value ?? 0);
  return Math.min(Math.max(duration, initialDuration), maxReservationDurationMinutes);
}
