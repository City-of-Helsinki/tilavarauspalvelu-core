import { parse, set } from "date-fns";
import { parseUIDate, parseApiDate, isValidDate, parseStringTimeStruct } from "@ui/modules/date-utils/conversion";
import { UI_DATE_FORMAT, UI_TIME_FORMAT } from "@ui/modules/date-utils/formatting";
import type { TimeStruct } from "./types";

/** Builds a local Date from a UI date (d.M.yyyy) and a time (HH:mm). Returns null if either is invalid. */
export function fromUIDateTime(date: string, time: string): Date | null {
  if (!date || !time) {
    return null;
  }

  try {
    const baseDate = parseUIDate(date);

    if (!baseDate || !parseStringTimeStruct(time)) {
      return null;
    }

    return setTimeOnDate(baseDate, { ...parseStringTimeStruct(time) });
  } catch {
    return null;
  }
}

/** Same as fromUIDateTime, but throws if the date or the time is invalid. */
export function fromUIDateTimeUnsafe(date: string, time: string): Date {
  const uiDateTime = fromUIDateTime(date, time);
  if (uiDateTime == null) {
    throw new Error("Invalid date or time: " + date + " " + time);
  }
  return uiDateTime;
}

/** Builds a local Date from an API date (yyyy-MM-dd) and a time (HH:mm). Returns null if either is invalid. */
export function fromApiDateTime(date: string | null | undefined, time: string | null | undefined): Date | null {
  if (!date || !time) {
    return null;
  }

  try {
    const baseDate = parseApiDate(date);

    if (!baseDate || !parseStringTimeStruct(time)) {
      return null;
    }

    return setTimeOnDate(baseDate, { ...parseStringTimeStruct(time) });
  } catch {
    return null;
  }
}

/** Returns a copy of the date with the given time and zero seconds. An invalid time string returns the date as it is. */
export function setTimeOnDate(date: Date, time: string | TimeStruct): Date {
  if (typeof time === "string") {
    const timeComponents = parseStringTimeStruct(time);
    if (!timeComponents) {
      return date;
    }
    return set(date, {
      hours: timeComponents.hours ?? 0,
      minutes: timeComponents.minutes ?? 0,
      seconds: 0,
      milliseconds: 0,
    });
  }
  return set(date, {
    hours: time.hours ?? 0,
    minutes: time.minutes ?? 0,
    seconds: 0,
    milliseconds: 0,
  });
}

/** Parses a UI date and time, such as "25.12.2023 15:30". Returns null if it is invalid. */
export function parseCombinedUIDateTime(dateTime: string): Date | null {
  if (!dateTime) {
    return null;
  }

  try {
    const parsedDate = parse(dateTime, `${UI_DATE_FORMAT} ${UI_TIME_FORMAT}`, new Date());
    return isValidDate(parsedDate) ? parsedDate : null;
  } catch {
    return null;
  }
}

/** Returns the hours and minutes of the date. Seconds are dropped. */
export function parseDateTimeStruct(date: Date | null | undefined): TimeStruct | null {
  if (!date) {
    return null;
  }
  const seconds = date.getHours() * 3600 + date.getMinutes() * 60 + date.getSeconds();
  if (!seconds && seconds !== 0) {
    return null;
  }

  const hours = Math.floor(seconds / 60 / 60);
  const minutes = Math.floor((seconds / 60) % 60);
  return {
    hours,
    minutes,
    seconds: 0,
  };
}
