/**
 * Offline unit tests of the suite's runtime: the keyword steps, the helpers in lib/, the test pages (Session) and the
 * keywords that don't need the test environment. They run against local pages, so they need no secrets or network.
 */
import { once } from "node:events";
import { existsSync } from "node:fs";
import { createServer } from "node:http";
import type { AddressInfo } from "node:net";
import { basename, dirname, join } from "node:path";
import { errors } from "@playwright/test";
import { mkdir, readdir, readFile, rm, utimes, writeFile } from "node:fs/promises";
import { setTimeout as delay } from "node:timers/promises";
import { describeAppVersions, readAppVersions } from "../lib/app-versions-reporter";
import { BackendErrors } from "../lib/backend-errors";
import { readEnv } from "../lib/env";
import { pricePattern, reachesState } from "../lib/locators";
import { SHARED_BASE, acquireLock, releaseLock, resetSharedState, sharedDir } from "../lib/locks";
import { graphqlErrorsIn } from "../lib/responses";
import { retry } from "../lib/retry";
import {
  errorMessage,
  expect,
  formatValue,
  redact,
  step,
  testWithoutBrowser as test,
  test as testWithBrowser,
} from "../lib/runtime";
import { Session } from "../lib/session";
import { Booking } from "../TestSuites/booking";
import { Pages } from "../TestSuites/pages";
import { staffRenderOutcome } from "../TestSuites/PO/Admin/admin_landingpage";
import { isConfirmedReservationUrl } from "../TestSuites/PO/Common/checkout";
import { slotsToPickFrom } from "../TestSuites/PO/User/quick_reservation";
import {
  clockTimes,
  errorSummaryTimes,
  listedTimeName,
  selectedTimesAsShown,
  sentTimesAsPreviewed,
} from "../TestSuites/recurring-times";
import { python_keywords } from "../TestSuites/Resources/python_keywords";
import { reservationEmailsOldestFirst } from "../TestSuites/Resources/robot_email_test_tool";
import { BASIC_PERMISSION_TARGET_ADMIN, BASIC_USER_MALE } from "../TestSuites/Resources/serial_users";
import { ANDROID_UNITS, COMBINED_UNITS, DESKTOP_UNITS } from "../TestSuites/Resources/suite_specific_units";
import { PLATFORMS, USER_DATA_SETS } from "../TestSuites/Resources/test_users";
import { HANDLED_ROUND_SECTIONS } from "../TestSuites/Resources/variables";
import { platformOf, resolveTestData } from "../TestSuites/test-data";

const dataPage = (html: string) => `data:text/html;charset=utf-8,${encodeURIComponent(html)}`;

/** A time on 12.11.2026, in milliseconds */
const timeOn12Nov = (hours: number, minutes: number) => new Date(2026, 10, 12, hours, minutes).getTime();

/** An email in the robot email cache, sent at the given time about the reservation with the given number */
const cachedEmail = (timestamp: string, number: string) => ({
  timestamp,
  text_content: `Hei Yritysvaraaja Oy,\n\nHinta: 40,00 €\nVarausnumero: ${number}\n\nYstävällisin terveisin`,
});

/** A page of the staff app: its heading, and the server render data that Next.js puts in the page */
const staffPage = (heading: string, props: object) =>
  `<h1>${heading}</h1><script id="__NEXT_DATA__" type="application/json">${JSON.stringify({ props })}</script>`;

/** A keyword that fails, to see what `@step` does with the error. */
class FailingKeywords {
  @step("unittest.Fail With")
  failWith(error: Error): Promise<never> {
    return Promise.reject(error);
  }
}

/** Puts back environment variables a test changed. */
function restoreEnv(previous: Record<string, string | undefined>): void {
  for (const [name, value] of Object.entries(previous)) {
    if (value == null) {
      Reflect.deleteProperty(process.env, name);
    } else {
      process.env[name] = value;
    }
  }
}

/** The folder of a lock in this run's shared state. */
const lockPath = (name: string) => join(sharedDir(), "locks", name);

/** The error a promise fails with, or null. */
async function failureOf(promise: Promise<unknown>): Promise<unknown> {
  try {
    await promise;
  } catch (err) {
    return err;
  }
  return null;
}

