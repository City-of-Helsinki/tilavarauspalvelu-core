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
 * API/UI date format conversion utilities
 */

/**
 * Converts an API date string (yyyy-MM-dd) to a Date object at local midnight.
 * Use it for a calendar day that the UI shows or sends back, such as a form value.
 * A date has no time zone. The UI formats dates in the local time zone of the browser,
 * so a date must be parsed in the same zone. If not, the UI shows and sends a different day.
 * To compare a date with an exact time, such as a reservation slot, use
 * `parseApiDateAsHelsinkiStartOfDay` or `parseApiDateAsHelsinkiEndOfDay` instead.
 * A string with a time component is parsed as an ISO date time.
 * @param date - API date string
 * @returns Date object or null if invalid
 * @example parseApiDate("2023-12-25") // Date object for Dec 25, 2023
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
 * @param date - API date string
 * @returns Date object or null if invalid
 * @example parseApiDateAsHelsinkiStartOfDay("2026-05-31") // 2026-05-30T21:00:00.000Z
 */
export function parseApiDateAsHelsinkiStartOfDay(date: string): Date | null {
  return parseApiDateAtHelsinkiTime(date, "00:00:00.000");
}

/**
 * Converts an API date string (yyyy-MM-dd) to the last moment of that day in Helsinki.
 * Use it to compare the last day of a period with an exact time, such as a reservation slot.
 * The backend checks these dates in Helsinki, so the result does not depend on the zone of the browser.
 * @param date - API date string
 * @returns Date object or null if invalid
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

/**
 * Converts a UI date string (d.M.yyyy) to Date object
 * @param date - UI date string
 * @returns Date object or null if invalid
 * @example parseUIDate("25.12.2023") // Date object for Dec 25, 2023
 */
export function parseUIDate(date: string): Date | null {
  if (!date) return null;

  try {
    const parsedDate = parse(date, UI_DATE_FORMAT, new Date());
    return isValidDate(parsedDate) ? parsedDate : null;
  } catch {
    return null;
  }
}

/**
 * Converts a UI date string (d.M.yyyy) to Date object - throws on invalid input
 * @param date - UI date string
 * @returns Date object
 * @throws Error if date is invalid
 * @example fromUIDateUnsafe("25.12.2023") // Date object for Dec 25, 2023
 */
export function parseUIDateUnsafe(date: string): Date {
  const uiDate = parseUIDate(date);
  if (uiDate == null) {
    throw new Error("Invalid date: " + date);
  }
  return uiDate;
}

/**
 * Prepares a date value for HTML date input
 * @param date - Date object, date string, or null
 * @returns Formatted date string suitable for date input
 * @example
 *   dateForInput(new Date("2023-12-25")) // "25.12.2023"
 *   dateForInput(null) // Current date in UI format
 */
export function dateForInput(date: Date | string): string {
  if (date instanceof Date) {
    const formatted = formatDate(date, {});
    return formatted || "";
  }
  // Try to parse as API date first, then as UI date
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
  // Fallback to current date
  const formatted = formatDate(new Date(), {});
  return formatted || "";
}

/**
 * Parses a time string into TimeStruct
 * @param timeString - Time in HH:mm or H:mm format
 * @returns Time components or null if invalid
 * @example parseStringTimeStruct("15:30") // { hours: 15, minutes: 30 }
 * @example parseStringTimeStruct("9:05") // { hours: 9, minutes: 5 }
 */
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

/**
 * Prepares a time value for HTML time input
 * @param time - Date object, time string, or null
 * @returns Formatted time string suitable for time input
 * @example
 *   timeForInput(new Date("2023-12-25T15:30:00")) // "15:30"
 *   timeForInput(null) // Current time
 */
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
  // Fallback to current time
  const fallback = formatTime(new Date());
  return fallback || "00:00";
}

/**
 * Checks if a date is valid and after year 1000
 * @param date - Date to validate
 * @returns true if date is valid and reasonable
 * @description This function checks if the provided date is a valid Date object and ensures it is after January 1, 1000. This helps filter out obviously incorrect dates that may arise from parsing errors or invalid inputs.
 * @example
 *   isValidDate(new Date()) // true
 *   isValidDate(new Date("999-12-31")) // false
 *   isValidDate(new Date("invalid-date")) // false
 */
export function isValidDate(date: Date): boolean {
  return date != null && isValid(date) && isAfter(date, new Date("1000-01-01"));
}

/**
 * Converts a date to only amount of minutes (discarding date and seconds)
 * @param {Date} d - Date object
 */
export function dateToMinutes(d: Date | null): number | null {
  if (!d || !isValidDate(d)) {
    return null;
  }
  return d.getHours() * 60 + d.getMinutes();
}

export function minutesToHoursString(
  minutes: number,
  { trailingMinutes = false }: Readonly<{ trailingMinutes?: boolean }> = {}
): string {
  const hours = Math.floor(minutes / 60);
  const mins = minutes % 60;
  const showMins = trailingMinutes || mins > 0;
  if (showMins) {
    return `${hours}:${mins < 10 ? `0${mins}` : mins}`;
  }
  return `${hours}`;
}

/**
 * Convert time string "HH:MM" to minutes, removes trailing seconds if present - safe for invalid time
 * strings but not for invalid time values
 * @param time - Time string in format "HH:MM" or "HH:MM:SS"
 * @return 0 if time is invalid otherwise the time in minutes
 */
export function timeToMinutes(time: string): number {
  const [hours, minutes] = time.split(":").map(Number);
  if (hours != null && minutes != null && Number.isFinite(hours) && Number.isFinite(minutes)) {
    return hours * 60 + minutes;
  }
  return 0;
}

/**
 * Converts JS Date.getDay() (0=Sun..6=Sat) to (0=Mon..6=Sun)
 * @param {DayT} day - Day of week from Date.getDay()
 * @returns {DayT} Converted day of week
 * @example
 *   setMondayFirst(0) // 6 (Sunday)
 *   setMondayFirst(4) // 3 (Wednesday)
 *   setMondayFirst(6) // 5 (Monday)
 */
export function setMondayFirst(day: number): DayT {
  if (day < 0 || day > 6) {
    throw new Error(`Invalid day ${day}`);
  }
  return day === 0 ? 6 : ((day - 1) as DayT);
}

/**
 * Converts JS Date.getDay() (0=Mon..6=Sun) to (0=Sun..6=Sat)
 * @param {DayT} day - Day of week from Date.getDay()
 * @returns {DayT} Converted day of week
 * @example
 *   setSundayFirst(0) // 1 (Monday)
 *   setSundayFirst(3) // 4 (Wednesday)
 *   setSundayFirst(6) // 0 (Sunday)
 */
export function setSundayFirst(day: number): DayT {
  if (day < 0) {
    throw new Error(`Invalid day ${day}`);
  }
  return ((day + 1) % 7) as DayT;
}
