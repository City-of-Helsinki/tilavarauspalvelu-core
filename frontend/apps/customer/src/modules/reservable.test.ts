import { addDays, addHours, addMinutes, endOfDay, startOfDay, startOfToday } from "date-fns";
import { vi, describe, test, expect, beforeEach, afterEach } from "vitest";
import { formatApiDateUnsafe } from "ui/src/modules/date-utils";
import { withTimeZone } from "ui/src/modules/date-utils/__test__/mocks";
import { createNodeId, toNumber } from "ui/src/modules/helpers";
import { ReservationStartInterval, ReservationStateChoice } from "@gql/gql-types";
import type { BlockingReservationFieldsFragment, IsReservableFieldsFragment } from "@gql/gql-types";
import { createMockIsReservableFieldsFragment, createMockReservableTimes } from "@test/reservation-unit.mocks";
import {
  clampDuration,
  generateReservableMap,
  getBoundCheckedReservation,
  getMaxReservationDuration,
  getMinReservationDuration,
  getSlotPropGetter,
  isRangeReservable,
  isStartTimeValid,
} from "./reservable";
import type { ReservableMap, RoundPeriod } from "./reservable";

beforeEach(() => {
  vi.useFakeTimers({
    now: new Date(2024, 0, 1, 9, 0, 0),
  });
});
afterEach(() => {
  vi.useRealTimers();
});

