import { groupBy } from "lodash-es";
import {
  gridToPattern,
  groupAvailability,
  isRangeOpen,
  mergeRanges,
  MINUTES_PER_DAY,
  patternToGrid,
  isShallowEqual,
} from "@ui/components/WeeklyPatternCalendar/engine";
import type {
  VisibleHours,
  WeeklyPatternAvailability,
  WeeklyPatternValue,
} from "@ui/components/WeeklyPatternCalendar/types";
import { Priority } from "../../gql/gql-types";
import type { ApplicationRoundTimeSlotNode, Weekday } from "../../gql/gql-types";
import { formatApiTimeUnsafe, timeToMinutes } from "./date-utils";
import { filterNonNullable } from "./helpers";

// Conversions between the API shapes of Suitable Time Ranges and Reservable Times and the Weekly Pattern Calendar.

export const SUITABLE_TIME_STEP_MINUTES = 15;

// Both apps always show the same frame, 07:00 to 24:00, whatever the opening hours are.
export const SUITABLE_TIME_VISIBLE_HOURS: VisibleHours = { beginMinutes: 7 * 60, endMinutes: MINUTES_PER_DAY };

export type SuitableTimeData = { priority: Priority };

export type SuitableTimeRangeValues = {
  dayOfTheWeek: Weekday;
  beginTime: string;
  endTime: string;
  priority: Priority;
};

export type ReservableTimeSlots = Readonly<
  Array<Pick<ApplicationRoundTimeSlotNode, "weekday" | "isClosed" | "reservableTimes">>
>;

// The API writes the end of the day as 00:00, which the calendar models as minute 1440.
export function endTimeToMinutes(time: string): number {
  return timeToMinutes(time) || MINUTES_PER_DAY;
}

// formatApiTimeUnsafe writes the end of the day (24:00) back as 00:00.
function minutesToTime(minutes: number): string {
  return formatApiTimeUnsafe(Math.floor(minutes / 60), minutes % 60);
}

/** A run of one priority on one day, in minutes. */
export type PriorityRun = { priority: Priority; beginMinutes: number; endMinutes: number };

/**
 * Which runs of one day are shorter than the minimum duration (in seconds), index for index.
 * `runs` must be in order, with touching runs of the same priority merged, as the calendar draws them.
 * A primary run must be long enough by itself. A short secondary run counts together with the runs it touches.
 * But a secondary run that touches a too short primary run is too short too.
 * For example, with a 60 min minimum, 60 min primary + 30 min secondary is fine.
 * In 30 min primary + 60 min secondary, only the primary is too short.
 */
export function findTooShortRuns(runList: ReadonlyArray<PriorityRun>, minDurationSeconds: number): boolean[] {
  return findTooShortReasons(runList, minDurationSeconds).map((reason) => reason != null);
}

/**
 * Why a run is too short, by the rules of `findTooShortRuns`.
 * `tooShort`: the run, or the block of runs it touches, is shorter than the minimum.
 * `nextToShortPrimary`: a secondary run that is too short only because it touches a too short primary run.
 */
export type TooShortReason = "tooShort" | "nextToShortPrimary";

/** Like `findTooShortRuns`, but with the reason for each too short run, and `null` for the fine ones. */
export function findTooShortReasons(
  runList: ReadonlyArray<PriorityRun>,
  minDurationSeconds: number
): Array<TooShortReason | null> {
  const isShort = (beginMinutes: number, endMinutes: number) => (endMinutes - beginMinutes) * 60 < minDurationSeconds;
  const isShortPrimary = (run: PriorityRun | undefined) =>
    run?.priority === Priority.Primary && isShort(run.beginMinutes, run.endMinutes);
  const doesTouch = (earlier: PriorityRun | undefined, later: PriorityRun | undefined) =>
    earlier != null && later != null && earlier.endMinutes === later.beginMinutes;

  return runList.map((run, index) => {
    if (run.priority === Priority.Primary) {
      return isShortPrimary(run) ? "tooShort" : null;
    }
    if (!isShort(run.beginMinutes, run.endMinutes)) {
      return null;
    }
    const before = runList[index - 1];
    const after = runList[index + 1];
    if ((doesTouch(before, run) && isShortPrimary(before)) || (doesTouch(run, after) && isShortPrimary(after))) {
      return "nextToShortPrimary";
    }
    // The block: this run and every run touching it, outwards in both directions.
    let first = run;
    for (const candidate of runList.slice(0, index).reverse()) {
      if (!doesTouch(candidate, first)) {
        break;
      }
      first = candidate;
    }
    let last = run;
    for (const candidate of runList.slice(index + 1)) {
      if (!doesTouch(last, candidate)) {
        break;
      }
      last = candidate;
    }
    return isShort(first.beginMinutes, last.endMinutes) ? "tooShort" : null;
  });
}