test.describe("Runtime", () => {
  test("Values are printed in step titles, with secrets hidden", () => {
    expect(formatValue({ page_id: "page=3", video_path: null, list: ["a", "it's", 1.5, false] })).toBe(
      `{"page_id":"page=3","video_path":null,"list":["a","it's",1.5,false]}`
    );
    expect(formatValue("text")).toBe("text");
    expect(formatValue(null)).toBe("null");
    expect(formatValue(20_000)).toBe("20000");
    // A secret stays hidden when it is printed inside an object, escaped or not
    const previous = { ROBOT_API_TOKEN: process.env.ROBOT_API_TOKEN };
    process.env.ROBOT_API_TOKEN = String.raw`to"k\en`;
    try {
      expect(redact(formatValue({ Authorization: process.env.ROBOT_API_TOKEN }))).toBe('{"Authorization":"***"}');
      expect(redact(`Token ${process.env.ROBOT_API_TOKEN}`)).toBe("Token ***");
    } finally {
      restoreEnv(previous);
    }
    // serial_users builds the full names from the first and last names
    expect(BASIC_USER_MALE.fullName).toBe("Ande AutomaatioTesteri");
    expect(BASIC_PERMISSION_TARGET_ADMIN.fullName).toBe("Marika Salminen");
  });

  test("A booking is printed by its list time and number", () => {
    const booking = new Booking("12:15", "Ti 5.12.2023 klo 12:15–13:15, 1 t", "Ti 5.12.2023 klo 12:15–13:15");
    // Until a keyword has read the booking number from the page, only the time shows
    expect(booking.number).toBe("");
    expect(formatValue(booking)).toBe('"Ti 5.12.2023 klo 12:15–13:15"');
    booking.number = "59473";
    expect(formatValue(booking)).toBe('"Ti 5.12.2023 klo 12:15–13:15, 59473"');
    // The booking after a change has the new slot and times, and the same number
    const modified = new Booking(
      "13:15",
      "Ti 5.12.2023 klo 13:15–14:15, 1 t",
      "Ti 5.12.2023 klo 13:15–14:15",
      booking.number
    );
    expect(formatValue(modified)).toBe('"Ti 5.12.2023 klo 13:15–14:15, 59473"');
    expect(booking.listTime).toBe("Ti 5.12.2023 klo 12:15–13:15");
  });

  test("Environment variables are read and checked in one place", () => {
    const previous = {
      FORCE_SINGLE_USER: process.env.FORCE_SINGLE_USER,
      WORKERS: process.env.WORKERS,
      LOG_LEVEL: process.env.LOG_LEVEL,
    };
    try {
      // Booleans like the frontend's coerceBoolean, in any case, so True works too
      process.env.FORCE_SINGLE_USER = "True";
      process.env.WORKERS = "3";
      expect(readEnv()).toMatchObject({ FORCE_SINGLE_USER: true, WORKERS: 3 });
      process.env.FORCE_SINGLE_USER = "0";
      expect(readEnv().FORCE_SINGLE_USER).toBe(false);
      // An invalid value fails with the variable's name, without the value
      process.env.LOG_LEVEL = "LOUD";
      let failure: unknown = null;
      try {
        readEnv();
      } catch (err) {
        failure = err;
      }
      expect(errorMessage(failure)).toContain("LOG_LEVEL");
      expect(errorMessage(failure)).not.toContain("LOUD");
    } finally {
      restoreEnv(previous);
    }
  });

  test("Errors and retries", async () => {
    // Playwright's timeouts keep their name in the message
    const timeout = new errors.TimeoutError("locator.waitFor: Timeout 20000ms exceeded.");
    expect(errorMessage(timeout)).toBe("TimeoutError: locator.waitFor: Timeout 20000ms exceeded.");
    expect(errorMessage(new Error("Element not found"))).toBe("Element not found");

    // retry(): an always failing action is tried the given number of times, and fails with its last error
    let attempts = 0;
    const alwaysFail = () => {
      attempts++;
      return Promise.reject(new Error(`nope ${attempts}`));
    };
    await expect(retry(3, 10, alwaysFail)).rejects.toThrow("nope 3");
    expect(attempts).toBe(3);
    expect(await retry(3, 10, () => Promise.resolve("first"))).toBe("first");
  });

  test("The app versions are read from the apps, and an error response gets its status after the version", async () => {
    // The customer app answers, the staff app is behind a proxy that fails, and the backend isn't ready
    const server = createServer((request, response) => {
      if (request.url === "/healthcheck") {
        response.writeHead(200, { "content-type": "application/json" });
        response.end(JSON.stringify({ message: "Healthcheck", version: "v1.75.1" }));
      } else if (request.url === "/monitoring/readiness/") {
        response.writeHead(503, { "content-type": "application/json" });
        response.end(JSON.stringify({ status: "NOT_READY", version: "3a4f1c2d", error: "no database" }));
      } else {
        response.writeHead(502, { "content-type": "text/html" });
        response.end("<h1>502 Bad Gateway</h1>");
      }
    });
    await once(server.listen(0, "127.0.0.1"), "listening");
    const { port } = server.address() as AddressInfo;
    try {
      expect(await readAppVersions(`http://127.0.0.1:${port}/`)).toEqual({
        customer: "v1.75.1",
        staff: "unknown - 502",
        backend: "3a4f1c2d - 503",
      });
    } finally {
      server.closeAllConnections();
      server.close();
    }
  });

  test("The app versions are shown once, with the version at the end of each app that changed", () => {
    const start = { customer: "v1.75.1", staff: "v1.75.1", backend: "unknown" };
    expect(describeAppVersions(start, start)).toBe("customer v1.75.1, staff v1.75.1, backend unknown");
    expect(describeAppVersions(start, { customer: "v1.75.1", staff: "3a4f1c2d", backend: "v1.75.1" })).toBe(
      "customer v1.75.1, staff v1.75.1 (3a4f1c2d at the end of the run), backend unknown (v1.75.1 at the end of the run)"
    );
  });

  test("Secrets are hidden in the errors keywords fail with", async () => {
    const previous = { ROBOT_API_TOKEN: process.env.ROBOT_API_TOKEN };
    process.env.ROBOT_API_TOKEN = "unittest-secret";
    try {
      const keywords = new FailingKeywords();
      const failed = await failureOf(keywords.failWith(new Error("Token unittest-secret was rejected")));
      expect(failed).toBeInstanceOf(Error);
      expect((failed as Error).message).toBe("Token *** was rejected");
      expect((failed as Error).stack).not.toContain("unittest-secret");
      // Also in the errors it was caused by, and in errors whose message is read-only
      const caused = await failureOf(
        keywords.failWith(
          new Error("Request failed", { cause: new DOMException("Header unittest-secret", "AbortError") })
        )
      );
      expect(((caused as Error).cause as Error).message).toBe("Header ***");
    } finally {
      restoreEnv(previous);
    }
  });

  test("A keyword's error is reported at the line that called the keyword", async () => {
    const failure = new Error("Keyword failed");
    const marker = new Error("The keyword is called two lines below");
    try {
      await new FailingKeywords().failWith(failure);
    } catch {
      // The step that the error failed in is checked below
    }
    const callLine = Number(/runtime\.spec\.ts:(\d+):/.exec(marker.stack ?? "")?.[1]) + 2;
    // Playwright keeps the step that an error failed in on the error, under a private symbol. The report shows the
    // step at its stack's first frame and the error at its boxed stack's first frame. These are Playwright's
    // internals: if an upgrade changes them, check where a failing keyword shows in a report, then update this test.
    const failedStep = Object.getOwnPropertySymbols(failure)
      .map((symbol) => Reflect.get(failure, symbol) as { stack?: unknown[]; boxedStack?: unknown[] } | undefined)
      .find((step) => step?.boxedStack != null);
    const callerFrame = { file: expect.stringContaining("runtime.spec.ts"), line: callLine };
    expect(failedStep?.stack?.[0]).toMatchObject(callerFrame);
    expect(failedStep?.boxedStack?.[0]).toMatchObject(callerFrame);
  });

  test("Date and time keywords format like the Robot suite", async () => {
    const { dataModification, state } = new Pages();
    const [formatted, minusT] = await dataModification.setInfoCardDurationTimeInfo("11.30", "5.12.2023");
    expect(formatted).toBe("Ti 5.12.2023 klo 11:30–12:30, 1 t");
    expect(minusT).toBe("Ti 5.12.2023 klo 11:30–12:30");

    await dataModification.computeReservationTimeSlot("17:30", "60 min");
    expect(state.calendarTimeslot).toBe("17:30-18:30");
    await dataModification.computeReservationTimeSlot("09:45", "30 min");
    expect(state.calendarTimeslot).toBe("9:45-10:15");

    await dataModification.formatsReservationTimeToStartAndEndTime("Pe 1.11.2024 klo 11:00–12:00");
    expect(state.formattedStarttimeEmail).toBe("Alkamisaika: 1.11.2024 klo 11:00");
    expect(state.formattedEndtimeEmail).toBe("Päättymisaika: 1.11.2024 klo 12:00");

    await dataModification.convertFinnishShortDayToEnglish("Su 4.5.2025 klo 02:15–02:45, 30 min");
    expect(state.englishDay).toBe("Sunday");

    await dataModification.formatsTaglineForAdminSide("Ma 25.11.2024 klo 22:30–23:30, 1 t ", "Harakka,  piilokoju");
    expect(state.reservationTagline).toBe("Ma 25.11.2024 klo 22:30–23:30, 1 t | Harakka, piilokoju");

    // The dates the admin tests pick: d.M.yyyy without leading zeros, and dd.mm.yyyy with two digit hours
    expect(await dataModification.getDatePlus60Days()).toMatch(/^[1-9]\d?\.[1-9]\d?\.\d{4}$/);
    const [date, start_hour, end_hour] = await dataModification.getModifiedDateAndTime();
    expect(date).toMatch(/^\d{2}\.\d{2}\.\d{4}$/);
    expect(start_hour).toMatch(/^\d{2}$/);
    expect(end_hour).toMatch(/^\d{2}$/);
    expect(await dataModification.generateRandomLetterAndNumber()).toMatch(/^[A-Za-z]\d$/);
  });

  test("Get Date Of Next Week gives the weekday of the week after this one", async () => {
    const { dataModification } = new Pages();
    expect(await dataModification.getDateOfNextWeek("Wednesday", new Date(2026, 11, 4, 12, 0))).toBe("9.12.2026");
    expect(await dataModification.getDateOfNextWeek("Thursday", new Date(2026, 11, 4, 12, 0))).toBe("10.12.2026");
    // From Monday, next week's Wednesday is 9 days ahead, from Sunday 3, and from Wednesday 7
    expect(await dataModification.getDateOfNextWeek("Wednesday", new Date(2026, 11, 7, 8, 0))).toBe("16.12.2026");
    expect(await dataModification.getDateOfNextWeek("Wednesday", new Date(2026, 11, 13, 23, 59))).toBe("16.12.2026");
    expect(await dataModification.getDateOfNextWeek("Wednesday", new Date(2026, 11, 9, 0, 0))).toBe("16.12.2026");
    // Summer time ends on Sunday 25.10.2026: 24 hours a day from 00:30 would end on the day before
    expect(await dataModification.getDateOfNextWeek("Wednesday", new Date(2026, 9, 23, 0, 30))).toBe("28.10.2026");
    expect(await dataModification.getDateOfNextWeek("Wednesday", new Date(2026, 11, 31, 12, 0))).toBe("6.1.2027");
  });

  test("Get The Reservations Of The Handled Round Section gives the section's weekday in the round's four weeks", async () => {
    const { dataModification } = new Pages();
    const dates = async (index: number, today: Date) => {
      const section = HANDLED_ROUND_SECTIONS[index];
      if (section === undefined) throw new Error(`No section ${index}`);
      const reservations = await dataModification.getTheReservationsOfTheHandledRoundSection(section, today);
      return reservations.map((reservation) => reservation.date);
    };
    // From Monday 21.12.2026 the round's first day is Monday 25.1.2027 and its last day Sunday 21.2.2027
    expect(await dates(0, new Date(2026, 11, 21, 12, 0))).toEqual(["25.1.2027", "1.2.2027", "8.2.2027", "15.2.2027"]);
    expect(await dates(8, new Date(2026, 11, 21, 12, 0))).toEqual(["29.1.2027", "5.2.2027", "12.2.2027", "19.2.2027"]);
    // From Tuesday the first day is Tuesday 26.1.2027 and the last day Monday 22.2.2027
    expect(await dates(0, new Date(2026, 11, 22, 23, 59))).toEqual(["1.2.2027", "8.2.2027", "15.2.2027", "22.2.2027"]);

    // A step title shows a reservation by its date, hours and status
    const [section] = HANDLED_ROUND_SECTIONS;
    const [, second, , fourth] = await dataModification.getTheReservationsOfTheHandledRoundSection(
      section,
      new Date(2026, 11, 21, 12, 0)
    );
    expect(JSON.stringify(second)).toBe('"1.2.2027 8–10"');
    expect(JSON.stringify(second.as("rejected"))).toBe('"1.2.2027 8–10 rejected"');
    expect(JSON.stringify(second.as("moved", [13, 15]))).toBe('"1.2.2027 13–15 moved"');
    // A week later, over the end of a month
    expect(JSON.stringify(fourth.as("moved", [13, 15]).aWeekLater())).toBe('"22.2.2027 13–15 moved"');
    expect(JSON.stringify(fourth.aWeekLater().aWeekLater())).toBe('"1.3.2027 8–10"');
  });

  test("Get Modified Date And Time gives a new day and hour on each call", async () => {
    const { dataModification } = new Pages();
    // 30 of its 75 days and hours, so some draws repeat an earlier one and are drawn again
    const times = new Set<string>();
    for (let call = 0; call < 30; call++) {
      // oxlint-disable-next-line no-await-in-loop -- each call has to see the days and hours of the calls before it
      const [date, start_hour] = await dataModification.getModifiedDateAndTime();
      times.add(`${date} ${start_hour}`);
    }
    expect(times.size).toBe(30);
  });

  test("Get Modified Date And Time never gives a start hour of 23, at any time of the day", async () => {
    // The staff form has one date and refuses 23:00 to 00:00.
    // A run between 00:00 and 05:00 can draw a start hour of 23.
    for (let hour = 0; hour < 24; hour++) {
      // A new state for each hour: a test is never given the same day and hour twice
      const { dataModification } = new Pages();
      for (let call = 0; call < 20; call++) {
        // oxlint-disable-next-line no-await-in-loop -- each call has to see the days and hours of the calls before it
        const [, start_hour, end_hour] = await dataModification.getModifiedDateAndTime(
          new Date(2026, 10, 13, hour, 13)
        );
        expect(Number(start_hour), `The start hour of a run at ${hour}:13`).toBeLessThan(23);
        expect(Number(end_hour), `The end hour of a run at ${hour}:13`).toBe(Number(start_hour) + 1);
      }
    }
  });

  test("Get Date Tomorrow gives the next day by the clock, without leading zeros", async () => {
    const { dataModification } = new Pages();
    // 00:30 on the day summer time ends, which has 25 hours
    expect(await dataModification.getDateTomorrow(new Date(2026, 9, 25, 0, 30))).toBe("26.10.2026");
    // The last day of the year
    expect(await dataModification.getDateTomorrow(new Date(2026, 11, 31, 12, 0))).toBe("1.1.2027");
  });

  test("The quick reservation picks only slots that end before midnight", () => {
    const date = "12.11.2026";
    // At 11:50 the slots from 12:20 on are 30 minutes ahead, so 12:15 is left out
    expect(slotsToPickFrom(["12:15", "12:30", "12:45", "13:00"], date, timeOn12Nov(11, 50), 60)).toEqual([1, 2, 3]);
    // A 60 min booking from 23:00 ends at midnight, so 22:45 is the last start
    expect(slotsToPickFrom(["22:30", "22:45", "23:00", "23:15", "23:30"], date, timeOn12Nov(21, 0), 60)).toEqual([
      0, 1,
    ]);
    expect(slotsToPickFrom(["22:15", "22:30", "22:45", "23:00"], date, timeOn12Nov(22, 0), 60)).toEqual([1, 2]);
    // At 22:20 none is 30 minutes ahead, so all the slots that end before midnight are used
    expect(slotsToPickFrom(["22:30", "22:45", "23:00", "23:15"], date, timeOn12Nov(22, 20), 60)).toEqual([0, 1]);
    // At 23:10 every slot ends at midnight or later
    expect(slotsToPickFrom(["23:15", "23:30", "23:45"], date, timeOn12Nov(23, 10), 60)).toEqual([]);
    // A 30 min booking can start later: 23:15 ends at 23:45
    expect(slotsToPickFrom(["23:15", "23:30", "23:45"], date, timeOn12Nov(23, 10), 30)).toEqual([0]);
  });

  test("A price is checked by its amounts, tax and words, not by its spaces, dashes or ,00 decimals", () => {
    const nbsp = " ";
    const range = "Hinta: 0–30 € (sis. alv 25,5 %)";
    const paid = "Hinta: 40,00 € (sis. alv 25,5 %)";
    // The price as the app shows it, as it showed it before, and with other spaces or decimals
    const same: Array<[string, string]> = [
      [range, `Hinta: 0–30${nbsp}€ (sis. alv 25,5${nbsp}%)`],
      [range, "Hinta: 0 - 30,00 € (sis. alv 25,5%)"],
      [range, `Hinta: 0 – 30${nbsp}€ (sis. alv 25,5${nbsp}%)`],
      [range, `Hinta: 0,00–30,00${nbsp}€ (sis. alv 25,5${nbsp}%)`],
      ["Hinta: 0 - 30,00 € (sis. alv 25,5%)", `Hinta: 0–30${nbsp}€ (sis. alv 25,5${nbsp}%)`],
      [paid, `Hinta: 40,00${nbsp}€ (sis. alv 25,5${nbsp}%)`],
      [paid, "Hinta: 40,00 € (sis. alv 25,5%)"],
      ["Hinta: Maksuton", "Hinta: Maksuton"],
      ["30,00 €, hakee subventiota", `30,00${nbsp}€, hakee subventiota`],
    ];
    for (const [price, shown] of same) {
      expect(pricePattern(price).test(shown), `${price} matches ${shown}`).toBe(true);
    }
    // Another amount or tax, a lost discount range, a missing tax or an extra text is another price. The info card
    // shows a range like "0–40 €" before the final "40,00 €", so the range must not pass as that price.
    const other: Array<[string, string]> = [
      [range, `Hinta: 30,00${nbsp}€ (sis. alv 25,5${nbsp}%)`],
      [range, `Hinta: 0–40${nbsp}€ (sis. alv 25,5${nbsp}%)`],
      [range, `Hinta: 0–30,50${nbsp}€ (sis. alv 25,5${nbsp}%)`],
      [range, `Hinta: 0–30${nbsp}€ (sis. alv 24${nbsp}%)`],
      [range, `Hinta: 0–30${nbsp}€`],
      [range, `Hinta: 0–30${nbsp}€ (sis. alv 25,5${nbsp}%) + materiaalimaksu`],
      [paid, `Hinta: 0–40${nbsp}€ (sis. alv 25,5${nbsp}%)`],
      [paid, `Hinta: 140,00${nbsp}€ (sis. alv 25,5${nbsp}%)`],
      [paid, `Hinta: 40,50${nbsp}€ (sis. alv 25,5${nbsp}%)`],
      ["Hinta: Maksuton", "Hinta: 0–30 €"],
    ];
    for (const [price, shown] of other) {
      expect(pricePattern(price).test(shown), `${price} doesn't match ${shown}`).toBe(false);
    }
  });

  test("Python keywords give the same results as python_keywords.py", () => {
    expect(python_keywords.convert_booking_time_to_ics("Ti 1.10.2024 klo 10:30–11:30")).toEqual([
      "DTSTART;TZID=Europe/Helsinki:20241001T103000",
      "DTEND;TZID=Europe/Helsinki:20241001T113000",
    ]);
    expect(python_keywords.validate_timeformat("Pe 13.9.2024 klo 11:45–12:45")).toBe(true);
    expect(python_keywords.validate_timeformat("Pe 13.9.2024 11:45")).toBe(false);
    expect(python_keywords.get_finnish_day(new Date(2023, 11, 5))).toBe("Ti");
    expect(python_keywords.format_date_to_ics("5.3.2026")).toBe("20260305");
  });

  test("The checkout is done when Varaamo opens the confirmed reservation", () => {
    const site = "https://varaamo.test.hel.ninja";
    // Where the payment success page waits (a rewrite of /callbacks/webstore/success, so the path stays /success),
    // where a cancelled or denied order goes, and where the success page gives up
    for (const path of [
      "/success?orderId=3f2b7c1e",
      "/callbacks/webstore/success?orderId=3f2b7c1e",
      "/reservations?error=order1",
      "/reservations/59472/?notify=polling_timeout",
      "/reservations/59472/cancel",
    ]) {
      expect(isConfirmedReservationUrl(new URL(path, site)), path).toBe(false);
    }
    // The reservation, as the success page opens it for each state, also under a language prefix
    for (const path of [
      "/reservations/59472/?notify=confirmed",
      "/reservations/59472/?notify=paid",
      "/reservations/59472/?notify=requires_handling",
      "/reservations/59472",
      "/en/reservations/59472/?notify=confirmed",
    ]) {
      expect(isConfirmedReservationUrl(new URL(path, site)), path).toBe(true);
    }
  });

  test("A booking's emails are those with its own number line, oldest first", () => {
    // The email cache lists the emails newest first
    const cached = [
      cachedEmail("2026-12-09T10:11:15+02:00", "61305"),
      cachedEmail("2026-12-09T10:11:00+02:00", "613050"),
      cachedEmail("2026-12-09T10:10:46+02:00", "61305"),
      cachedEmail("2026-12-09T10:10:30+02:00", "161305"),
      cachedEmail("2026-12-09T10:10:22+02:00", "61305"),
    ];
    expect(reservationEmailsOldestFirst(cached, "61305").map((found) => found.timestamp)).toEqual([
      "2026-12-09T10:10:22+02:00",
      "2026-12-09T10:10:46+02:00",
      "2026-12-09T10:11:15+02:00",
    ]);
    expect(reservationEmailsOldestFirst(cached, "6130")).toEqual([]);
  });

  test("The seasonal application's times are written as page 2 and the preview page show them", () => {
    const shown = selectedTimesAsShown([
      "To 19:00–21:00 E",
      "Ma 10:15–12:00 E",
      "To 09:00–11:00 V",
      "To 13:00–13:15 E (liian lyhyt)",
      "To 18:45–19:00 V",
      "Pe 08:45–09:00 V (liian lyhyt)",
    ]);
    // The list is in calendar order: by weekday, then by time, whatever the type. Its hidden texts name the type and
    // the problem.
    expect(shown.list).toEqual([
      "Maanantai 10:15–12:00, ensisijainen",
      "Torstai 09:00–11:00, vaihtoehtoinen",
      "Torstai 13:00–13:15, ensisijainen, liian lyhyt",
      "Torstai 18:45–19:00, vaihtoehtoinen",
      "Torstai 19:00–21:00, ensisijainen",
      "Perjantai 08:45–09:00, vaihtoehtoinen, liian lyhyt",
    ]);
    expect(shown.invalid).toEqual([
      "Torstai 13:00–13:15, ensisijainen, liian lyhyt",
      "Perjantai 08:45–09:00, vaihtoehtoinen, liian lyhyt",
    ]);
    // The calendar cells the times cover, 15 minutes each: 7 + 8 + 1 + 1 + 8 + 1
    expect(shown.cells).toBe(26);
    expect(selectedTimesAsShown([])).toEqual({ list: [], invalid: [], cells: 0 });
    // A × button names the time and its type, but not its problem
    expect(listedTimeName("To 13:00–13:15 E (liian lyhyt)")).toBe("Torstai 13:00–13:15, ensisijainen");
    expect(listedTimeName("Pe 15:00–17:00 V")).toBe("Perjantai 15:00–17:00, vaihtoehtoinen");
    // The error summary names the types as the calendar does, in calendar order
    expect(errorSummaryTimes(["To 19:00–21:00 E", "To 13:00–13:15 E (liian lyhyt)", "Ke 10:00–12:00 V"])).toEqual([
      "Keskiviikko 10:00–12:00, Vaihtoehtoinen toive",
      "Torstai 13:00–13:15, Ensisijainen toive",
      "Torstai 19:00–21:00, Ensisijainen toive",
    ]);
    // The form's selects offer the times 15 minutes apart, both ends included
    expect(clockTimes("20:15", "21:00")).toEqual(["20:15", "20:30", "20:45", "21:00"]);
    expect(clockTimes("09:00", "20:45")).toHaveLength(48);
    expect(clockTimes("09:00", "20:45").slice(0, 2)).toEqual(["09:00", "09:15"]);
    expect(
      sentTimesAsPreviewed([
        "To 19:00–21:00 E",
        "To 18:45–19:00 V",
        "To 09:00–11:00 V",
        "Ke 10:00–12:00 V",
        "Pe 15:00–17:00 E",
      ])
    ).toEqual([
      ["Ma", "-", "-"],
      ["Ti", "-", "-"],
      ["Ke", "-", "(10–12)"],
      ["To", "19–21", "(9–11, 18:45–19)"],
      ["Pe", "15–17", "-"],
      ["La", "-", "-"],
      ["Su", "-", "-"],
    ]);
    // Wrong notations: a full weekday, a hyphen instead of the en dash, and no type
    for (const typo of ["Torstai 19:00–21:00 E", "To 19:00-21:00 E", "To 19:00–21:00"]) {
      expect(() => selectedTimesAsShown([typo]), typo).toThrow(`"${typo}" is not a selected time`);
    }
  });

  test("The staff render data tells a failed server render from a missing session", () => {
    // No session: the queries succeed, so the page has handling variables, as the test environment's landing page does
    expect(staffRenderOutcome({ hasUser: false, hasHandlingVariables: true })).toBe("no session");
    // A failed query: no user and no handling variables, though the session may be valid
    expect(staffRenderOutcome({ hasUser: false, hasHandlingVariables: false })).toBe("server render failed");
    expect(staffRenderOutcome({ hasUser: true, hasHandlingVariables: true })).toBe("logged in");
    // No data: the page is being replaced, or isn't a staff page
    expect(staffRenderOutcome(null)).toBe("unknown");
  });

  test("Tags choose the test data", () => {
    const parallel = { sequential: false };

    // A customer test gets the user of its data set for the project's platform, and the platform's units
    const user = resolveTestData(["user-data-set-0", "smoke"], parallel);
    expect(user.dataSet).toBe("desktop-user-data-set-0");
    expect(user.suite).toBe("desktop-suite");
    expect(user.user.hetu).toMatch(/\S/);
    expect(user.units.alwaysFreeUnit).toBe(DESKTOP_UNITS.alwaysFreeUnit);
    expect(user.units.alwaysFreeUnitWithLocation).toBe(DESKTOP_UNITS.alwaysFreeUnitWithLocation);
    expect(user.admin.hetu).toBe("");
    // A unit that the suite doesn't pick fails when it is read
    expect(() => user.units.unitWithAccessCode).toThrow("The desktop-suite tests have no unit unitWithAccessCode");
    // The same test on a phone gets a user and unit copies of that platform
    const phone = resolveTestData(["user-data-set-0"], { sequential: false, platform: "android" });
    expect(phone.dataSet).toBe("android-user-data-set-0");
    expect(phone.suite).toBe("android-suite");
    expect(phone.user.hetu).not.toBe(user.user.hetu);
    expect(phone.units.alwaysFreeUnit).toBe(ANDROID_UNITS.alwaysFreeUnit);
    expect(phone.units.unitRequiresAlwaysHandling).toBe(ANDROID_UNITS.unitRequiresAlwaysHandling);
    // A data set that has no user for the platform fails the test, like a test of a platform that skips it
    expect(() => resolveTestData(["user-data-set-2"], { sequential: false, platform: "iphone" })).toThrow(
      "The data set user-data-set-2 has no user for iphone"
    );
    // A platform's suite tag would give a phone the units of another device, so it fails the test
    expect(() =>
      resolveTestData(["user-data-set-0", "desktop-suite"], { sequential: false, platform: "android" })
    ).toThrow("the project's platform picks the units");

    // A permission test gets the Django admin and the admin whose permissions change
    const permissions = resolveTestData(["admin-suite", "admin-test-data-set-2", "general-permissions-test"], parallel);
    expect(permissions.djangoAdmin.djangoUsername).toMatch(/\S/);
    expect(permissions.permissionTarget.hetu).toMatch(/\S/);
    expect(permissions.user.hetu).toBe("");
    expect(permissions.units.unavailableUnit).toBe(DESKTOP_UNITS.unavailableUnit);

    // A combined test gets both a user and an admin
    const combined = resolveTestData(["combined-suite", "combined-test-data-set-1"], parallel);
    expect(combined.user.fullName).toMatch(/\S/);
    expect(combined.admin.fullName).toMatch(/\S/);
    expect(combined.units.unitWithAccessCode).toBe(DESKTOP_UNITS.unitWithAccessCode);
    expect(combined.units.alwaysPaidUnitSubvented).toBe(COMBINED_UNITS.alwaysPaidUnitSubvented);
    // A combined test whose customer doesn't log in has only an admin
    const adminOnly = resolveTestData(["combined-suite", "combined-test-data-set-4"], parallel);
    expect(adminOnly.user.hetu).toBe("");
    expect(adminOnly.admin.fullName).toMatch(/\S/);

    // Sequential mode and tests without a data set use the shared users of serial_users
    const sequential = resolveTestData(["user-data-set-0"], { sequential: true });
    expect(sequential.dataSet).toBeNull();
    expect(sequential.user).toEqual(BASIC_USER_MALE);
    const unitPermissions = resolveTestData(["admin-suite", "admin-test-data-set-3", "unit-permissions-test"], {
      sequential: true,
    });
    expect(unitPermissions.permissionTarget.fullName).toBe("Niko Selänne");
    expect(resolveTestData([], parallel)).toMatchObject({ dataSet: null, suite: "desktop-suite" });
    // A test whose data belongs to its data set's users keeps them in sequential mode
    const ownUsers = resolveTestData(["user-data-set-13", "own-users-in-sequential-mode"], { sequential: true });
    expect(ownUsers.dataSet).toBe("desktop-user-data-set-13");
    expect(ownUsers.user.fullName).toBe("Juha Heikkinen");

    // A data set that test_users.ts doesn't have fails the test instead of falling back to the shared users
    expect(() => resolveTestData(["user-data-set-99"], parallel)).toThrow(
      "No data set user-data-set-99 in test_users.ts"
    );
    // So does a tag that looks like a data set tag but isn't one, like one of the earlier platform tags
    expect(() => resolveTestData(["desktop-test-data-set-0"], parallel)).toThrow("is not a data set tag");
    expect(() => resolveTestData(["mobile-iphone-data-set-1"], { sequential: true })).toThrow("is not a data set tag");
    // The same goes for a tag with a letter or no number at the end, and for a typo
    for (const tag of ["user-data-set-X", "user-data-set-", "user-data-set-1a", "user-dat-set-1"]) {
      expect(() => resolveTestData([tag], parallel), tag).toThrow("is not a data set tag");
    }
    expect(() => resolveTestData(["user-data-set-X"], { sequential: true })).toThrow("is not a data set tag");
    // A customer test has no suite tag, so one would give it the units of an admin or combined test
    expect(() =>
      resolveTestData(["user-data-set-1", "combined-suite"], { sequential: false, platform: "iphone" })
    ).toThrow("is not used in a customer test");
    expect(() => resolveTestData(["user-data-set-1", "admin-suite"], { sequential: true })).toThrow(
      "is not used in a customer test"
    );
    // A combined set has no Django admin for a permission test
    expect(() => resolveTestData(["combined-test-data-set-0", "general-permissions-test"], parallel)).toThrow(
      "The data set combined-test-data-set-0 has no Django admin"
    );
  });

  test("A project's platform picks the data, and its device tells the keywords it is a phone", () => {
    expect(platformOf({ metadata: {}, use: {} })).toBe("desktop");
    expect(platformOf({ metadata: { platform: "iphone" }, use: { isMobile: true } })).toBe("iphone");
    expect(() => platformOf({ metadata: { platform: "tablet" }, use: {} })).toThrow(
      "not one of desktop, android, iphone"
    );
    // A phone device without a phone platform would get the desktop's users and units, and a phone platform without a
    // phone device would get a phone's users on a desktop page
    expect(() => platformOf({ metadata: {}, use: { isMobile: true } })).toThrow("device is a phone");
    expect(() => platformOf({ metadata: { platform: "android" }, use: {} })).toThrow("device is not a phone");
    // The session follows the isMobile option of the test's own context: the Pixel 5 and iPhone 14 devices have it,
    // the desktop's doesn't
    expect(new Session({ isMobile: true } as never, {} as never).isMobile).toBe(true);
    expect(new Session({ isMobile: false } as never, {} as never).isMobile).toBe(false);
    expect(new Session({} as never, {} as never).isMobile).toBe(false);
  });

  test("The customer users of all platforms are different people", () => {
    // Tests of the platforms run at the same time, so two of them logged in as one person would disturb each other
    const hetus = new Map<string, string>();
    let users = 0;
    for (const [tag, set] of Object.entries(USER_DATA_SETS)) {
      for (const platform of PLATFORMS) {
        if (set[platform] == null) {
          // The data set has no user for this platform: a test of the platform that names it fails
          continue;
        }
        const data = resolveTestData([tag], { sequential: false, platform });
        const owner = `${platform} ${tag}`;
        expect(hetus.get(data.user.hetu), `${owner} has the same hetu as ${hetus.get(data.user.hetu)}`).toBeUndefined();
        hetus.set(data.user.hetu, owner);
        users++;
      }
    }
    expect(users, "Every user of the customer data sets is checked").toBe(
      Object.values(USER_DATA_SETS).flatMap((set) => Object.values(set)).length
    );
  });

  test("Locks", async () => {
    await acquireLock("UNITTEST_LOCK");
    await releaseLock("UNITTEST_LOCK");
  });

  test("Locks can be taken again by their worker, and are taken over from a stopped one", async () => {
    await acquireLock("UNITTEST_REENTRANT");
    await acquireLock("UNITTEST_REENTRANT");
    await releaseLock("UNITTEST_REENTRANT");
    expect(existsSync(lockPath("UNITTEST_REENTRANT"))).toBe(true);
    await releaseLock("UNITTEST_REENTRANT");
    expect(existsSync(lockPath("UNITTEST_REENTRANT"))).toBe(false);
    await expect(releaseLock("UNITTEST_REENTRANT")).rejects.toThrow("Lock UNITTEST_REENTRANT isn't held by any worker");

    // A lock left by a stopped worker is taken over: its owner's process is gone, or it never got an owner file
    const noProcess = 2 ** 22 + 1; // above the largest process id of Linux and macOS
    await mkdir(lockPath("UNITTEST_STOPPED_OWNER"), { recursive: true });
    await writeFile(
      join(lockPath("UNITTEST_STOPPED_OWNER"), "owner.json"),
      JSON.stringify({ pid: noProcess, token: "x" })
    );
    await acquireLock("UNITTEST_STOPPED_OWNER");
    const owner = JSON.parse(await readFile(join(lockPath("UNITTEST_STOPPED_OWNER"), "owner.json"), "utf8")) as {
      pid: number;
    };
    expect(owner.pid).toBe(process.pid);
    await releaseLock("UNITTEST_STOPPED_OWNER");
    await mkdir(lockPath("UNITTEST_OWNERLESS"));
    const minuteAgo = new Date(Date.now() - 60_000);
    await utimes(lockPath("UNITTEST_OWNERLESS"), minuteAgo, minuteAgo);
    await acquireLock("UNITTEST_OWNERLESS");
    await releaseLock("UNITTEST_OWNERLESS");

    // A live worker's lock is waited for, and can't be released by another
    await mkdir(lockPath("UNITTEST_LIVE_OWNER"));
    await writeFile(
      join(lockPath("UNITTEST_LIVE_OWNER"), "owner.json"),
      JSON.stringify({ pid: process.ppid, token: "x" })
    );
    await expect(releaseLock("UNITTEST_LIVE_OWNER")).rejects.toThrow(
      "Lock UNITTEST_LIVE_OWNER is held by another worker"
    );
    const waiting = (async () => {
      await acquireLock("UNITTEST_LIVE_OWNER");
      return "taken";
    })();
    expect(await Promise.race([waiting, delay(500, "waiting")])).toBe("waiting");
    await rm(lockPath("UNITTEST_LIVE_OWNER"), { recursive: true });
    expect(await waiting).toBe("taken");
    await releaseLock("UNITTEST_LIVE_OWNER");
  });

  test("Each run keeps its locks in a folder of its own", async () => {
    const runDir = process.env.SHARED_STATE_RUN_DIR ?? "";
    expect(dirname(runDir)).toBe(SHARED_BASE);
    expect(basename(runDir)).toMatch(/^run-\d+-\d+$/);
    expect(sharedDir()).toBe(runDir);
    // The global setup of another run (like pnpm test:unit during a run) keeps this run's folder, removing old ones.
    // What isn't a run folder is kept.
    const old = join(SHARED_BASE, `run-${Date.now() - 2 * 24 * 60 * 60_000}-1`);
    const other = join(SHARED_BASE, "unittest-not-a-run");
    await mkdir(old);
    await mkdir(other, { recursive: true });
    try {
      await resetSharedState();
      expect(existsSync(runDir)).toBe(true);
      expect(existsSync(old)).toBe(false);
      expect(existsSync(other)).toBe(true);
      expect(process.env.SHARED_STATE_RUN_DIR).not.toBe(runDir);
    } finally {
      await rm(other, { recursive: true, force: true });
      const made = process.env.SHARED_STATE_RUN_DIR;
      if (made != null && made !== runDir && dirname(made) === SHARED_BASE) {
        await rm(made, { recursive: true, force: true });
      }
      process.env.SHARED_STATE_RUN_DIR = runDir;
    }
  });

  testWithBrowser("Keywords read and wait with Playwright's locators", async ({ browser, context, page }, info) => {
    const session = new Session({ browser, context, page }, info);
    const { customKeywords } = new Pages(session);
    await session.openPage();
    await page.goto(
      dataPage(`
        <p id="number">Varausnumero 123</p>
        <button id="later" hidden>Myöhemmin</button>
        <script>setTimeout(() => document.getElementById("later").hidden = false, 300)</script>
      `)
    );
    expect(await customKeywords.getNumberFromElementText("#number")).toBe("123");
    // reachesState waits, and answers instead of failing
    expect(await reachesState(page.locator("id=later"), "visible", 5000)).toBe(true);
    expect(await reachesState(page.locator(".missing"), "attached", 200)).toBe(false);
    // A locator prints as Playwright describes it in step titles and logs
    expect(formatValue(page.locator(".card").first())).toBe("locator('.card').first()");
    expect(formatValue(page.getByTestId("reservation__status"))).toBe("getByTestId('reservation__status')");
    await session.close();
  });

  testWithBrowser("A GraphQL response's body is read for a limited time", async ({ browser, context, page }, info) => {
    // /hangs sends the headers but never ends the body, like a response from a page that is being reloaded.
    // The page comes from the same server: Chromium holds a fetch from a data: page to 127.0.0.1 for a local
    // network access permission that a headless browser never gets.
    const server = createServer((request, response) => {
      if (request.url === "/") {
        response.writeHead(200, { "content-type": "text/html" });
        response.end(
          `<button id="hangs" onclick="fetch('/hangs')">Hae</button>` +
            `<button id="errors" onclick="fetch('/errors')">Virhe</button>`
        );
      } else if (request.url === "/hangs") {
        response.writeHead(200, { "content-type": "application/json" });
        response.write('{"data":');
      } else if (request.url === "/errors") {
        response.writeHead(200, { "content-type": "application/json" });
        response.end('{"errors":[{"message":"nope"}]}');
      } else {
        response.writeHead(404).end();
      }
    });
    await once(server.listen(0, "127.0.0.1"), "listening");
    const { port } = server.address() as AddressInfo;
    try {
      const session = new Session({ browser, context, page }, info);
      await session.openPage();
      await page.goto(`http://127.0.0.1:${port}/`);
      const [hanging] = await Promise.all([
        page.waitForResponse((response) => response.url().includes("/hangs")),
        page.locator("id=hangs").click(),
      ]);
      const started = Date.now();
      expect(await graphqlErrorsIn(hanging, 1000)).toBe(false);
      expect(Date.now() - started).toBeLessThan(10_000);
      expect(info.annotations.some((annotation) => annotation.description?.includes("/hangs"))).toBe(true);
      const [failed] = await Promise.all([
        page.waitForResponse((response) => response.url().includes("/errors")),
        page.locator("id=errors").click(),
      ]);
      expect(await graphqlErrorsIn(failed, 1000)).toBe(true);
    } finally {
      server.closeAllConnections();
      server.close();
    }
  });

  testWithBrowser("Navigation keywords wait for the page", async ({ browser, context, page }, info) => {
    // The URL changes 300 ms late, like a page that is still rendering. The push button counts its clicks.
    const server = createServer((request, response) => {
      if (request.url === "/") {
        response.writeHead(200, { "content-type": "text/html" });
        response.end(`
          <button id="push" onclick="this.dataset.clicks = Number(this.dataset.clicks ?? 0) + 1;
            setTimeout(() => history.pushState({}, '', '/pushed'), 300)">Push</button>
          <a id="next" href="/next">Seuraava</a>
        `);
      } else if (request.url === "/next") {
        response.writeHead(200, { "content-type": "text/html" });
        response.end(`<p id="target" hidden>Perillä</p><script>setTimeout(() => target.hidden = false, 300)</script>`);
      } else {
        response.writeHead(404).end();
      }
    });
    await once(server.listen(0, "127.0.0.1"), "listening");
    const { port } = server.address() as AddressInfo;
    try {
      const session = new Session({ browser, context, page }, info);
      const { customKeywords } = new Pages(session);
      await session.openPage();
      await page.goto(`http://127.0.0.1:${port}/`);
      // A client side navigation (history.pushState) after the click
      await customKeywords.clickAndWaitForPage("id=push");
      expect(page.url()).toBe(`http://127.0.0.1:${port}/pushed`);
      // A full navigation, whose target element shows up after the page has loaded
      await customKeywords.clickAndWaitForNavigationWithRetry("id=next", "id=target", 2, 5000);
      expect(page.url()).toBe(`http://127.0.0.1:${port}/next`);
      // A click that opened another page is not repeated, as the element to click was on the page it left
      await page.goto(`http://127.0.0.1:${port}/`);
      const started = Date.now();
      const left = await failureOf(customKeywords.clickAndWaitForNavigationWithRetry("id=next", "id=missing", 3, 1000));
      expect(errorMessage(left)).toContain("id=missing shows after the click");
      expect(Date.now() - started).toBeLessThan(5000);
      // A click that changed the URL but kept the element on the page is repeated
      await page.goto(`http://127.0.0.1:${port}/`);
      const kept = await failureOf(customKeywords.clickAndWaitForNavigationWithRetry("id=push", "id=missing", 2, 500));
      expect(errorMessage(kept)).toContain("id=missing shows after the click");
      await expect(page.locator("id=push")).toHaveAttribute("data-clicks", "2");
    } finally {
      server.closeAllConnections();
      server.close();
    }
  });

  testWithBrowser(
    "The admin landing page is reloaded once when its server render failed",
    async ({ browser, context, page }, info) => {
      const session = new Session({ browser, context, page }, info);
      const { adminLandingpage } = new Pages(session);
      await session.openPage();
      // A failed render leaves no user and no handling variables
      const greeted = staffPage("Tervetuloa, Hannu!", {
        currentUser: { pk: 1 },
        handlingVariables: { state: "REQUIRES_HANDLING" },
      });
      const failed = staffPage("Tilavarauskäsittely", {
        currentUser: null,
        handlingData: null,
        handlingVariables: null,
      });
      let loads = 0;
      await page.route(/^https:\/\/staff\.test\//, (route) => {
        if (route.request().resourceType() !== "document") {
          return route.fulfill({ status: 204 });
        }
        loads++;
        // The second load is the one whose server render fails
        return route.fulfill({ contentType: "text/html; charset=utf-8", body: loads === 2 ? failed : greeted });
      });

      // A page that greets the admin is not reloaded
      await page.goto("https://staff.test/");
      await adminLandingpage.checksTheAdminLandingPageH1("Tervetuloa, ");
      expect(loads).toBe(1);

      // After a failed render the page is reloaded once, and the report gets a warning (LOG_LEVEL=ERROR would drop it)
      const previous = { LOG_LEVEL: process.env.LOG_LEVEL };
      process.env.LOG_LEVEL = "WARN";
      try {
        await page.goto("https://staff.test/");
        await adminLandingpage.checksTheAdminLandingPageH1("Tervetuloa, ");
      } finally {
        restoreEnv(previous);
      }
      expect(loads).toBe(3);
      expect(info.annotations.filter((annotation) => annotation.type === "warning")).toHaveLength(1);
      await session.close();
    }
  );

  testWithBrowser("Backend errors are recorded for the report", async ({ context, page }) => {
    // The server answers like a failing backend: a 500, GraphQL errors, a slow answer, the apps' 503 page (served
    // with status 200), a missing script, a blank page and a request that never answers, and the page throws an
    // uncaught error. A missing API path (404) isn't a backend error.
    const server = createServer((request, response) => {
      if (request.url === "/") {
        response.writeHead(200, { "content-type": "text/html" });
        response.end(`<script src="/missing.js"></script><script>
          fetch("/not-found");
          fetch("/boom?token=unittest-query");
          fetch("/graphql/", {
            method: "POST",
            headers: { "content-type": "application/json" },
            body: JSON.stringify({ operationName: "UnittestQuery", query: "{ x }" }),
          });
          fetch("/hangs");
          fetch("/slow");
          setTimeout(() => { throw new Error("unittest uncaught https://example.com/x?token=unittest-query"); }, 100);
        </script>`);
      } else if (request.url?.startsWith("/boom") === true) {
        response.writeHead(500).end();
      } else if (request.url === "/graphql/") {
        response.writeHead(200, { "content-type": "application/json" });
        response.end('{"errors":[{"message":"unittest error"}]}');
      } else if (request.url === "/error-page") {
        response.writeHead(200, { "content-type": "text/html" });
        response.end('<h1 data-testid="error__503--title">503: Palaamme pian!</h1>');
      } else if (request.url === "/blank") {
        response.writeHead(200, { "content-type": "text/html" });
        response.end("<html><body></body></html>");
      } else if (request.url === "/slow") {
        setTimeout(() => response.writeHead(200).end("slow"), 300);
      } else if (request.url !== "/hangs") {
        response.writeHead(404).end();
      }
    });
    await once(server.listen(0, "127.0.0.1"), "listening");
    const { port } = server.address() as AddressInfo;
    // A failed test's info, so that the unanswered request is recorded too
    const info = {
      status: "failed" as const,
      expectedStatus: "passed" as const,
      annotations: [] as Array<{ type: string; description?: string }>,
    };
    const backendErrors = new BackendErrors(info, { watched: () => true, pendingMs: 0, slowMs: 200 });
    backendErrors.watch(context);
    try {
      const uncaught = page.waitForEvent("pageerror");
      await Promise.all([
        page.waitForResponse((response) => response.url().endsWith("/not-found")),
        page.waitForResponse((response) => response.url().includes("/boom")),
        page.waitForResponse((response) => response.url().endsWith("/graphql/")),
        page.waitForRequest((request) => request.url().endsWith("/hangs")),
        page.waitForEvent("requestfinished", (request) => request.url().endsWith("/slow")),
        page.goto(`http://127.0.0.1:${port}/`),
      ]);
      await uncaught;
      // Before the next page load cancels the request that has no answer
      backendErrors.notePending();
      await page.goto(`http://127.0.0.1:${port}/error-page`);
      // The failed test's open pages: one shows an error page, the other one nothing
      const blank_page = await context.newPage();
      await blank_page.goto(`http://127.0.0.1:${port}/blank`);
      await backendErrors.finish();
    } finally {
      server.closeAllConnections();
      server.close();
    }
    const recorded = info.annotations.map((annotation) => annotation.description ?? "");
    expect(info.annotations.every((annotation) => annotation.type === "backend error")).toBe(true);
    const host = `127.0.0.1:${port}`;
    for (const expected of [
      `500 Internal Server Error: GET ${host}/boom`,
      `404 Not Found: GET ${host}/missing.js`,
      `GraphQL errors: POST ${host}/graphql/ (UnittestQuery): unittest error`,
      `GET ${host}/hangs`,
      `GET ${host}/slow`,
      `error page "503" (status 200): GET ${host}/error-page`,
      `the page shows the error page "503": ${host}/error-page`,
      `the page is blank: ${host}/blank`,
      "uncaught error in the page at /: unittest uncaught https://example.com/x",
    ]) {
      expect(
        recorded.some((description) => description.endsWith(expected)),
        expected
      ).toBe(true);
    }
    expect(recorded.join("\n")).not.toContain("unittest-query");
    expect(recorded.join("\n")).not.toContain("/not-found");
  });

  testWithBrowser("Requests that a page load ends count only if they had waited", async ({ context, page }) => {
    // The page sends a request that never answers, another one 600 ms later, and then loads the next page, which ends
    // both. The browser doesn't always report such requests as failed, so they count by how long they had waited.
    const server = createServer((request, response) => {
      if (request.url === "/") {
        response.writeHead(200, { "content-type": "text/html" });
        response.end(`<script>
          fetch("/waited");
          setTimeout(() => {
            fetch("/just-sent");
            location.href = "/next";
          }, 600);
        </script>`);
      } else if (request.url === "/next") {
        response.writeHead(200, { "content-type": "text/html" });
        response.end("<p>next</p>");
      } else if (request.url !== "/waited" && request.url !== "/just-sent") {
        response.writeHead(404).end();
      }
    });
    await once(server.listen(0, "127.0.0.1"), "listening");
    const { port } = server.address() as AddressInfo;
    // A failed test's info, so that unanswered requests are recorded
    const info = {
      status: "failed" as const,
      expectedStatus: "passed" as const,
      annotations: [] as Array<{ type: string; description?: string }>,
    };
    const backendErrors = new BackendErrors(info, { watched: () => true, pendingMs: 300 });
    backendErrors.watch(context);
    try {
      const justSent = page.waitForRequest((request) => request.url().endsWith("/just-sent"));
      await page.goto(`http://127.0.0.1:${port}/`);
      await justSent;
      await expect(page.locator("p")).toHaveText("next");
      await backendErrors.finish();
    } finally {
      server.closeAllConnections();
      server.close();
    }
    const recorded = info.annotations.map((annotation) => annotation.description ?? "").join("\n");
    expect(recorded).toContain(`then the page was reloaded or left: GET 127.0.0.1:${port}/waited`);
    expect(recorded).not.toContain("/just-sent");
  });

  testWithBrowser(
    "The session opens the test's own page first, then contexts of their own",
    async ({ browser, context, page }, info) => {
      // The server echoes a header, like the WAF bypass header that devices.ts adds to every context
      const server = createServer((request, response) => {
        response.writeHead(200, { "content-type": "text/html" });
        response.end(`<p>${String(request.headers["x-unittest-header"])}</p>`);
      });
      await once(server.listen(0, "127.0.0.1"), "listening");
      const { port } = server.address() as AddressInfo;
      const headers = { extraHTTPHeaders: { "X-Unittest-Header": "header" } };
      const session = new Session({ browser, context, page }, info);
      try {
        // The first one is Playwright's page, made with the project's `use` options
        expect(await session.openPage({ contextOptions: headers })).toBe(page);
        await session.page.goto(`http://127.0.0.1:${port}/`);
        await expect(session.page.locator("p")).toHaveText("header");

        // A later one is a new context, in the same browser or in another one
        const second = await session.openPage({ contextOptions: headers });
        expect(second.context()).not.toBe(page.context());
        expect(session.page).toBe(second);
        await second.goto(`http://127.0.0.1:${port}/`);
        await expect(second.locator("p")).toHaveText("header");
        const firefoxPage = await session.openPage({ browserName: "firefox" });
        expect(firefoxPage.context().browser()?.browserType().name()).toBe("firefox");

        // A new tab, and switching between pages
        const tab = await session.newPage();
        expect(tab.context()).toBe(firefoxPage.context());
        await session.switchTo(page);
        expect(session.page).toBe(page);
        await session.switchTo(session.latestPage());
        expect(session.page).toBe(page);

        // Closing closes what the session opened. Playwright closes its own page after the test.
        await session.close();
        expect(page.isClosed()).toBe(false);
        expect(second.isClosed()).toBe(true);
        expect(firefoxPage.isClosed()).toBe(true);
      } finally {
        await session.close();
        server.closeAllConnections();
        server.close();
      }
    }
  );

  testWithBrowser("HAR files are saved and hide secrets like the logs", async ({ browser, context, page }, info) => {
    // The server echoes the header back, so the secret is in a request header and in a response body
    const server = createServer((request, response) => {
      if (request.url === "/") {
        response.writeHead(200, { "content-type": "text/html" });
        response.end(`<p>${String(request.headers["x-unittest-secret"])}</p>`);
      } else {
        response.writeHead(404).end();
      }
    });
    await once(server.listen(0, "127.0.0.1"), "listening");
    const { port } = server.address() as AddressInfo;
    const previous = {
      WAF_BYPASS_SECRET: process.env.WAF_BYPASS_SECRET,
      ENABLE_HAR_RECORDING: process.env.ENABLE_HAR_RECORDING,
    };
    process.env.WAF_BYPASS_SECRET = "unittest-har-secret";
    // With ENABLE_HAR_RECORDING=True every context the session opens records a HAR file into the test's results
    process.env.ENABLE_HAR_RECORDING = "True";
    const session = new Session({ browser, context, page }, info);
    try {
      await session.openPage();
      const recorded = await session.openPage({
        contextOptions: { extraHTTPHeaders: { "X-Unittest-Secret": "unittest-har-secret" } },
      });
      await recorded.goto(`http://127.0.0.1:${port}/`);
      await expect(recorded.locator("p")).toHaveText("unittest-har-secret");
      await session.close();
    } finally {
      await session.close();
      restoreEnv(previous);
      server.closeAllConnections();
      server.close();
    }
    const files = (await readdir(info.outputDir)).filter((name) => /^context-\d+\.har$/.test(name));
    expect(files).toHaveLength(1);
    const text = await readFile(info.outputPath(files[0] ?? ""), "utf8");
    expect(text).not.toContain("unittest-har-secret");
    const har = JSON.parse(text) as {
      log: { entries: Array<{ request: { url: string; headers: Array<{ name: string; value: string }> } }> };
    };
    const entry = har.log.entries.find((candidate) => candidate.request.url === `http://127.0.0.1:${port}/`);
    const header = entry?.request.headers.find((candidate) => candidate.name.toLowerCase() === "x-unittest-secret");
    expect(header?.value).toBe("***");
    expect(text).toContain("<p>***</p>");
  });
});
