import { isValid, isAfter, parse } from "date-fns";
import { fromZonedTime } from "date-fns-tz";
import { EXPECTED_TIMEZONE } from "@ui/modules/const";
import type { DayT } from "@ui/modules/const";
/* eslint-disable-next-line import/no-cycle */
import { API_DATE_FORMAT, UI_DATE_FORMAT } from "@ui/modules/date-utils/formatting";
/* eslint-disable-next-line import/no-cycle */
import { formatDate, formatTime } from "./formatting";
import type { TimeStruct } from "./types";

const DATE_ONLY_REGEX = /^\d{4}-\d{2}-\d{2}$/;

/**
 * Converts an API date string (yyyy-MM-dd) to a Date object at local midnight.
 * Use it for a calendar day that the UI shows or sends back, such as a form value.
 * A date has no time zone. The UI formats dates in the local time zone of the browser,
 * so a date must be parsed in the same zone. If not, the UI shows and sends a different day.
 * To compare a date with an exact time, such as a reservation slot, use
 * `parseApiDateAsHelsinkiStartOfDay` or `parseApiDateAsHelsinkiEndOfDay` instead.
 * A string with a time component is parsed as an ISO date time.
 */
export function parseApiDate(date: string): Date | null {
  if (!date) return null;

  try {
    const parsedDate = DATE_ONLY_REGEX.test(date) ? parse(date, API_DATE_FORMAT, new Date()) : new Date(date);
    return isValidDate(parsedDate) ? parsedDate : null;
  } catch {
    return null;
  }
}

/**
 * Converts an API date string (yyyy-MM-dd) to the first moment of that day in Helsinki.
 * Use it to compare a date with an exact time, such as a reservation slot.
 * The backend checks these dates in Helsinki, so the result does not depend on the zone of the browser.
 * @example parseApiDateAsHelsinkiStartOfDay("2026-05-31") // 2026-05-30T21:00:00.000Z
 */
export function parseApiDateAsHelsinkiStartOfDay(date: string): Date | null {
  return parseApiDateAtHelsinkiTime(date, "00:00:00.000");
}

/**
 * Converts an API date string (yyyy-MM-dd) to the last moment of that day in Helsinki.
 * Use it to compare the last day of a period with an exact time, such as a reservation slot.
 * The backend checks these dates in Helsinki, so the result does not depend on the zone of the browser.
 * @example parseApiDateAsHelsinkiEndOfDay("2026-05-31") // 2026-05-31T20:59:59.999Z
 */
export function parseApiDateAsHelsinkiEndOfDay(date: string): Date | null {
  return parseApiDateAtHelsinkiTime(date, "23:59:59.999");
}

function parseApiDateAtHelsinkiTime(date: string, time: string): Date | null {
  if (!date || !DATE_ONLY_REGEX.test(date)) return null;
  // Validate the day first. `fromZonedTime` moves an impossible day, such as 2023-02-30, to the next month.
  if (!isValidDate(parse(date, API_DATE_FORMAT, new Date()))) return null;

  const parsedDate = fromZonedTime(`${date}T${time}`, EXPECTED_TIMEZONE);
  return isValidDate(parsedDate) ? parsedDate : null;
}

/** Parses a UI date (d.M.yyyy) at local midnight. Returns null if it is invalid. */
export function parseUIDate(date: string): Date | null {
  if (!date) return null;

  try {
    const parsedDate = parse(date, UI_DATE_FORMAT, new Date());
    return isValidDate(parsedDate) ? parsedDate : null;
  } catch {
    return null;
  }
}

/** Same as parseUIDate, but throws if the date is invalid. */
export function parseUIDateUnsafe(date: string): Date {
  const uiDate = parseUIDate(date);
  if (uiDate == null) {
    throw new Error("Invalid date: " + date);
  }
  return uiDate;
}

/** Formats a Date, an API date or a UI date as a UI date. A string that does not parse gives the current date. */
export function dateForInput(date: Date | string): string {
  if (date instanceof Date) {
    const formatted = formatDate(date, {});
    return formatted || "";
  }
  const apiDate = parseApiDate(date);
  if (apiDate) {
    const formatted = formatDate(apiDate, {});
    return formatted || "";
  }
  const uiDate = parseUIDate(date);
  if (uiDate) {
    const formatted = formatDate(uiDate, {});
    return formatted || "";
  }
  const formatted = formatDate(new Date(), {});
  return formatted || "";
}

/** Parses a time in H:mm or HH:mm. Returns null if it is invalid. */
export function parseStringTimeStruct(timeString: string): TimeStruct | null {
  // Seconds and fractions after the minutes are ignored, such as "15:30:00" from the API.
  const match = /^(\d{1,2}):(\d{2})(:|$)/.exec(timeString);
  if (match == null) {
    return null;
  }

  const hours = Number(match[1]);
  const minutes = Number(match[2]);
  if (hours > 23 || minutes > 59) {
    return null;
  }

  return { hours, minutes, seconds: 0 };
}

/** Formats a Date or a time string as HH:mm. An invalid value gives the current time. */
export function timeForInput(time: Date | string): string {
  if (time instanceof Date) {
    const formatted = formatTime(time);
    if (formatted) {
      return formatted;
    }
    const fallback = formatTime(new Date());
    return fallback || "00:00";
  }
  const timeStruct = parseStringTimeStruct(time);
  if (timeStruct != null) {
    return `${String(timeStruct.hours ?? 0).padStart(2, "0")}:${String(timeStruct.minutes ?? 0).padStart(2, "0")}`;
  }
  const date = new Date(time);
  if (isValidDate(date)) {
    return formatTime(date);
  }
  const fallback = formatTime(new Date());
  return fallback || "00:00";
}

/** True if the date is valid and after the year 1000. The year check filters out wrong parse results. */
export function isValidDate(date: Date): boolean {
  return date != null && isValid(date) && isAfter(date, new Date("1000-01-01"));
}

/** Minutes since midnight. The date and the seconds are dropped. */
export function dateToMinutes(date: Date | null): number | null {
  if (!date || !isValidDate(date)) {
    return null;
  }
  return date.getHours() * 60 + date.getMinutes();
}

export function minutesToHoursString(
  minutes: number,
  { trailingMinutes = false }: Readonly<{ trailingMinutes?: boolean }> = {}
): string {
  const hours = Math.floor(minutes / 60);
  const remainingMinutes = minutes % 60;
  const shouldShowMinutes = trailingMinutes || remainingMinutes > 0;
  if (shouldShowMinutes) {
    return `${hours}:${remainingMinutes < 10 ? `0${remainingMinutes}` : remainingMinutes}`;
  }
  return `${hours}`;
}

/** Converts "HH:mm" or "HH:mm:ss" to minutes. A string that does not parse gives 0. The range is not checked. */
export function timeToMinutes(time: string): number {
  const [hours, minutes] = time.split(":").map(Number);
  if (hours != null && minutes != null && Number.isFinite(hours) && Number.isFinite(minutes)) {
    return hours * 60 + minutes;
  }
  return 0;
}

/** Converts a Date.getDay() value (0 is Sunday) to a day where 0 is Monday. */
export function setMondayFirst(day: number): DayT {
  if (day < 0 || day > 6) {
    throw new Error(`Invalid day ${day}`);
  }
  return day === 0 ? 6 : ((day - 1) as DayT);
}

/** Converts a day where 0 is Monday to a Date.getDay() value (0 is Sunday). */
export function setSundayFirst(day: number): DayT {
  if (day < 0) {
    throw new Error(`Invalid day ${day}`);
  }
  return ((day + 1) % 7) as DayT;
}
