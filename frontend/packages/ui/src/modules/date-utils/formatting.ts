/* eslint-disable import/no-cycle */
import { format, isBefore, isSameDay } from "date-fns";
import { formatInTimeZone } from "date-fns-tz";
import { enGB, fi, sv } from "date-fns/locale";
import type { Locale, Day } from "date-fns";
import type { TFunction } from "next-i18next/pages";
import { EXPECTED_TIMEZONE } from "@ui/modules/const";
import {
  dateToMinutes,
  isValidDate,
  minutesToHoursString,
  setMondayFirst,
  timeToMinutes,
} from "@ui/modules/date-utils/conversion";
import { transformWeekday } from "../conversion";
import type { LocalizationLanguages } from "../urlBuilder";
import type {
  ApplicationReservationDateTime,
  FormatDateOptions,
  FormatDateRangeOptions,
  FormatDateTimeOptions,
  FormatDateTimeRangeOptions,
  TimeStruct,
} from "./types";

const localSeparator = {
  fi: " klo ",
  sv: " kl. ",
  en: ", ",
};

export const UI_DATE_FORMAT = "d.M.yyyy";
export const UI_DATE_FORMAT_SHORT = "d.M.";
const UI_DATE_FORMAT_WITH_WEEKDAY = "cccccc d.M.yyyy";
export const UI_TIME_FORMAT = "HH:mm";
export const API_DATE_FORMAT = "yyyy-MM-dd";

/** The date-fns locale for the language. The week starts on Monday in all of them. */
function getFormatLocaleObject(locale?: LocalizationLanguages): { locale: Locale; weekStartsOn: Day } {
  switch (locale) {
    case "sv":
      return { locale: sv, weekStartsOn: 1 };
    case "en":
      return { locale: enGB, weekStartsOn: 1 };
    case "fi":
    case undefined:
      return { locale: fi, weekStartsOn: 1 };
  }
}

/** Returns the date, or the parsed date string, if it is valid. Else returns null. */
export function parseValidDateObject(date?: Date | string | null): Date | null {
  if (!date) {
    return null;
  }
  if (date instanceof Date) {
    return isValidDate(date) ? date : null;
  }
  const parsedDate = new Date(date);
  if (isValidDate(parsedDate)) {
    return parsedDate;
  }
  return null;
}

/** Formats the time as HH:mm. An invalid date gives an empty string. */
export function formatTime(date: Date | null, locale: LocalizationLanguages = "fi"): string {
  return !date || !isValidDate(date) ? "" : format(date, UI_TIME_FORMAT, getFormatLocaleObject(locale));
}

/**
 * Formats the date as d.M.yyyy. An invalid date gives an empty string.
 * @example formatDate(date, { includeWeekday: true }) // "ma 25.12.2023"
 */
export function formatDate(
  date: Date | null,
  { includeWeekday = false, showYear = true, locale = "fi" }: FormatDateOptions = {}
): string {
  if (!date || !isValidDate(date)) {
    return "";
  }
  const formatString = includeWeekday ? UI_DATE_FORMAT_WITH_WEEKDAY : showYear ? UI_DATE_FORMAT : UI_DATE_FORMAT_SHORT;
  return format(date, formatString, getFormatLocaleObject(locale));
}

/** Formats the date and the time, for example "ma 25.12.2023 klo 15:30". An invalid date gives an empty string. */
export function formatDateTime(
  date: Date | null,
  { t, includeWeekday = true, includeTimeSeparator = true, showYear = true, locale = "fi" }: FormatDateTimeOptions = {}
): string {
  if (!date || !isValidDate(date)) {
    return "";
  }

  const separator = includeTimeSeparator ? localSeparator[locale] : "";

  if (t) {
    return `${t("common:weekdayShortEnum." + transformWeekday(setMondayFirst(date.getDay())))} ${format(date, UI_DATE_FORMAT)}${separator}${format(date, UI_TIME_FORMAT)}`.trim();
  }
  const formatString = showYear ? UI_DATE_FORMAT_WITH_WEEKDAY : UI_DATE_FORMAT_SHORT;
  return format(
    date,
    separator === ""
      ? `${includeWeekday ? formatString : UI_DATE_FORMAT} ${UI_TIME_FORMAT}`
      : `${includeWeekday ? formatString : UI_DATE_FORMAT}'${separator}'${UI_TIME_FORMAT}`,
    getFormatLocaleObject(locale)
  ).trim();
}