describe("generateReservableMap", () => {
  // Range format: { start: Date, end: Date }
  // the backend returns N of these ranges
  // they are always disjoint
  // they can be cross multiple days
  // there can be multiple of these per day
  // range can be in the past for example { start: 2021-01-01T00:00:00, end: 2029-01-01T01:00:00 }
  // - where today is 2024-01-01
  // - i.e. a long running range (more theoretical than an actual use case)

  function toRange({ start, end }: { start: Date; end: Date }) {
    return {
      startDatetime: start.toISOString(),
      endDatetime: end.toISOString(),
    };
  }

  function splitDateKey(key: string): { y: number; m: number; d: number } {
    const [y, m, d] = key.split("-").map(toNumber);
    if (y == null || m == null || d == null || !(y > 0 && m > 0 && d > 0)) {
      throw new Error("Invalid date");
    }
    return { y, m, d };
  }

  // - the easy one: all ranges in the future, one week of ranges (7 days) (from today ->)
  //   all ranges are 09:00-21:00
  test("7 days single range per day", () => {
    const data = [0, 1, 2, 3, 4, 5, 6].map((i) => ({
      start: addDays(addHours(startOfToday(), 9), i),
      end: addDays(addHours(startOfToday(), 21), i),
    }));
    const times = generateReservableMap(data.map(toRange));
    expect(times.size).toBe(7);
    for (const [key, value] of times) {
      const val = value[0];
      expect(value.length).toBe(1);
      if (val == null) {
        throw new Error("Value is null");
      }
      const { y, m, d } = splitDateKey(key);
      const start = new Date(y, m - 1, d, 9, 0, 0);
      const end = new Date(y, m - 1, d, 21, 0, 0);
      expect(val.start).toStrictEqual(start);
      expect(val.end).toStrictEqual(end);
    }
  });

  // - disjointed one 7 days
  //   - multiple ranges per day
  test("7 days multiple ranges per day", () => {
    const startHour = [9, 13];
    const endHour = [12, 17];
    const data: Array<{ start: Date; end: Date }> = [];
    for (let i = 0; i < 7; i++) {
      for (let j = 0; j < startHour.length; j++) {
        data.push({
          start: addDays(addHours(startOfToday(), startHour[j] ?? 0), i),
          end: addDays(addHours(startOfToday(), endHour[j] ?? 0), i),
        });
      }
    }
    const times = generateReservableMap(data.map(toRange));
    expect(times.size).toBe(7);
    for (const [key, value] of times) {
      expect(value.length).toBe(startHour.length);
      const { y, m, d } = splitDateKey(key);
      for (let i = 0; i < startHour.length; i++) {
        const start = new Date(y, m - 1, d, startHour[i], 0, 0);
        const end = new Date(y, m - 1, d, endHour[i], 0, 0);
        expect(value[i]?.start).toStrictEqual(start);
        expect(value[i]?.end).toStrictEqual(end);
      }
    }
  });

  test("day range continues to next day", () => {
    const start = addDays(addHours(startOfToday(), 9), 0);
    const end = addDays(addHours(startOfToday(), 21), 1);
    const data = [{ start, end }];
    const times = generateReservableMap(data.map(toRange));
    expect(times.size).toBe(2);
    for (const [key, value] of times) {
      expect(value.length).toBe(1);
      const { y, m, d } = splitDateKey(key);
      const date = new Date(y, m - 1, d, 9, 0, 0);
      const s = value[0]?.start?.getDate() === start.getDate() ? date : startOfDay(date);
      const e = value[0]?.end?.getDate() === start.getDate() ? endOfDay(start) : end;
      expect(value[0]?.start).toStrictEqual(s);
      expect(value[0]?.end).toStrictEqual(e);
    }
  });

  test("24h day range continues to next day", () => {
    const start = addDays(addHours(startOfToday(), 9), 0);
    const end = addDays(addHours(startOfToday(), 9), 1);
    const data = [{ start, end }];
    const times = generateReservableMap(data.map(toRange));
    expect(times.size).toBe(2);
    for (const [key, value] of times) {
      expect(value.length).toBe(1);
      const { y, m, d } = splitDateKey(key);
      const date = new Date(y, m - 1, d, 9, 0, 0);
      const s = value[0]?.start?.getDate() === start.getDate() ? date : startOfDay(date);
      const e = value[0]?.end?.getDate() === start.getDate() ? endOfDay(start) : end;
      expect(value[0]?.start).toStrictEqual(s);
      expect(value[0]?.end).toStrictEqual(e);
    }
  });

  test("00:00-00:00 24h day range, should be a single day", () => {
    const start = addDays(startOfToday(), 0);
    const end = addDays(startOfToday(), 1);
    const data = [{ start, end }];
    const times = generateReservableMap(data.map(toRange));
    expect(times.size).toBe(1);
    for (const [key, value] of times) {
      expect(value.length).toBe(1);
      const { y, m, d } = splitDateKey(key);
      const date = new Date(y, m - 1, d, 0, 0, 0);
      expect(value[0]?.start).toStrictEqual(date);
      expect(value[0]?.end).toStrictEqual(endOfDay(date));
    }
  });

  test("single range covering a full year from today", () => {
    const start = addDays(startOfToday(), 0);
    const end = addDays(startOfToday(), 365);
    const data = [{ start, end }];
    const times = generateReservableMap(data.map(toRange));
    expect(times.size).toBe(365);
    for (const [key, value] of times) {
      expect(value.length).toBe(1);
      const { y, m, d } = splitDateKey(key);
      const date = new Date(y, m - 1, d, 0, 0, 0);
      expect(value[0]?.start).toStrictEqual(date);
      expect(value[0]?.end).toStrictEqual(endOfDay(date));
    }
  });

  test("single range covering two years starting from a year ago has only future days", () => {
    const start = addDays(startOfToday(), -365);
    const end = addDays(startOfToday(), 365);
    const data = [{ start, end }];
    const times = generateReservableMap(data.map(toRange));
    expect(times.size).toBe(365);
    for (const [key, value] of times) {
      expect(value.length).toBe(1);
      const { y, m, d } = splitDateKey(key);
      const date = new Date(y, m - 1, d, 0, 0, 0);
      expect(value[0]?.start).toStrictEqual(date);
      expect(value[0]?.end).toStrictEqual(endOfDay(date));
    }
  });

  test("two days with a gap adds only two days", () => {
    const data = [
      { start: addDays(startOfToday(), 0), end: addDays(startOfToday(), 1) },
      { start: addDays(startOfToday(), 2), end: addDays(startOfToday(), 3) },
    ];
    const times = generateReservableMap(data.map(toRange));
    expect(times.size).toBe(2);
    for (const [key, value] of times) {
      expect(value.length).toBe(1);
      const { y, m, d } = splitDateKey(key);
      const date = new Date(y, m - 1, d, 0, 0, 0);
      const start = value[0]?.start;
      const end = value[0]?.end;
      if (start?.getDate() === date.getDate()) {
        expect(start).toStrictEqual(date);
        expect(end).toStrictEqual(endOfDay(date));
      } else {
        expect(start).toStrictEqual(date);
        expect(end).toStrictEqual(endOfDay(date));
      }
    }
  });

  test("30 days a year from now", () => {
    const start = addDays(startOfToday(), 365);
    const end = addDays(startOfToday(), 395);
    const data = [{ start, end }];
    const times = generateReservableMap(data.map(toRange));
    expect(times.size).toBe(30);
    for (const [key, value] of times) {
      expect(value.length).toBe(1);
      const { y, m, d } = splitDateKey(key);
      const date = new Date(y, m - 1, d, 0, 0, 0);
      expect(value[0]?.start).toStrictEqual(date);
      expect(value[0]?.end).toStrictEqual(endOfDay(date));
    }
  });
});

