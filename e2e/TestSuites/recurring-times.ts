/**
 * The seasonal application's selected times as the time checks write them, and as page 2 and the preview page show
 * them. A time is the weekday as the preview page shortens it, the start and the end joined with an en dash, E for an
 * Ensisijainen time or V for a Vaihtoehtoinen one, and " (liian lyhyt)" after a time shorter than the minimum length.
 *
 * e.g. "To 19:00–21:00 E" or "To 13:00–13:15 E (liian lyhyt)". The short form keeps the step titles readable.
 */
import {
  RECURRING_BOOKING_LIST_PRIMARY,
  RECURRING_BOOKING_LIST_SECONDARY,
  RECURRING_BOOKING_LIST_TOO_SHORT,
  RECURRING_BOOKING_PRIMARY_TIME,
  RECURRING_BOOKING_SECONDARY_TIME,
  RECURRING_BOOKING_WEEKDAYS,
} from "./Resources/texts_FI";

// The application calendar's cells are 15 minutes long, and so are the steps of the form's times
export const CALENDAR_STEP_MINUTES = 15;

const SELECTED_TIME = /^(Ma|Ti|Ke|To|Pe|La|Su) (\d\d:\d\d)–(\d\d:\d\d) ([EV])( \(liian lyhyt\))?$/;

interface SelectedTime {
  /** The index of the weekday in `RECURRING_BOOKING_WEEKDAYS`, 0 for Monday */
  weekday: number;
  from: string;
  to: string;
  primary: boolean;
  tooShort: boolean;
}

/** Minutes from midnight, e.g. 1140 for "19:00" */
export function minutesOf(time: string): number {
  const [hours = 0, minutes = 0] = time.split(":").map(Number);
  return hours * 60 + minutes;
}

/** A clock time from minutes from midnight, e.g. "19:00" for 1140 */
export function clockOf(minutes: number): string {
  return `${String(Math.floor(minutes / 60)).padStart(2, "0")}:${String(minutes % 60).padStart(2, "0")}`;
}

/** The clock times from `first` to `last`, 15 minutes apart, as the form's selects offer them */
export function clockTimes(first: string, last: string): string[] {
  const times: string[] = [];
  for (let minutes = minutesOf(first); minutes <= minutesOf(last); minutes += CALENDAR_STEP_MINUTES) {
    times.push(clockOf(minutes));
  }
  return times;
}

/** Reads one selected time */
function parseSelectedTime(text: string): SelectedTime {
  const match = SELECTED_TIME.exec(text);
  if (match == null) {
    throw new Error(`"${text}" is not a selected time like "To 19:00–21:00 E", with an en dash`);
  }
  const [, short_day, from = "", to = "", type, too_short] = match;
  return {
    weekday: RECURRING_BOOKING_WEEKDAYS.findIndex(([short]) => short === short_day),
    from,
    to,
    primary: type === "E",
    tooShort: too_short != null,
  };
}

/** Reads the selected times, in calendar order: by weekday, then by time, whatever the type */
function parseSelectedTimes(times: ReadonlyArray<string>): SelectedTime[] {
  return times
    .map((text) => parseSelectedTime(text))
    .sort((a, b) => a.weekday - b.weekday || minutesOf(a.from) - minutesOf(b.from));
}

/** A time with its weekday in full, as the calendar, the form and the lists write it, e.g. "Torstai 19:00–21:00" */
function fullTime({ weekday, from, to }: SelectedTime): string {
  const [, full_day = ""] = RECURRING_BOOKING_WEEKDAYS[weekday] ?? [];
  return `${full_day} ${from}–${to}`;
}

/** A time and its type as the list of the selected times names them, e.g. "Torstai 19:00–21:00, ensisijainen" */
function listName(time: SelectedTime): string {
  return `${fullTime(time)}, ${time.primary ? RECURRING_BOOKING_LIST_PRIMARY : RECURRING_BOOKING_LIST_SECONDARY}`;
}

/** An item's hidden text in the list of the selected times: the time, its type and its problem */
function listItem(time: SelectedTime): string {
  return time.tooShort ? `${listName(time)}, ${RECURRING_BOOKING_LIST_TOO_SHORT}` : listName(time);
}

/**
 * The selected times as page 2 shows them: the hidden texts of the items of the list of the selected times, which
 * name each time, its type and its problem, the same texts of the items marked invalid, and the number of calendar
 * cells the times cover. An item reads e.g. "Torstai 13:00–13:15, ensisijainen, liian lyhyt".
 */
export function selectedTimesAsShown(times: ReadonlyArray<string>): {
  list: string[];
  invalid: string[];
  cells: number;
} {
  const parsed = parseSelectedTimes(times);
  const cells = parsed.reduce(
    (sum, time) => sum + (minutesOf(time.to) - minutesOf(time.from)) / CALENDAR_STEP_MINUTES,
    0
  );
  return {
    list: parsed.map((time) => listItem(time)),
    invalid: parsed.filter((time) => time.tooShort).map((time) => listItem(time)),
    cells,
  };
}

/** A selected time as its × button names it after "Poista": the time and its type, without its problem */
export function listedTimeName(time: string): string {
  return listName(parseSelectedTime(time));
}

/** The times as the error summary lists them under an error, e.g. "Torstai 13:00–13:15, Ensisijainen toive" */
export function errorSummaryTimes(times: ReadonlyArray<string>): string[] {
  return parseSelectedTimes(times).map(
    (time) => `${fullTime(time)}, ${time.primary ? RECURRING_BOOKING_PRIMARY_TIME : RECURRING_BOOKING_SECONDARY_TIME}`
  );
}

/** A clock time as the preview page writes it: a whole hour without minutes, e.g. "9" for "09:00", but "18:45" */
function previewClock(time: string): string {
  const [hours = "", minutes = ""] = time.split(":");
  return minutes === "00" ? String(Number(hours)) : `${Number(hours)}:${minutes}`;
}

/** A time as the preview page writes it, e.g. "9–11" or "18:45–19" */
function previewTime({ from, to }: SelectedTime): string {
  return `${previewClock(from)}–${previewClock(to)}`;
}

/**
 * The sent times as the preview page shows them: a row per weekday with the day, its Ensisijaiset times, and its
 * Vaihtoehtoiset times in parentheses, or "-" for none.
 */
export function sentTimesAsPreviewed(times: ReadonlyArray<string>): string[][] {
  const parsed = parseSelectedTimes(times);
  return RECURRING_BOOKING_WEEKDAYS.map(([short_day], weekday) => {
    const day_times = (primary: boolean) =>
      parsed
        .filter((time) => time.weekday === weekday && time.primary === primary)
        .map((time) => previewTime(time))
        .join(", ");
    const primary_times = day_times(true);
    const secondary_times = day_times(false);
    return [short_day, primary_times || "-", secondary_times ? `(${secondary_times})` : "-"];
  });
}