/** The date, the time range and the weekday of a reservation. isModified is true if the time is not the same as in originalTime. */
export function applicationReservationDateTime({
  t,
  reservation,
  originalTime,
  trailingMinutes = true,
}: {
  t: TFunction;
  reservation: {
    beginsAt: string;
    endsAt: string;
  };
  originalTime?: {
    beginTime: string;
    endTime: string;
  };
  trailingMinutes?: boolean;
}): ApplicationReservationDateTime {
  const start = new Date(reservation.beginsAt);
  const end = new Date(reservation.endsAt);
  const dayOfWeek = t(`common:weekDayLong.${start.getDay()}`);

  const originalBeginMinutes = originalTime != null ? timeToMinutes(originalTime.beginTime) : -1;
  const originalEndMinutes = originalTime != null ? timeToMinutes(originalTime.endTime) : -1;
  const beginMinutes = dateToMinutes(start) ?? 0;
  const endMinutes = dateToMinutes(end) ?? 0;
  const isModified =
    originalTime != null && (originalBeginMinutes !== beginMinutes || originalEndMinutes !== endMinutes);
  const time = formatTimeRange(beginMinutes, endMinutes, { trailingMinutes });
  return {
    date: start,
    time,
    dayOfWeek,
    isModified,
  };
}

/** Formats a range of minutes since midnight, for example 930 and 1020 give "15:30–17:00". */
export function formatTimeRange(
  beginMinutes: number | null,
  endMinutes: number | null,
  { trailingMinutes = true }: Readonly<{ trailingMinutes?: boolean }> = {}
): string {
  if (beginMinutes == null || beginMinutes < 0 || beginMinutes > 1440) {
    return "";
  }
  if (endMinutes == null) {
    return minutesToHoursString(beginMinutes, { trailingMinutes });
  }
  // An end at 0:00 is the midnight at the end of the day. So 0:00–0:00 is a whole day.
  const endMinutesOfDay = endMinutes === 0 ? 24 * 60 : endMinutes;
  if (beginMinutes === endMinutesOfDay) {
    return minutesToHoursString(beginMinutes, { trailingMinutes });
  }
  return `${minutesToHoursString(beginMinutes, { trailingMinutes })}–${minutesToHoursString(endMinutesOfDay, { trailingMinutes })}`;
}

/** Formats a date range. A range inside one day shows only the start date. */
export function formatDateRange(
  start: Date | null,
  end: Date | null,
  { includeWeekday = true, showEndDate = true, showYear = true, locale = "fi" }: FormatDateRangeOptions = {}
): string {
  if (!start || !end || !isValidDate(start) || !isValidDate(end)) {
    return "";
  }

  if (!showEndDate || isSameDay(start, end)) {
    return formatDate(start, { includeWeekday, showYear, locale }) || "";
  }

  return `${formatDate(start, { includeWeekday, showYear, locale })}–${formatDate(end, { includeWeekday, showYear, locale })}`;
}

/**
 * Formats the start date and time and the end time, for example "ma 25.12.2023 klo 15:30–17:00".
 * The end date shows only if it is on another day.
 */
export function formatDateTimeRange(
  start: Date | null,
  end: Date | null,
  {
    t,
    includeWeekday = true,
    showEndDate = true,
    includeTimeSeparator = true,
    locale = "fi",
    showYear = true,
  }: FormatDateTimeRangeOptions = {}
): string {
  if (!start || !end || !isValidDate(start) || !isValidDate(end)) {
    return "";
  }

  const startDateTime = formatDateTime(start, { t, includeWeekday, includeTimeSeparator, locale, showYear });
  const endFormat =
    !isSameDay(start, end) && showEndDate
      ? `${UI_TIME_FORMAT} ${showYear ? UI_DATE_FORMAT : UI_DATE_FORMAT_SHORT}`
      : UI_TIME_FORMAT;
  const endDateTime = format(end, endFormat, getFormatLocaleObject(locale));

  return `${startDateTime}–${endDateTime}`.trim();
}