describe("isStartTimeValid", () => {
  test("YES for 15 min intervals", () => {
    const date = startOfDay(addDays(new Date(), 1));
    const start = addHours(date, 9);
    const interval = ReservationStartInterval.Interval_15Minutes;
    const reservableTimes = createMockReservableTimes();
    expect(isStartTimeValid(start, reservableTimes, interval)).toBe(true);
  });
  test("YES for 30 min intervals", () => {
    const date = startOfDay(addDays(new Date(), 1));
    const start = addHours(date, 9);
    const interval = ReservationStartInterval.Interval_30Minutes;
    const reservableTimes = createMockReservableTimes();
    expect(isStartTimeValid(start, reservableTimes, interval)).toBe(true);
  });
  test("YES for 60 min intervals", () => {
    const date = startOfDay(addDays(new Date(), 1));
    const start = addHours(date, 9);
    const interval = ReservationStartInterval.Interval_60Minutes;
    const reservableTimes = createMockReservableTimes();
    expect(isStartTimeValid(start, reservableTimes, interval)).toBe(true);
  });
  test("NO for 60 min intervals", () => {
    const date = startOfDay(addDays(new Date(), 1));
    const start = addHours(date, 9.5);
    const interval = ReservationStartInterval.Interval_60Minutes;
    const reservableTimes = createMockReservableTimes();
    expect(isStartTimeValid(start, reservableTimes, interval)).toBe(false);
  });
  test("YES for 120 min intervals", () => {
    const date = startOfDay(addDays(new Date(), 1));
    const start = addHours(date, 10);
    const interval = ReservationStartInterval.Interval_120Minutes;
    const reservableTimes = createMockReservableTimes();
    expect(isStartTimeValid(start, reservableTimes, interval)).toBe(true);
  });
  test("NO for 120 min intervals", () => {
    const date = startOfDay(addDays(new Date(), 1));
    const start = addHours(date, 9);
    const interval = ReservationStartInterval.Interval_120Minutes;
    const reservableTimes = createMockReservableTimes();
    expect(isStartTimeValid(start, reservableTimes, interval)).toBe(false);
  });
});

