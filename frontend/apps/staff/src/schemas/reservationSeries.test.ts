import { addDays } from "date-fns";
import { expect, test } from "vitest";
import { formatDate } from "ui/src/modules/date-utils";
import { ReservationStartInterval, ReservationTypeChoice, Weekday } from "@gql/gql-types";
import { getReservationSeriesSchema } from "./reservationSeries";
import type { ReservationSeriesFormValues } from "./reservationSeries";

const tomorrow = addDays(new Date(), 1);
const interval = ReservationStartInterval.Interval_15Minutes;

function createInput({
  type = ReservationTypeChoice.Blocked,
  startingDate = formatDate(tomorrow),
  endingDate = formatDate(addDays(tomorrow, 6)),
  repeatOnDays: repeatOnDayList = [Weekday.Tuesday],
  repeatPattern = "weekly",
  startTime = "09:00",
  endTime = "10:15",
  seriesName = "name",
  enableBufferTimeAfter = false,
  enableBufferTimeBefore = false,
}: Partial<ReservationSeriesFormValues>): ReservationSeriesFormValues {
  return {
    type,
    startingDate,
    endingDate,
    repeatOnDays: repeatOnDayList,
    repeatPattern,
    enableBufferTimeAfter,
    enableBufferTimeBefore,
    comments: "",
    startTime,
    endTime,
    seriesName,
  };
}

test("one week blocked reservation on a single day is valid", () => {
  const result = getReservationSeriesSchema(interval).safeParse(createInput({}));
  expect(result.success).toBeTruthy();
});

test("no repeat days fails with a translation key", () => {
  const result = getReservationSeriesSchema(interval).safeParse(createInput({ repeatOnDays: [] }));

  expect(result.error?.issues).toEqual([
    expect.objectContaining({ path: ["repeatOnDays"], message: "Array must contain at least 1 element(s)" }),
  ]);
});

test("over 24h time should fail", () => {
  const result = getReservationSeriesSchema(interval).safeParse(
    createInput({
      startTime: "32:00",
      endTime: "33:15",
    })
  );

  expect(result.success).toBeFalsy();
});

test(`invalid time string should fail`, () => {
  const result = getReservationSeriesSchema(interval).safeParse(
    createInput({
      startTime: "fo:ba",
    })
  );

  expect(result.success).toBeFalsy();
});

test(`time start after time end should fail`, () => {
  const result = getReservationSeriesSchema(interval).safeParse(
    createInput({
      startTime: "10:30",
      endTime: "10:00",
    })
  );

  expect(result.success).toBeFalsy();
});