/** Formats a duration in hours and minutes, for example "1 h 30 min". */
export function formatDuration(
  t: TFunction,
  duration: TimeStruct,
  { abbreviated = true }: Readonly<{ abbreviated?: boolean }> = {}
): string {
  const { hours = 0, minutes = 0, seconds = 0 } = duration;
  const totalSeconds = (hours ?? 0) * 3600 + (minutes ?? 0) * 60 + (seconds ?? 0);
  if (!totalSeconds && totalSeconds !== 0) {
    return "-";
  }

  const hour = Math.floor(totalSeconds / 60 / 60);
  const min = Math.floor((totalSeconds / 60) % 60);

  const hourKey = abbreviated ? "common:abbreviations:hour" : "common:hour";
  const minuteKey = abbreviated ? "common:abbreviations:minute" : "common:minute";

  const partList: string[] = [];

  if (hour > 0) {
    partList.push(t(hourKey, { count: hour }));
  }
  if (min > 0) {
    partList.push(t(minuteKey, { count: min }));
  }
  if (hour === 0 && min === 0) {
    partList.push(t(minuteKey, { count: 0 }));
  }

  return partList.join(" ");
}

/** Formats a range of durations. Equal durations show only one value. */
export function formatDurationRange({
  t,
  minDuration,
  maxDuration,
  abbreviated = true,
}: {
  t: TFunction;
  minDuration: TimeStruct;
  maxDuration: TimeStruct;
  abbreviated?: boolean;
}): string {
  const min = formatDuration(t, minDuration, { abbreviated });
  const max = formatDuration(t, maxDuration, { abbreviated });
  const minSeconds = (minDuration.hours ?? 0) * 3600 + (minDuration.minutes ?? 0) * 60 + (minDuration.seconds ?? 0);
  const maxSeconds = (maxDuration.hours ?? 0) * 3600 + (maxDuration.minutes ?? 0) * 60 + (maxDuration.seconds ?? 0);
  return minSeconds === maxSeconds ? max : `${min}–${max}`;
}

export function formatDurationFromDates(
  t: TFunction,
  start: Date | null,
  end: Date | null,
  { abbreviated = true }: Readonly<{ abbreviated?: boolean }> = {}
): string {
  if (!start || !end || !isValidDate(start) || !isValidDate(end)) {
    return "";
  }
  if (!isBefore(start, end)) {
    return "-";
  }
  const beginMinutes = dateToMinutes(start);
  const endMinutes = dateToMinutes(end);
  if (beginMinutes == null || endMinutes == null) {
    return "";
  }
  return formatDuration(
    t,
    { hours: Math.floor((endMinutes - beginMinutes) / 60), minutes: (endMinutes - beginMinutes) % 60 },
    { abbreviated }
  );
}

/** Formats the date as yyyy-MM-dd. Returns null if the date is invalid. */
export function formatApiDate(date: Date): string | null {
  if (!date || !isValidDate(date)) {
    return null;
  }
  try {
    return format(date, API_DATE_FORMAT);
  } catch {
    return null;
  }
}

/**
 * Converts an exact time to the API date (yyyy-MM-dd) of that moment in Helsinki.
 * Use it to find the calendar day of a reservation from `beginsAt`.
 * `formatApiDate` uses the zone of the browser, so it can give the day before or after outside Helsinki.
 * @example formatApiDateInHelsinki(new Date("2026-05-31T22:30:00Z")) // "2026-06-01"
 */
export function formatApiDateInHelsinki(date: Date): string | null {
  if (!date || !isValidDate(date)) {
    return null;
  }
  return formatInTimeZone(date, EXPECTED_TIMEZONE, API_DATE_FORMAT);
}

/** Same as formatApiDate, but throws if the date is invalid. */
export function formatApiDateUnsafe(date: Date): string {
  const apiDate = formatApiDate(date);
  if (apiDate == null) {
    throw new Error(`Invalid date: ${date.toString()}`);
  }
  return apiDate;
}

/** Formats hours and minutes as HH:mm. 24:00 gives "00:00". Returns null if the time is out of range. */
export function formatApiTime(hours: number, minutes: number = 0): string | null {
  if ((hours === 24 && minutes !== 0) || hours < 0 || hours > 24 || minutes < 0 || minutes > 59) {
    return null;
  }
  const normalizedHours = hours === 24 ? 0 : hours;
  return `${String(normalizedHours).padStart(2, "0")}:${String(minutes).padStart(2, "0")}`;
}

/** Same as formatApiTime, but throws if the time is out of range. */
export function formatApiTimeUnsafe(hours: number, minutes: number = 0): string {
  const time = formatApiTime(hours, minutes);
  if (time == null) {
    throw new Error("Invalid time: " + JSON.stringify({ hours, minutes }));
  }
  return time;
}