describe("isRangeReservable", () => {
  function createInput({
    start,
    end,
    reservableTimes,
    activeApplicationRounds,
    ...rest
  }: {
    start: Date;
    end: Date;
    bufferTimeBefore?: number;
    bufferTimeAfter?: number;
    reservableTimes?: ReservableMap;
    reservations?: BlockingReservationFieldsFragment[];
    interval?: ReservationStartInterval;
    maxReservationDuration?: IsReservableFieldsFragment["maxReservationDuration"];
    minReservationDuration?: IsReservableFieldsFragment["minReservationDuration"];
    activeApplicationRounds?: RoundPeriod[];
    reservationsMinDaysBefore?: number;
    reservationsMaxDaysBefore?: number;
    reservationEndsAt?: Date;
  }) {
    return {
      range: {
        start,
        end,
      },
      reservationUnit: createMockIsReservableFieldsFragment(rest),
      activeApplicationRounds: activeApplicationRounds ?? [],
      reservableTimes: reservableTimes ?? createMockReservableTimes(),
      blockingReservations: rest.reservations ?? [],
    };
  }

  test("YES for the base case", () => {
    const start = addHours(startOfDay(addDays(new Date(), 1)), 10);
    const input = createInput({
      start,
      end: addHours(start, 2),
    });
    expect(isRangeReservable(input)).toBe(true);
  });

  test("NO for starting in the past", () => {
    const now = new Date();
    const start = addHours(startOfDay(now), now.getHours() - 1);
    const input = createInput({
      start,
      end: addHours(start, 2),
    });
    expect(isRangeReservable(input)).toBe(false);
  });

  test("NO if end < start", () => {
    const start = addHours(startOfDay(Date.now()), 10);
    const input = createInput({
      start,
      end: addHours(start, -1),
    });
    expect(isRangeReservable(input)).toBe(false);
  });

  test("YES for a 12h case", () => {
    const date = startOfDay(addDays(new Date(), 1));
    const input = createInput({
      start: addHours(date, 9),
      end: addHours(date, 21),
    });
    expect(isRangeReservable(input)).toBe(true);
  });

  test("NO if the range is shorter than interval", () => {
    const date = startOfDay(addDays(new Date(), 1));
    const input = createInput({
      start: addHours(date, 9),
      end: addHours(date, 10),
      interval: ReservationStartInterval.Interval_120Minutes,
    });
    expect(isRangeReservable(input)).toBe(false);
  });

  test("YES if the range is exactly an interval", () => {
    const date = startOfDay(addDays(new Date(), 1));
    const input = createInput({
      start: addHours(date, 10),
      end: addHours(date, 12),
      interval: ReservationStartInterval.Interval_120Minutes,
    });
    expect(isRangeReservable(input)).toBe(true);
  });

  test("NO if the range start time doesn't match interval", () => {
    const date = startOfDay(addDays(new Date(), 1));
    const input = createInput({
      start: addHours(date, 11),
      end: addHours(date, 13),
      interval: ReservationStartInterval.Interval_120Minutes,
    });
    expect(isRangeReservable(input)).toBe(false);
  });

  test("NO if the range is not divisible with interval", () => {
    const date = startOfDay(addDays(new Date(), 1));
    const input = createInput({
      start: addHours(date, 10),
      end: addHours(date, 13),
      interval: ReservationStartInterval.Interval_120Minutes,
    });
    expect(isRangeReservable(input)).toBe(false);
  });

  test("NO if the range is longer than maximum reservation length", () => {
    const date = startOfDay(addDays(new Date(), 1));
    const input = createInput({
      start: addHours(date, 9),
      end: addHours(date, 21),
      maxReservationDuration: 60,
    });
    expect(isRangeReservable(input)).toBe(false);
  });

  test("NO if the range is shorter than minimum reservation length", () => {
    const date = startOfDay(addDays(new Date(), 1));
    const input = createInput({
      start: addHours(date, 9),
      end: addHours(date, 21),
      maxReservationDuration: 60,
    });
    expect(isRangeReservable(input)).toBe(false);
  });

  test("NO if the range is not within the reservable times", () => {
    const date = startOfDay(addDays(new Date(), 31));
    const input = createInput({
      start: addHours(date, 9),
      end: addHours(date, 11),
    });
    expect(isRangeReservable(input)).toBe(false);
  });

  test("NO if the range is before the minimum reservation date", () => {
    const date = startOfDay(addDays(new Date(), 1));
    const input = createInput({
      start: addHours(date, 9),
      end: addHours(date, 11),
      reservationsMinDaysBefore: 2,
    });
    expect(isRangeReservable(input)).toBe(false);
  });

  describe("minimum days before in New York", () => {
    // 22:00 on 9 June in New York is 05:00 on 10 June in Helsinki.
    // The backend counts the days from the start of today in Helsinki, so the first allowed start is 00:00 on 11 June.
    function createNewYorkInput(start: Date) {
      vi.setSystemTime(new Date("2026-06-10T02:00:00Z"));
      return createInput({ start, end: addHours(start, 1), reservationsMinDaysBefore: 1 });
    }

    test("NO for 07:00 on 10 June in Helsinki", () => {
      withTimeZone("America/New_York", () => {
        const input = createNewYorkInput(new Date("2026-06-10T04:00:00Z"));
        expect(isRangeReservable(input)).toBe(false);
      });
    });

    test("NO for 23:00 on 10 June in Helsinki", () => {
      withTimeZone("America/New_York", () => {
        const input = createNewYorkInput(new Date("2026-06-10T20:00:00Z"));
        expect(isRangeReservable(input)).toBe(false);
      });
    });

    test("YES for 00:00 on 11 June in Helsinki", () => {
      withTimeZone("America/New_York", () => {
        const input = createNewYorkInput(new Date("2026-06-10T21:00:00Z"));
        expect(isRangeReservable(input)).toBe(true);
      });
    });
  });

  test("NO if the range is after the maximum reservation date", () => {
    const date = startOfDay(addDays(new Date(), 10));
    const input = createInput({
      start: addHours(date, 9),
      end: addHours(date, 11),
      reservationsMaxDaysBefore: 9,
    });
    expect(isRangeReservable(input)).toBe(false);
  });

  describe("collisions with other reservations", () => {
    function createMockReservation({
      start,
      end,
      state = ReservationStateChoice.Confirmed,
      bufferTimeAfter = 0,
      bufferTimeBefore = 0,
      isBlocked = false,
    }: {
      start: Date;
      end: Date;
      state?: ReservationStateChoice;
      bufferTimeAfter?: number;
      bufferTimeBefore?: number;
      isBlocked?: boolean;
    }): BlockingReservationFieldsFragment {
      return {
        id: createNodeId("ReservationNode", 1),
        pk: 1,
        bufferTimeAfter: 60 * 60 * bufferTimeAfter,
        bufferTimeBefore: 60 * 60 * bufferTimeBefore,
        state,
        beginsAt: start.toISOString(),
        endsAt: end.toISOString(),
        isBlocked,
        numPersons: null,
        affectedReservationUnits: [],
      };
    }

    test("NO if there is a collision with another reservation", () => {
      const date = startOfDay(addDays(new Date(), 1));
      const input = createInput({
        start: addHours(date, 9),
        end: addHours(date, 11),
        reservations: [
          createMockReservation({
            start: addHours(date, 8),
            end: addHours(date, 12),
          }),
        ],
      });
      expect(isRangeReservable(input)).toBe(false);
    });

    test("NO if colliding to Created state", () => {
      const date = startOfDay(addDays(new Date(), 1));
      const input = createInput({
        start: addHours(date, 9),
        end: addHours(date, 11),
        reservations: [
          createMockReservation({
            start: addHours(date, 8),
            end: addHours(date, 12),
            state: ReservationStateChoice.Created,
          }),
        ],
      });
      expect(isRangeReservable(input)).toBe(false);
    });

    test("NO if colliding to WaitingForPayment state", () => {
      const date = startOfDay(addDays(new Date(), 1));
      const input = createInput({
        start: addHours(date, 9),
        end: addHours(date, 11),
        reservations: [
          createMockReservation({
            start: addHours(date, 8),
            end: addHours(date, 12),
            state: ReservationStateChoice.WaitingForPayment,
          }),
        ],
      });
      expect(isRangeReservable(input)).toBe(false);
    });

    test("YES if colliding to Cancelled state", () => {
      const date = startOfDay(addDays(new Date(), 1));
      const input = createInput({
        start: addHours(date, 9),
        end: addHours(date, 11),
        reservations: [
          createMockReservation({
            start: addHours(date, 8),
            end: addHours(date, 12),
            state: ReservationStateChoice.Cancelled,
          }),
        ],
      });
      expect(isRangeReservable(input)).toBe(true);
    });

    test("YES if colliding to Denied state", () => {
      const date = startOfDay(addDays(new Date(), 1));
      const input = createInput({
        start: addHours(date, 9),
        end: addHours(date, 11),
        reservations: [
          createMockReservation({
            start: addHours(date, 8),
            end: addHours(date, 12),
            state: ReservationStateChoice.Denied,
          }),
        ],
      });
      expect(isRangeReservable(input)).toBe(true);
    });

    test("YES if buffer time is after the other reservation", () => {
      const date = startOfDay(addDays(new Date(), 1));
      const input = createInput({
        start: addHours(date, 10),
        end: addHours(date, 11),
        reservations: [
          createMockReservation({
            start: addHours(date, 8),
            end: addHours(date, 9),
            bufferTimeAfter: 1,
            bufferTimeBefore: 1,
          }),
        ],
      });
      expect(isRangeReservable(input)).toBe(true);
    });

    test("YES if buffer time is before the other reservation", () => {
      const date = startOfDay(addDays(new Date(), 1));
      const input = createInput({
        start: addHours(date, 8),
        end: addHours(date, 9),
        reservations: [
          createMockReservation({
            start: addHours(date, 10),
            end: addHours(date, 11),
            bufferTimeAfter: 1,
            bufferTimeBefore: 1,
          }),
        ],
      });
      expect(isRangeReservable(input)).toBe(true);
    });

    test("NO colliding to anothers before buffer time", () => {
      const date = startOfDay(addDays(new Date(), 1));
      const input = createInput({
        start: addHours(date, 8),
        end: addHours(date, 10),
        reservations: [
          createMockReservation({
            start: addHours(date, 10),
            end: addHours(date, 11),
            bufferTimeAfter: 1,
            bufferTimeBefore: 1,
          }),
        ],
      });
      expect(isRangeReservable(input)).toBe(false);
    });

    test("NO our buffer time would collide with another", () => {
      const date = startOfDay(addDays(new Date(), 1));
      const input = createInput({
        start: addHours(date, 9),
        end: addHours(date, 11),
        bufferTimeAfter: 1,
        bufferTimeBefore: 1,
        reservations: [
          createMockReservation({
            start: addHours(date, 8),
            end: addHours(date, 12),
          }),
        ],
      });
      expect(isRangeReservable(input)).toBe(false);
    });

    test("should pick the larger buffer time of the two", () => {
      const date = startOfDay(addDays(new Date(), 1));
      const input = createInput({
        start: addHours(date, 9),
        end: addHours(date, 11),
        bufferTimeAfter: 1,
        bufferTimeBefore: 1,
        reservations: [
          createMockReservation({
            start: addHours(date, 12),
            end: addHours(date, 13),
            bufferTimeBefore: 2,
          }),
        ],
      });
      expect(isRangeReservable(input)).toBe(false);
    });

    test("YES if colliding to Blocked reservations buffer time", () => {
      const date = startOfDay(addDays(new Date(), 1));
      const input = createInput({
        start: addHours(date, 9),
        end: addHours(date, 11),
        bufferTimeAfter: 1,
        bufferTimeBefore: 1,
        reservations: [
          createMockReservation({
            start: addHours(date, 12),
            end: addHours(date, 13),
            bufferTimeBefore: 2,
            isBlocked: true,
          }),
        ],
      });
      expect(isRangeReservable(input)).toBe(true);
    });

    test("YES if buffers would collide with each other (new before)", () => {
      const date = startOfDay(addDays(new Date(), 1));
      const input = createInput({
        start: addHours(date, 9),
        end: addHours(date, 11),
        bufferTimeAfter: 1,
        bufferTimeBefore: 1,
        reservations: [
          createMockReservation({
            start: addHours(date, 12),
            end: addHours(date, 13),
            bufferTimeAfter: 1,
            bufferTimeBefore: 1,
          }),
        ],
      });
      expect(isRangeReservable(input)).toBe(true);
    });
    test("YES if buffers would collide with each other (new after)", () => {
      const date = startOfDay(addDays(new Date(), 1));
      const input = createInput({
        start: addHours(date, 14),
        end: addHours(date, 15),
        bufferTimeAfter: 1,
        bufferTimeBefore: 1,
        reservations: [
          createMockReservation({
            start: addHours(date, 12),
            end: addHours(date, 13),
            bufferTimeAfter: 1,
            bufferTimeBefore: 1,
          }),
        ],
      });
      expect(isRangeReservable(input)).toBe(true);
    });
  });
  test("YES if the reservation begins before the reservation window ends and ends after it", () => {
    const start = addHours(startOfDay(addDays(new Date(), 1)), 10);
    const input = createInput({
      start,
      end: addHours(start, 2),
      reservationEndsAt: addHours(start, 1),
    });
    expect(isRangeReservable(input)).toBe(true);
  });
  test("NO if the reservation begins when the reservation window ends", () => {
    const start = addHours(startOfDay(addDays(new Date(), 1)), 10);
    const input = createInput({
      start,
      end: addHours(start, 2),
      reservationEndsAt: start,
    });
    expect(isRangeReservable(input)).toBe(false);
  });
  test("NO if the reservation would overlap with an application round", () => {
    const date = startOfDay(addDays(new Date(), 1));
    const input = createInput({
      start: addHours(date, 9),
      end: addHours(date, 11),
      activeApplicationRounds: [
        {
          reservationPeriodBeginDate: formatApiDateUnsafe(addDays(date, -10)),
          reservationPeriodEndDate: formatApiDateUnsafe(addDays(date, 10)),
        },
      ],
    });
    expect(isRangeReservable(input)).toBe(false);
  });
  test("YES if not overlapping with an application round", () => {
    const date = startOfDay(addDays(new Date(), 1));
    const input = createInput({
      start: addHours(date, 9),
      end: addHours(date, 11),
      activeApplicationRounds: [
        {
          reservationPeriodBeginDate: formatApiDateUnsafe(addDays(date, 2)),
          reservationPeriodEndDate: formatApiDateUnsafe(addDays(date, 20)),
        },
      ],
    });
    expect(isRangeReservable(input)).toBe(true);
  });
  test("NO if the reservation is on the last day of an application round", () => {
    const date = startOfDay(addDays(new Date(), 1));
    const input = createInput({
      start: addHours(date, 22),
      end: addHours(date, 23),
      activeApplicationRounds: [
        {
          reservationPeriodBeginDate: formatApiDateUnsafe(addDays(date, -10)),
          reservationPeriodEndDate: formatApiDateUnsafe(date),
        },
      ],
    });
    expect(isRangeReservable(input)).toBe(false);
  });
  test("YES if the reservation is on the day after an application round", () => {
    const date = startOfDay(addDays(new Date(), 2));
    const input = createInput({
      start: addHours(date, 0),
      end: addHours(date, 1),
      activeApplicationRounds: [
        {
          reservationPeriodBeginDate: formatApiDateUnsafe(addDays(date, -10)),
          reservationPeriodEndDate: formatApiDateUnsafe(addDays(date, -1)),
        },
      ],
    });
    expect(isRangeReservable(input)).toBe(true);
  });
});

