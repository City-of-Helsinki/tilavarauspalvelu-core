import { addDays, subDays } from "date-fns";
import { describe, test, expect } from "vitest";
import { ReservationFormType, ReservationStartInterval, ReservationTypeChoice } from "../../gql/gql-types";
import { formatApiTimeUnsafe, formatDate } from "../modules/date-utils";
import type { TimeStruct } from "../modules/date-utils/types";
import { getCreateStaffReservationFormSchema, getReservationFormSchema } from "./reservation";
import type { CreateStaffReservationFormSchema } from "./reservation";

function createInput({
  date,
  start = { hours: 9 },
  end = { hours: 12 },
}: {
  date: Date;
  start?: TimeStruct;
  end?: TimeStruct;
}) {
  return {
    type: ReservationTypeChoice.Blocked,
    date: formatDate(date),
    startTime: formatApiTimeUnsafe(start.hours ?? 0, start.minutes ?? 0),
    endTime: formatApiTimeUnsafe(end.hours ?? 0, end.minutes ?? 0),
    enableBufferTimeAfter: false,
    enableBufferTimeBefore: false,
    comments: "",
  } satisfies CreateStaffReservationFormSchema;
}

describe("CreateStaffReservation schema", () => {
  test(`date tomorrow is valid`, () => {
    const tomorrow = addDays(new Date(), 1);
    const input = createInput({ date: tomorrow });
    const result = getCreateStaffReservationFormSchema(ReservationStartInterval.Interval_15Minutes).safeParse(input);
    expect(result.success).toBeTruthy();
  });

  test("can make a past reservation for today", () => {
    const today = new Date();
    const input = createInput({ date: today, start: { hours: 0 }, end: { hours: 5 } });
    const result = getCreateStaffReservationFormSchema(ReservationStartInterval.Interval_15Minutes).safeParse(input);
    expect(result.success).toBeTruthy();
  });

  const yesterday = subDays(new Date(), 1);

  test("cant make reservation to a day past", () => {
    const input = createInput({ date: yesterday });

    const result = getCreateStaffReservationFormSchema(ReservationStartInterval.Interval_15Minutes).safeParse(input);
    expect(result.success).toBeFalsy();
    if (!result.success) {
      expect(result.error.issues.filter((x) => x.path.includes("date"))).toHaveLength(1);
    }
  });

  describe("15 min interval", () => {
    const possibleMinuteList = [0, 15, 30, 45] as const;
    const schema = getCreateStaffReservationFormSchema(ReservationStartInterval.Interval_15Minutes);
    test.for(possibleMinuteList)(`valid interval for %s minutes`, (start) => {
      const tomorrow = addDays(new Date(), 1);
      const input = createInput({
        date: tomorrow,
        start: { hours: 9, minutes: start },
        end: { hours: 10, minutes: start },
      });
      const result = schema.safeParse(input);
      expect(result.success).toBeTruthy();
    });

    test.for(generateFuzzyIntegers(20, 0, 59, possibleMinuteList))("%d is invalid for 15 min interval", (minutes) => {
      const tomorrow = addDays(new Date(), 1);
      const input = createInput({
        date: tomorrow,
        start: { hours: 9, minutes },
      });

      const result = schema.safeParse(input);
      expect(result.success).toBeFalsy();
      if (!result.success) {
        expect(result.error.issues.filter((x) => x.path.includes("startTime"))).toHaveLength(1);
      }
    });
  });

  describe("half an hour interval", () => {
    const possibleMinuteList = [0, 30] as const;

    const schema = getCreateStaffReservationFormSchema(ReservationStartInterval.Interval_30Minutes);
    test.for(possibleMinuteList)(`valid interval for %d minutes`, (start) => {
      const tomorrow = addDays(new Date(), 1);
      const input = createInput({
        date: tomorrow,
        start: { hours: 9, minutes: start },
        end: { hours: 10, minutes: start },
      });
      const result = schema.safeParse(input);
      expect(result.success).toBeTruthy();
    });

    test.for(generateFuzzyIntegers(20, 0, 59, possibleMinuteList))("%d is invalid for 30 min interval", (minutes) => {
      const tomorrow = addDays(new Date(), 1);
      const input = createInput({
        date: tomorrow,
        start: { hours: 9, minutes },
      });

      const result = schema.safeParse(input);
      expect(result.success).toBeFalsy();
      if (!result.success) {
        expect(result.error.issues.filter((x) => x.path.includes("startTime"))).toHaveLength(1);
      }
    });
  });
});

function generateFuzzyIntegers(
  count: number,
  start: number,
  end: number,
  exclusionList: ReadonlyArray<number>
): number[] {
  const set = new Set(exclusionList);
  return Array.from({ length: count })
    .map((_) => getRandomInt(start, end))
    .filter((x) => !set.has(x));
}

describe("number of persons", () => {
  function numPersonsMessages(result: { error?: { issues: Array<{ path: PropertyKey[]; message: string }> } }) {
    return (result.error?.issues ?? []).filter((x) => x.path.join(".") === "numPersons").map((x) => x.message);
  }

  test.for([ReservationFormType.ReserveeInfoForm, ReservationFormType.PurposeForm, ReservationFormType.AgeGroupForm])(
    "the customer form %s refuses a decimal number",
    (reservationForm) => {
      const schema = getReservationFormSchema({ reservationForm, minPersons: 1, maxPersons: 10 });
      expect(numPersonsMessages(schema.safeParse({ numPersons: 2.5 }))).toContain("integer");
      expect(numPersonsMessages(schema.safeParse({ numPersons: 2 }))).toEqual([]);
    }
  );

  test("the staff form refuses a decimal number", () => {
    const schema = getCreateStaffReservationFormSchema(ReservationStartInterval.Interval_15Minutes);
    const input = createInput({ date: addDays(new Date(), 1) });
    expect(numPersonsMessages(schema.safeParse({ ...input, numPersons: 2.5 }))).toEqual(["integer"]);
    expect(schema.safeParse({ ...input, numPersons: 2 }).success).toBe(true);
  });
});

function getRandomInt(min: number, max: number): number {
  const minCeiled = Math.ceil(min);
  const maxFloored = Math.floor(max);
  return Math.floor(Math.random() * (maxFloored - minCeiled) + minCeiled);
}
