import { logError } from "@ui/modules/errors";
import { transformWeekday } from "ui/src/modules/conversion";
import { parseUIDateUnsafe, timeToMinutes, setMondayFirst } from "ui/src/modules/date-utils";
import type { Weekday } from "@gql/gql-types";
import type { TimeSelectionFormValues } from "@/schemas";

// NOTE Custom UTC date code because taking only the date part of Date results
// in the previous date in UTC+2 timezone
const MILLISECONDS_IN_DAY = 24 * 60 * 60 * 1000;

function eachDayOfInterval(start: number, end: number, stepDays = 1) {
  if (end < start || stepDays < 1) {
    return [];
  }
  const daysWithoutCeil = (end - start) / (MILLISECONDS_IN_DAY * stepDays);
  const days = Math.ceil(daysWithoutCeil);
  return Array.from({ length: days }).map((_, i) => i * (MILLISECONDS_IN_DAY * stepDays) + start);
}

// epoch is Thue (4)
function dayOfWeek(time: number): Weekday {
  const weekdayNumber = (Math.floor(time / MILLISECONDS_IN_DAY) + 4) % 7;
  return transformWeekday(setMondayFirst(weekdayNumber));
}

const min = (a: number, b: number) => (a < b ? a : b);
const max = (a: number, b: number) => (a > b ? a : b);
const utcDate = (d: Date) => Date.UTC(d.getFullYear(), d.getMonth(), d.getDate());

// The days are counted in UTC, so a DST change does not move them.
// The result is a calendar day, so return it at local midnight like the other dates of the UI.
// UTC midnight is the day before in a zone west of UTC.
function utcDayToLocalMidnight(time: number): Date {
  const day = new Date(time);
  return new Date(day.getUTCFullYear(), day.getUTCMonth(), day.getUTCDate());
}

export function generateReservations(props: TimeSelectionFormValues) {
  const vals = props;

  if (
    !vals.endTime ||
    !vals.startTime ||
    !vals.startingDate ||
    !vals.endingDate ||
    !vals.repeatOnDays ||
    !vals.repeatPattern
  ) {
    return [];
  }

  const { startingDate, startTime, endingDate, endTime, repeatPattern, repeatOnDays } = vals;

  if (repeatOnDays.length === 0) {
    return [];
  }

  try {
    const rawStartingDate = parseUIDateUnsafe(startingDate);
    const rawEndingDate = parseUIDateUnsafe(endingDate);
    if (Number.isNaN(rawStartingDate) || Number.isNaN(rawEndingDate)) {
      return [];
    }
    if (rawStartingDate > rawEndingDate) {
      return [];
    }
    const tStart = timeToMinutes(startTime);
    const tEnd = timeToMinutes(endTime);
    if (tStart >= tEnd) {
      return [];
    }

    const sDay = max(utcDate(new Date()), utcDate(parseUIDateUnsafe(startingDate)));

    // end date with time 23:59:59
    const eDay = utcDate(parseUIDateUnsafe(endingDate)) + (MILLISECONDS_IN_DAY - 1);
    const firstWeek = eachDayOfInterval(sDay, min(sDay + MILLISECONDS_IN_DAY * 7, eDay));

    return firstWeek
      .filter((time) => repeatOnDays.includes(dayOfWeek(time)))
      .flatMap((x) => eachDayOfInterval(x, eDay, repeatPattern === "weekly" ? 7 : 14))
      .map((day) => ({
        date: utcDayToLocalMidnight(day),
        startTime,
        endTime,
      }))
      .sort((a, b) => a.date.getTime() - b.date.getTime());
  } catch (err) {
    logError(err);
    // Date throws => don't crash
  }

  return [];
}
