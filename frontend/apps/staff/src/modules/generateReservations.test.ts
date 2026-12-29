import { addDays, nextMonday } from "date-fns";
import { describe, expect, test } from "vitest";
import { WEEKDAYS_SORTED } from "ui/src/modules/const";
import { formatApiDate, formatDate } from "ui/src/modules/date-utils";
import { withTimeZone } from "ui/src/modules/date-utils/__test__/mocks";
import { Weekday } from "@gql/gql-types";
import { generateReservations } from "./generateReservations";

function createInput({
  startingDate,
  endingDate,
  startTime = "00:00",
  endTime = "01:00",
  repeatOnDays: repeatOnDayList = [Weekday.Tuesday],
  repeatPattern = "weekly" as const,
}: {
  startingDate?: Date;
  endingDate?: Date;
  startTime?: string;
  endTime?: string;
  repeatOnDays?: Weekday[];
  repeatPattern?: "weekly" | "biweekly";
}) {
  const today = new Date();
  const dtoday = Date.UTC(today.getFullYear(), today.getMonth(), today.getDate());

  const start = startingDate ?? today;
  // two weeks is 13 days since the last day is inclusive
  const end = endingDate ?? addDays(dtoday, 13);
  return {
    startingDate: formatDate(start),
    endingDate: formatDate(end),
    startTime,
    endTime,
    repeatOnDays: repeatOnDayList,
    repeatPattern,
  };
}

describe("generate reservations", () => {
  test("can generate reservations with valid data", () => {
    const resultList = generateReservations(createInput({}));
    expect(resultList).toHaveLength(2);
  });

  test("two weeks twice a week", () => {
    const resultList = generateReservations(
      createInput({
        repeatOnDays: [Weekday.Tuesday, Weekday.Thursday],
      })
    );
    expect(resultList).toHaveLength(4);
  });

  test("two weeks every day a week => 15 elements", () => {
    const resultList = generateReservations(
      createInput({
        repeatOnDays: WEEKDAYS_SORTED,
      })
    );
    expect(resultList).toHaveLength(14);
  });

  // inclusive of both start and end
  test("monday to monday with only mondays => two elements", () => {
    const start = nextMonday(new Date());
    const resultList = generateReservations(
      createInput({
        startingDate: start,
        endingDate: addDays(start, 7),
        repeatOnDays: [Weekday.Monday],
      })
    );
    expect(resultList).toHaveLength(2);
  });

  test("repeat on for less than a week has inclusive range [start, end]", () => {
    const start = nextMonday(new Date());
    const resultList = generateReservations(
      createInput({
        startingDate: start,
        endingDate: addDays(start, 1),
        repeatOnDays: [Weekday.Monday, Weekday.Tuesday],
      })
    );
    expect(resultList).toHaveLength(2);
  });

  test("repeat on monday with no monday on range => empty result", () => {
    const start = nextMonday(new Date());
    const resultList = generateReservations(
      createInput({
        startingDate: addDays(start, 1),
        endingDate: addDays(start, 6),
        repeatOnDays: [Weekday.Monday],
      })
    );
    expect(resultList).toHaveLength(0);
  });

  test("four weeks once a week weekly", () => {
    const today = new Date();
    const resultList = generateReservations(
      createInput({
        endingDate: addDays(today, 27),
        repeatOnDays: [Weekday.Monday],
      })
    );
    expect(resultList).toHaveLength(4);
  });

  test("four weeks once a week biweekly", () => {
    const today = new Date();
    const resultList = generateReservations(
      createInput({
        endingDate: addDays(today, 27),
        repeatOnDays: [Weekday.Monday],
        repeatPattern: "biweekly",
      })
    );
    expect(resultList).toHaveLength(2);
  });

  test("start date > end date => empty array", () => {
    const today = new Date();
    const resultList = generateReservations(
      createInput({
        startingDate: addDays(today, 28),
        endingDate: addDays(today, 20),
        repeatOnDays: [Weekday.Monday],
      })
    );
    expect(resultList).toHaveLength(0);
  });

  test("start date === end date => one", () => {
    const today = new Date();
    const resultList = generateReservations(
      createInput({
        endingDate: addDays(today, 28),
        startingDate: addDays(today, 28),
        repeatOnDays: WEEKDAYS_SORTED,
      })
    );
    expect(resultList).toHaveLength(1);
  });

  test.each(["Europe/Helsinki", "UTC", "America/New_York", "Asia/Tokyo"])(
    "returns the selected calendar days in %s",
    (timeZone) => {
      withTimeZone(timeZone, () => {
        const resultList = generateReservations({
          // 1.6.2099 is a Monday
          startingDate: "1.6.2099",
          endingDate: "14.6.2099",
          startTime: "10:00",
          endTime: "11:00",
          repeatOnDays: [Weekday.Monday],
          repeatPattern: "weekly",
        });
        expect(resultList.map((x) => formatApiDate(x.date))).toEqual(["2099-06-01", "2099-06-08"]);
      });
    }
  );
});