describe("getSlotPropGetter", () => {
  function createGetter({
    customValidation,
    reservableTimes = createMockReservableTimes(),
  }: {
    customValidation?: (date: Date) => boolean;
    reservableTimes?: ReservableMap;
  } = {}) {
    return getSlotPropGetter({
      reservableTimes,
      activeApplicationRounds: [],
      reservationsMinDaysBefore: 0,
      reservationsMaxDaysBefore: 0,
      customValidation,
    });
  }

  test("returns empty props for a reservable slot", () => {
    const date = addHours(startOfDay(addDays(new Date(), 1)), 10);
    expect(createGetter()(date)).toEqual({});
  });

  test("returns inactive class when slot is not reservable", () => {
    const date = addHours(startOfDay(addDays(new Date(), 40)), 10);
    expect(createGetter()(date)).toEqual({
      className: "rbc-timeslot-inactive",
    });
  });

  test("returns inactive class when custom validation fails", () => {
    const date = addHours(startOfDay(addDays(new Date(), 1)), 10);
    expect(createGetter({ customValidation: () => false })(date)).toEqual({
      className: "rbc-timeslot-inactive",
    });
  });
});

describe("getBoundCheckedReservation", () => {
  test("extends short reservations to the minimum duration", () => {
    const start = addHours(startOfDay(addDays(new Date(), 1)), 10);
    const end = addMinutes(start, 10);
    const reservation = getBoundCheckedReservation({
      start,
      end,
      reservationUnit: {
        minReservationDuration: 30 * 60,
        maxReservationDuration: 4 * 60 * 60,
        reservationStartInterval: ReservationStartInterval.Interval_30Minutes,
      },
      durationOptions: [{ label: "30 min", value: 30 }],
    });
    expect(reservation).toEqual({
      start,
      end: addMinutes(start, 30),
    });
  });

  test("rounds duration up to the nearest interval", () => {
    const start = addHours(startOfDay(addDays(new Date(), 1)), 10);
    const end = addMinutes(start, 70);
    const reservation = getBoundCheckedReservation({
      start,
      end,
      reservationUnit: {
        minReservationDuration: 30 * 60,
        maxReservationDuration: 4 * 60 * 60,
        reservationStartInterval: ReservationStartInterval.Interval_60Minutes,
      },
      durationOptions: [{ label: "30 min", value: 30 }],
    });
    expect(reservation).toEqual({
      start,
      end: addMinutes(start, 120),
    });
  });
});

describe("duration helpers", () => {
  test("getMinReservationDuration defaults to 30 minutes", () => {
    expect(getMinReservationDuration({ minReservationDuration: null })).toBe(30);
    expect(getMinReservationDuration({ minReservationDuration: 90 * 60 })).toBe(90);
  });

  test("getMaxReservationDuration defaults to max safe integer", () => {
    expect(getMaxReservationDuration({ maxReservationDuration: null })).toBe(Number.MAX_SAFE_INTEGER);
    expect(getMaxReservationDuration({ maxReservationDuration: 90 * 60 })).toBe(90);
  });

  test("clampDuration respects default option floor and maximum", () => {
    expect(clampDuration(10, 0, 120, [{ label: "30 min", value: 30 }])).toBe(30);
    expect(clampDuration(150, 30, 120, [{ label: "30 min", value: 30 }])).toBe(120);
  });
});
