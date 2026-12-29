import { vi, describe, test, expect } from "vitest";
import { ReservationStartInterval } from "../../../gql/gql-types";
import type { ReservationNode } from "../../../gql/gql-types";
import { getIntervalMinutes } from "../../modules/conversion";
import { getEventBuffers } from "./utils";

const tfunction = (str: string, options: { count: number }) => {
  const countString = options?.count > 1 ? "plural" : "singular";
  return options?.count ? `${options.count} ${countString}` : str;
};

vi.mock("next-i18next/pages", () => ({
  i18n: {
    t: (str: string, options: { count: number }) => tfunction(str, options),
  },
}));

test("getIntervalMinutes", () => {
  expect(getIntervalMinutes(ReservationStartInterval.Interval_15Minutes)).toBe(15);
  expect(getIntervalMinutes(ReservationStartInterval.Interval_30Minutes)).toBe(30);
  expect(getIntervalMinutes(ReservationStartInterval.Interval_60Minutes)).toBe(60);
  expect(getIntervalMinutes(ReservationStartInterval.Interval_90Minutes)).toBe(90);
});

describe("getEventBuffers", () => {
  test("outputs correct buffers", () => {
    const eventList = [
      {
        id: "1234",
        beginsAt: new Date("2019-09-22T12:00:00+00:00").toString(),
        endsAt: new Date("2019-09-22T13:00:00+00:00").toString(),
        bufferTimeBefore: 3600,
        bufferTimeAfter: 5400,
      },
      {
        id: "3456",
        beginsAt: new Date("2019-09-22T15:00:00+00:00").toString(),
        endsAt: new Date("2019-09-22T16:00:00+00:00").toString(),
        bufferTimeBefore: null,
        bufferTimeAfter: 9000,
      },
    ] as ReservationNode[];

    expect(getEventBuffers([])).toEqual([]);
    expect(getEventBuffers(eventList)).toEqual([
      {
        start: new Date("2019-09-22T11:00:00+00:00"),
        end: new Date("2019-09-22T12:00:00+00:00"),
        event: {
          ...eventList[0],
          state: "BUFFER",
        },
      },
      {
        start: new Date("2019-09-22T13:00:00+00:00"),
        end: new Date("2019-09-22T14:30:00+00:00"),
        event: {
          ...eventList[0],
          state: "BUFFER",
        },
      },
      {
        start: new Date("2019-09-22T16:00:00+00:00"),
        end: new Date("2019-09-22T18:30:00+00:00"),
        event: {
          ...eventList[1],
          state: "BUFFER",
        },
      },
    ]);
  });
});