/**
 * The times as the calendar and the time list show them. A later range replaces an earlier one where they overlap.
 * Touching times of the same priority are joined. Validation uses these times too, so it judges what the user sees.
 */
export function listSuitableTimes(
  rangeList: ReadonlyArray<SuitableTimeRangeValues>
): WeeklyPatternValue<SuitableTimeData> {
  const step = SUITABLE_TIME_STEP_MINUTES;
  return gridToPattern(patternToGrid(toPattern(rangeList), step), step, isShallowEqual);
}

/**
 * Which of the listed times (from `listSuitableTimes`) are shorter than the minimum duration (in seconds), position
 * for position, by the rules of `findTooShortRuns` applied per day.
 */
export function findTooShortListed(
  listed: WeeklyPatternValue<SuitableTimeData>,
  minDurationSeconds: number
): boolean[] {
  const flagList = listed.map(() => false);
  const byDay = groupBy(
    listed.map((run, position) => ({ run, position })),
    ({ run }) => run.weekday
  );
  for (const entryList of Object.values(byDay)) {
    const runList = entryList.map(({ run: { beginMinutes, endMinutes, data } }) => ({
      priority: data.priority,
      beginMinutes,
      endMinutes,
    }));
    const results = findTooShortRuns(runList, minDurationSeconds);
    for (const [i, { position }] of entryList.entries()) {
      flagList[position] = results[i] ?? false;
    }
  }
  return flagList;
}

/** Whether any of the times as listed (see `listSuitableTimes`) is shorter than the minimum duration (in seconds). */
export function hasTooShortTimes(
  rangeList: ReadonlyArray<SuitableTimeRangeValues>,
  minDurationSeconds: number
): boolean {
  return findTooShortListed(listSuitableTimes(rangeList), minDurationSeconds).includes(true);
}

/**
 * How many reservations of the minimum duration (in seconds) fit side by side in the times.
 * The backend merges touching times of any priority, so each block of touching times fits as many as its length allows.
 */
export function countFittingReservations(
  rangeList: ReadonlyArray<Pick<SuitableTimeRangeValues, "dayOfTheWeek" | "beginTime" | "endTime">>,
  minDurationSeconds: number
): number {
  const byDay = groupBy(rangeList, (range) => range.dayOfTheWeek);
  let count = 0;
  for (const dayRangeList of Object.values(byDay)) {
    const blockList = mergeRanges(
      dayRangeList.map(({ beginTime, endTime }) => ({
        beginMinutes: timeToMinutes(beginTime),
        endMinutes: endTimeToMinutes(endTime),
      }))
    );
    for (const { beginMinutes, endMinutes } of blockList) {
      count += minDurationSeconds > 0 ? Math.floor(((endMinutes - beginMinutes) * 60) / minDurationSeconds) : 1;
    }
  }
  return count;
}

/** Whether every range is fully inside the opening hours, so that the user can apply for it. */
export function isInsideOpeningHours(
  rangeList: ReadonlyArray<Pick<SuitableTimeRangeValues, "dayOfTheWeek" | "beginTime" | "endTime">>,
  openingHourList: ReservableTimeSlots
): boolean {
  const open = groupAvailability(toAvailability(openingHourList));
  return rangeList.every(({ dayOfTheWeek, beginTime, endTime }) =>
    isRangeOpen(open[dayOfTheWeek], timeToMinutes(beginTime), endTimeToMinutes(endTime))
  );
}

export function toAvailability(slotList: ReservableTimeSlots): WeeklyPatternAvailability {
  return slotList.flatMap(({ weekday, isClosed, reservableTimes: reservableTimeList }) =>
    isClosed
      ? []
      : filterNonNullable(reservableTimeList).map(({ begin, end }) => ({
          weekday,
          beginMinutes: timeToMinutes(begin),
          endMinutes: endTimeToMinutes(end),
        }))
  );
}

export function toPattern(rangeList: ReadonlyArray<SuitableTimeRangeValues>): WeeklyPatternValue<SuitableTimeData> {
  return rangeList.map(({ dayOfTheWeek, beginTime, endTime, priority }) => ({
    weekday: dayOfTheWeek,
    beginMinutes: timeToMinutes(beginTime),
    endMinutes: endTimeToMinutes(endTime),
    data: { priority },
  }));
}

export function fromPattern(pattern: WeeklyPatternValue<SuitableTimeData>): SuitableTimeRangeValues[] {
  return pattern.map(({ weekday, beginMinutes, endMinutes, data }) => ({
    dayOfTheWeek: weekday,
    beginTime: minutesToTime(beginMinutes),
    endTime: minutesToTime(endMinutes),
    priority: data.priority,
  }));
}

export function priorityKey(priority: Priority): "primary" | "secondary" {
  return priority === Priority.Primary ? "primary" : "secondary";
}
