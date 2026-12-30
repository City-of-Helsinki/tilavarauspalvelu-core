import type { DeepRequired } from "react-hook-form";
import { addDays, addHours, addMonths, endOfDay, getHours, set, startOfDay, startOfToday } from "date-fns";
import { vi, describe, test, expect, beforeEach, afterEach, beforeAll, afterAll } from "vitest";
import type { TFunction } from "i18next";
import { formatApiDateUnsafe } from "ui/src/modules/date-utils";
import { withTimeZone } from "ui/src/modules/date-utils/__test__/mocks";
import { createNodeId } from "ui/src/modules/helpers";
import type { ReadonlyDeep } from "ui/src/modules/helpers";
import {
  ReservationUnitPublishingState,
  ReservationKind,
  ReservationStartInterval,
  ReservationUnitReservationState,
} from "@gql/gql-types";
import type { AccessType, ReservationUnitNode, EquipmentFieldsFragment } from "@gql/gql-types";
import { createMockIsReservableFieldsFragment } from "@test/reservation-unit.mocks";
import { generateNameFragment } from "@test/test.gql.utils";
import { TIMERS_TO_FAKE } from "@test/test.utils";
import { dateToKey, generateReservableMap } from "./reservable";
import type { ReservableMap, RoundPeriod } from "./reservable";
import {
  getDayIntervals,
  getEquipmentCategories,
  getEquipmentList,
  getPossibleTimesForDay,
  getReservationUnitAccessPeriods,
  isInTimeSpan,
  isReservationUnitPublished,
  getReservationUnitReservableState,
  getLastPossibleReservationDate,
  getNextAvailableTime,
  formatNDays,
} from "./reservationUnit";
import type {
  NotReservableFieldsFragmentNarrow,
  GetPossibleTimesForDayProps,
  LastPossibleReservationDateProps,
  AvailableTimesProps,
} from "./reservationUnit";

describe("getPossibleTimesForDay", () => {
  beforeEach(() => {
    vi.useFakeTimers({
      toFake: [...TIMERS_TO_FAKE],
      // use two numbers for hour so we don't need to pad with 0
      now: new Date(2024, 0, 1, 10, 0, 0),
    });
  });
  afterEach(() => {
    vi.useRealTimers();
  });

  function mockReservableTimes(): ReservableMap {
    const map: ReservableMap = new Map();
    for (let i = 0; i < 30; i++) {
      const date = addDays(startOfToday(), i);
      const key = formatApiDateUnsafe(date);
      const value = [{ start: startOfDay(date), end: endOfDay(date) }];
      map.set(key, value);
    }
    return map;
  }

  function createInput({
    date,
    interval = ReservationStartInterval.Interval_30Minutes,
    duration = 30,
    reservableTimes: reservableTimeMap = mockReservableTimes(),
  }: {
    date: Date;
    interval?: ReservationStartInterval;
    duration?: number;
    bufferTimeBefore?: number;
    bufferTimeAfter?: number;
    reservableTimes?: ReservableMap;
  }): GetPossibleTimesForDayProps {
    return {
      date,
      reservationUnit: createMockIsReservableFieldsFragment({ interval }),
      activeApplicationRounds: [] as const,
      reservableTimes: reservableTimeMap,
      duration,
      blockingReservations: [] as const,
    };
  }

  // Only the day matters. The time only must not be in the past.
  test("returns a list of possible times for today in the future", () => {
    const date = startOfToday();
    const hour = getHours(new Date());
    const input = createInput({ date });
    const output: Array<{ label: string; value: string }> = [];
    for (let i = hour; i < 24; i++) {
      // now is not in the set
      if (i !== hour) {
        output.push({ label: `${i}:00`, value: `${i}:00` });
      }
      output.push({ label: `${i}:30`, value: `${i}:30` });
    }
    expect(getPossibleTimesForDay(input)).toStrictEqual(output);
  });

  test("interval is 60 mins", () => {
    const date = startOfToday();
    const hour = getHours(new Date()) + 1;
    const input = createInput({
      date,
      interval: ReservationStartInterval.Interval_60Minutes,
    });
    const output: Array<{ label: string; value: string }> = [];
    for (let i = hour; i < 24; i++) {
      output.push({ label: `${i}:00`, value: `${i}:00` });
    }
    expect(getPossibleTimesForDay(input)).toStrictEqual(output);
  });

  test("interval is 120 mins", () => {
    const date = startOfToday();
    const hour = getHours(new Date()) + 2;
    const input = createInput({
      date,
      interval: ReservationStartInterval.Interval_120Minutes,
    });
    const output: Array<{ label: string; value: string }> = [];
    for (let i = hour; i < 24; i += 2) {
      output.push({ label: `${i}:00`, value: `${i}:00` });
    }
    expect(getPossibleTimesForDay(input)).toStrictEqual(output);
  });

  test("no ranges for past days", () => {
    const date = addDays(startOfToday(), -1);
    const input = createInput({ date });
    expect(getPossibleTimesForDay(input)).toStrictEqual([]);
  });

  test("no reservable times for the date", () => {
    const date = startOfToday();
    const reservableTimeMap = mockReservableTimes();
    reservableTimeMap.delete(dateToKey(date));
    const input = createInput({ date, reservableTimes: reservableTimeMap });
    expect(getPossibleTimesForDay(input)).toStrictEqual([]);
  });

  test("multiple reservable times for the date", () => {
    const date = startOfToday();
    const reservableTimeMap = mockReservableTimes();
    reservableTimeMap.set(dateToKey(date), [
      { start: addHours(date, 12), end: addHours(date, 14) },
      { start: addHours(date, 16), end: addHours(date, 17) },
    ]);
    const input = createInput({ date, reservableTimes: reservableTimeMap });
    const output = ["12:00", "12:30", "13:00", "13:30", "16:00", "16:30"].map((label) => ({ label, value: label }));
    expect(getPossibleTimesForDay(input)).toStrictEqual(output);
  });

  test("duration is longer than the available times", () => {
    const date = startOfToday();
    const reservableTimeMap = mockReservableTimes();
    reservableTimeMap.set(dateToKey(date), [
      { start: addHours(date, 10), end: addHours(date, 11) },
      { start: addHours(date, 12), end: addHours(date, 14) },
      { start: addHours(date, 16), end: addHours(date, 18) },
      { start: addHours(date, 19), end: addHours(date, 20) },
    ]);
    const input = createInput({ date, duration: 150, reservableTimes: reservableTimeMap });
    expect(getPossibleTimesForDay(input)).toStrictEqual([]);
  });

  // getPossibleTimesForDay calls isRangeReservable many times, and each call copies arrays.
  test("performance", () => {
    const date = startOfToday();
    const reservableTimeMap = mockReservableTimes();
    reservableTimeMap.set(dateToKey(date), [
      { start: addHours(date, 10), end: addHours(date, 11) },
      { start: addHours(date, 12), end: addHours(date, 14) },
      { start: addHours(date, 16), end: addHours(date, 18) },
      { start: addHours(date, 19), end: addHours(date, 20) },
    ]);
    const input = createInput({ date, reservableTimes: reservableTimeMap });
    const start = performance.now();
    getPossibleTimesForDay(input);
    const end = performance.now();
    expect(end - start).toBeLessThan(20);
  });
});

describe("isReservationUnitPublished", () => {
  const EnumT = ReservationUnitPublishingState;
  test.each([
    [EnumT.Published, true],
    [EnumT.ScheduledHiding, true],
    [EnumT.Archived, false],
    [EnumT.Draft, false],
    [EnumT.Hidden, false],
    [EnumT.ScheduledPeriod, false],
    [EnumT.ScheduledPublishing, false],
  ])("%s expect %s", (state, expected) => {
    expect(isReservationUnitPublished({ publishingState: state })).toBe(expected);
  });
});

function createMockEquipment({
  name,
  categoryName,
  pk = 1,
}: {
  name: string;
  categoryName?: string;
  pk?: number;
}): ReadonlyDeep<DeepRequired<EquipmentFieldsFragment>> {
  const cat = categoryName || name;
  return {
    id: name,
    pk,
    ...generateNameFragment(name),
    category: {
      id: cat,
      ...generateNameFragment(cat),
      // The frontend matches the category to a known list by nameFi.
      nameFi: cat,
    },
  };
}

describe("getEquipmentCategories", () => {
  test("empty equipments list", () => {
    expect(getEquipmentCategories([])).toStrictEqual([]);
  });

  test("with equipment out of predefined order", () => {
    const equipment = ["Item A", "Item B", "Item C"].map((name) => createMockEquipment({ name }));
    expect(getEquipmentCategories(equipment)).toStrictEqual(["Muu"]);
  });

  test("with equipment in predefined order", () => {
    const equipment = [
      {
        name: "Item A",
        categoryName: "Liittimet",
      },
      {
        name: "Item B",
        categoryName: "Keittiö",
      },
      {
        name: "Item C",
        categoryName: "Foobar",
      },
      {
        name: "Item D",
        categoryName: "Pelikonsoli",
      },
      {
        name: "Item ABC 2",
        categoryName: "Keittiö",
      },
      {
        name: "Item ABC 1",
        categoryName: "Keittiö",
      },
    ].map(createMockEquipment);

    expect(getEquipmentCategories(equipment)).toStrictEqual(["Keittiö", "Pelikonsoli", "Liittimet", "Muu"]);
  });
});

describe("getEquipmentList", () => {
  test("empty equipments list", () => {
    expect(getEquipmentList([], "fi")).toStrictEqual([]);
  });

  test("with equipment out of predefined order", () => {
    const equipment = ["Item A", "Item B", "Item C"].map((name) => createMockEquipment({ name }));
    expect(getEquipmentList(equipment, "fi")).toStrictEqual(["Item A FI", "Item B FI", "Item C FI"]);
  });

  test("with equipment in predefined order", () => {
    const equipment: Array<ReadonlyDeep<DeepRequired<EquipmentFieldsFragment>>> = [
      createMockEquipment({ name: "Item A", categoryName: "Liittimet" }),
      createMockEquipment({ name: "Item B", categoryName: "Keittiö" }),
      createMockEquipment({ name: "Item C 2", categoryName: "Foobar" }),
      createMockEquipment({ name: "Item D", categoryName: "Pelikonsoli" }),
      createMockEquipment({ name: "Item ABC 2", categoryName: "Keittiö" }),
      createMockEquipment({ name: "Item ABC 1", categoryName: "Keittiö" }),
      createMockEquipment({ name: "Item C 1", categoryName: "Barfoo" }),
    ];

    expect(getEquipmentList(equipment, "fi")).toStrictEqual([
      "Item ABC 1 FI",
      "Item ABC 2 FI",
      "Item B FI",
      "Item D FI",
      "Item A FI",
      "Item C 1 FI",
      "Item C 2 FI",
    ]);
  });
});

describe("getReservationUnitReservableState", () => {
  function constructReservationUnitNode({
    minReservationDuration = 3600,
    maxReservationDuration = 3600,
    reservationState = ReservationUnitReservationState.Reservable,
    reservationBeginsAt,
    reservableTimeSpans: reservableTimeSpanList = [],
  }: {
    minReservationDuration?: number;
    maxReservationDuration?: number;
    reservationState?: ReservationUnitReservationState;
    reservationBeginsAt?: Date;
    reservableTimeSpans?: ReservationUnitNode["reservableTimeSpans"];
  }): NotReservableFieldsFragmentNarrow {
    return {
      id: createNodeId("ReservationUnitNode", 1),
      reservationKind: ReservationKind.Direct,
      minReservationDuration,
      maxReservationDuration,
      reservationBeginsAt: reservationBeginsAt?.toISOString() ?? null,
      reservationState,
      reservableTimeSpans: reservableTimeSpanList,
    };
  }

  const date = new Date().toISOString().split("T")[0];
  const defaultTimeSpanList = [
    {
      startDatetime: `${date}T04:00:00+00:00`,
      endDatetime: `${date}T20:00:00+00:00`,
    },
  ];

  test.for([{ spans: undefined }, { spans: [] }])("not reservable with no time spans", ({ spans: spanList }) => {
    const input = constructReservationUnitNode({
      reservableTimeSpans: spanList,
      reservationState: ReservationUnitReservationState.Reservable,
    });
    const { isReservable } = getReservationUnitReservableState(input);
    expect(isReservable).toBe(false);
  });

  test.for([
    {
      reservationState: ReservationUnitReservationState.Reservable,
      expected: true,
    },
    {
      reservationState: ReservationUnitReservationState.ScheduledClosing,
      expected: true,
    },
    {
      reservationState: ReservationUnitReservationState.ReservationClosed,
      expected: false,
    },
    {
      reservationState: ReservationUnitReservationState.ScheduledReservation,
      expected: false,
    },
    {
      reservationState: ReservationUnitReservationState.ScheduledPeriod,
      expected: false,
    },
  ])("determines reservability correctly for state $reservationState", ({ reservationState, expected }) => {
    const input = constructReservationUnitNode({
      reservableTimeSpans: defaultTimeSpanList,
      reservationState,
      reservationBeginsAt: addDays(new Date(), -1),
    });
    const { isReservable } = getReservationUnitReservableState(input);
    expect(isReservable).toBe(expected);
  });

  test.for([
    {
      reservableTimeSpans: defaultTimeSpanList,
      reservationBeginsAt: addDays(new Date(), 5),
      reservationsMaxDaysBefore: 5,
      expected: false,
    },
    {
      reservableTimeSpans: undefined,
      reservationBeginsAt: addDays(new Date(), 5),
      reservationsMaxDaysBefore: 4,
      expected: false,
    },
  ])("returns correct value with buffer days", ({ expected, ...rest }) => {
    const input = constructReservationUnitNode(rest);
    const { isReservable } = getReservationUnitReservableState(input);
    expect(isReservable).toBe(expected);
  });

  test("returns a reason when min/max durations are missing", () => {
    expect(
      getReservationUnitReservableState(
        constructReservationUnitNode({
          reservableTimeSpans: defaultTimeSpanList,
          minReservationDuration: 0,
          maxReservationDuration: 0,
          reservationBeginsAt: addDays(new Date(), -1),
        })
      )
    ).toEqual({
      isReservable: false,
      reason: "reservationUnit has no min/max reservation duration",
    });
  });

  test("returns a reason for seasonal-only reservation units", () => {
    expect(
      getReservationUnitReservableState({
        ...constructReservationUnitNode({
          reservableTimeSpans: defaultTimeSpanList,
          reservationBeginsAt: addDays(new Date(), -1),
        }),
        reservationKind: ReservationKind.Season,
      })
    ).toEqual({
      isReservable: false,
      reason: "reservationUnit is only available for seasonal booking",
    });
  });
});

describe("getDayIntervals", () => {
  test("getDayIntervals from 9 to 17 with 30 min interval", () => {
    const input = {
      startTime: { h: 9, m: 0 },
      endTime: { h: 17, m: 0 },
      interval: ReservationStartInterval.Interval_30Minutes,
    };
    const output: Array<{ h: number; m: number }> = [];
    for (let i = 9; i < 17; i++) {
      output.push({ h: i, m: 0 });
      output.push({ h: i, m: 30 });
    }
    const resultList = getDayIntervals(input.startTime, input.endTime, input.interval);
    expect(resultList).toEqual(output);
  });
  test("getDayIntervals from 9 to 17 with 15 min interval", () => {
    const input = {
      startTime: { h: 9, m: 0 },
      endTime: { h: 17, m: 0 },
      interval: ReservationStartInterval.Interval_15Minutes,
    };
    const output: Array<{ h: number; m: number }> = [];
    for (let i = 9; i < 17; i++) {
      output.push({ h: i, m: 0 });
      output.push({ h: i, m: 15 });
      output.push({ h: i, m: 30 });
      output.push({ h: i, m: 45 });
    }
    const resultList = getDayIntervals(input.startTime, input.endTime, input.interval);
    expect(resultList).toEqual(output);
  });
  test("getDayIntervals from 9 to 17 with 60 min interval", () => {
    const input = {
      startTime: { h: 9, m: 0 },
      endTime: { h: 17, m: 0 },
      interval: ReservationStartInterval.Interval_60Minutes,
    };
    const output: Array<{ h: number; m: number }> = [];
    for (let i = 9; i < 17; i++) {
      output.push({ h: i, m: 0 });
    }
    const resultList = getDayIntervals(input.startTime, input.endTime, input.interval);
    expect(resultList).toEqual(output);
  });
  test("getDayIntervals from 0 to 24 with 30 min interval", () => {
    const input = {
      startTime: { h: 0, m: 0 },
      endTime: { h: 24, m: 0 },
      interval: ReservationStartInterval.Interval_30Minutes,
    };
    const output: Array<{ h: number; m: number }> = [];
    for (let i = 0; i < 24; i++) {
      output.push({ h: i, m: 0 });
      output.push({ h: i, m: 30 });
    }
    const resultList = getDayIntervals(input.startTime, input.endTime, input.interval);
    expect(resultList).toEqual(output);
  });
  test("getDayIntervals with invalid range", () => {
    const input = {
      startTime: { h: 17, m: 0 },
      endTime: { h: 9, m: 0 },
      interval: ReservationStartInterval.Interval_30Minutes,
    };
    const resultList = getDayIntervals(input.startTime, input.endTime, input.interval);
    expect(resultList).toEqual([]);
  });
  test("getDayIntervals with 0 size range", () => {
    const input = {
      startTime: { h: 17, m: 0 },
      endTime: { h: 17, m: 0 },
      interval: ReservationStartInterval.Interval_30Minutes,
    };
    const resultList = getDayIntervals(input.startTime, input.endTime, input.interval);
    expect(resultList).toEqual([]);
  });
  test("getDayIntervals with uneven times", () => {
    const input = {
      startTime: { h: 9, m: 20 },
      endTime: { h: 17, m: 20 },
      interval: ReservationStartInterval.Interval_30Minutes,
    };
    const output: Array<{ h: number; m: number }> = [];
    for (let i = 9; i < 17; i++) {
      output.push({ h: i, m: 20 });
      output.push({ h: i, m: 50 });
    }
    const resultList = getDayIntervals(input.startTime, input.endTime, input.interval);
    expect(resultList).toEqual(output);
  });
  test("getDayIntervals with uneven times", () => {
    const input = {
      startTime: { h: 9, m: 20 },
      endTime: { h: 17, m: 0 },
      interval: ReservationStartInterval.Interval_30Minutes,
    };
    const output: Array<{ h: number; m: number }> = [];
    for (let i = 9; i < 17; i++) {
      output.push({ h: i, m: 20 });
      if (i < 16) {
        output.push({ h: i, m: 50 });
      }
    }
    const resultList = getDayIntervals(input.startTime, input.endTime, input.interval);
    expect(resultList).toEqual(output);
  });
});

describe("getLastPossibleReservationDate", () => {
  beforeAll(() => {
    vi.useFakeTimers({
      now: new Date(2024, 0, 1, 9, 0, 0),
    });
  });
  afterAll(() => {
    vi.useRealTimers();
  });

  function createInput({
    reservationsMaxDaysBefore = null,
    reservableTimeSpans: reservableTimeSpanList = [],
    reservationEndsAt,
  }: {
    reservationsMaxDaysBefore?: number | null;
    reservableTimeSpans?: Array<{
      begin: Date;
      end: Date;
    }>;
    reservationEndsAt?: Date;
  }): LastPossibleReservationDateProps {
    return {
      reservationsMaxDaysBefore,
      reservableTimeSpans: reservableTimeSpanList?.map(({ begin, end }) => ({
        startDatetime: begin.toISOString(),
        endDatetime: end.toISOString(),
      })),
      reservationEndsAt: reservationEndsAt?.toISOString() ?? null,
    };
  }

  test("returns null without reservableTimeSpans", () => {
    const input = createInput({
      reservationsMaxDaysBefore: 1,
      reservationEndsAt: addDays(new Date(), 10),
    });
    expect(getLastPossibleReservationDate(input)).toBeNull();
  });

  test("if 'reservationsMaxDaysBefore' is set to 1 returns tomorrow", () => {
    const today = new Date();
    const input = createInput({
      reservationsMaxDaysBefore: 1,
      reservableTimeSpans: [
        {
          begin: addDays(today, -10),
          end: addDays(today, 10),
        },
      ],
      reservationEndsAt: addDays(today, 10),
    });
    const tommorow = addDays(today, 1);
    expect(getLastPossibleReservationDate(input)).toEqual(tommorow);
  });

  test("if 'reservationEndsAt' is set for tomorrow returns tomorrow", () => {
    const tomorrow = addDays(new Date(), 1);
    const input = createInput({
      reservationsMaxDaysBefore: 1,
      reservableTimeSpans: [
        {
          begin: addDays(new Date(), -10),
          end: addDays(new Date(), 10),
        },
      ],
      reservationEndsAt: tomorrow,
    });
    expect(getLastPossibleReservationDate(input)).toEqual(tomorrow);
  });

  test("if 'reservableTimeSpans' contains a range that ends tomorrow returns tomorrow", () => {
    const tomorrow = addDays(new Date(), 1);
    const input = createInput({
      reservableTimeSpans: [
        {
          begin: addDays(new Date(), -10),
          end: tomorrow,
        },
      ],
    });
    expect(getLastPossibleReservationDate(input)).toEqual(tomorrow);
  });

  test("returns the minimum of the above", () => {
    const input = createInput({
      reservationsMaxDaysBefore: 5,
      reservableTimeSpans: [
        {
          begin: addDays(new Date(), -10),
          end: addDays(new Date(), 10),
        },
      ],
      reservationEndsAt: addDays(new Date(), 3),
    });
    const expected = addDays(new Date(), 3);
    expect(getLastPossibleReservationDate(input)).toEqual(expected);
  });
});

function constructDate(date: Date, hours: number, minutes: number) {
  return set(date, { hours, minutes, seconds: 0, milliseconds: 0 });
}
// Start from happy path data and change one thing at a time. Do not cast the inputs.
// This prevents false positives from wrong mocks, which matters most in the error cases.

describe("getNextAvailableTime", () => {
  beforeAll(() => {
    vi.useFakeTimers({
      toFake: [...TIMERS_TO_FAKE],
      now: new Date(2024, 0, 1, 9, 0, 0),
    });
  });
  afterAll(() => {
    vi.useRealTimers();
  });

  let reservableTimeMap: ReservableMap;
  beforeEach(() => {
    const today = new Date();
    reservableTimeMap = new Map();
    reservableTimeMap.set(formatApiDateUnsafe(today), [
      { start: constructDate(today, 11, 0), end: constructDate(today, 12, 0) },
      { start: constructDate(today, 13, 0), end: constructDate(today, 15, 0) },
      { start: constructDate(today, 16, 0), end: constructDate(today, 17, 0) },
      { start: constructDate(today, 18, 0), end: constructDate(today, 20, 0) },
    ]);
    reservableTimeMap.set(formatApiDateUnsafe(addDays(today, 1)), [
      {
        start: constructDate(addDays(today, 1), 10, 0),
        end: constructDate(addDays(today, 1), 15, 0),
      },
    ]);
  });

  function mockOpenTimes(start: Date, days: number, data?: Array<{ start: Date; end: Date }>) {
    for (let i = 0; i < days; i++) {
      reservableTimeMap.set(
        dateToKey(addDays(start, i)),
        data ?? [
          {
            start: constructDate(addDays(start, i), 10, 0),
            end: constructDate(addDays(start, i), 15, 0),
          },
        ]
      );
    }
  }

  function createInput({
    start,
    duration,
    reservationsMinDaysBefore = null,
    reservationsMaxDaysBefore = null,
    activeApplicationRounds: activeApplicationRoundList = [],
  }: {
    start: Date;
    duration: number;
    reservationsMinDaysBefore?: number | null;
    reservationsMaxDaysBefore?: number | null;
    activeApplicationRounds?: RoundPeriod[];
  }): Readonly<AvailableTimesProps> {
    return {
      start,
      duration,
      reservationUnit: {
        id: createNodeId("ReservationUnit", 1),
        reservationsMinDaysBefore,
        reservationsMaxDaysBefore,
        bufferTimeBefore: 0,
        bufferTimeAfter: 0,
        reservationStartInterval: ReservationStartInterval.Interval_30Minutes,
        maxReservationDuration: null,
        minReservationDuration: null,
        reservationBeginsAt: null,
        reservationEndsAt: null,
        reservableTimeSpans: [],
      },
      activeApplicationRounds: activeApplicationRoundList,
      blockingReservations: [],
      reservableTimes: reservableTimeMap,
    } as const;
  }

  test("finds the next available time for today", () => {
    const today = new Date();
    const input = createInput({
      start: today,
      duration: 60,
    });
    const value = getNextAvailableTime(input);
    const date = startOfDay(today);
    expect(value).toEqual(addHours(date, 11));
  });

  // there is earlier times available but they are too short
  test("finds the first long enough time today", () => {
    const today = new Date();
    const input = createInput({
      start: today,
      duration: 90,
    });
    const value = getNextAvailableTime(input);
    const date = startOfDay(today);
    expect(value).toEqual(addHours(date, 13));
  });

  // today is reservable, has available times but they are too short
  test("looking for tomorrow finds the correct length time", () => {
    const start = addDays(new Date(), 1);
    const input = createInput({
      start,
      duration: 90,
    });
    const value = getNextAvailableTime(input);
    const date = startOfDay(start);
    expect(value).toEqual(addHours(date, 10));
  });

  test("finds the next available time tomorrow when today has too short times", () => {
    const start = new Date();
    const input = createInput({
      start,
      duration: 300,
    });
    const value = getNextAvailableTime(input);
    const date = startOfDay(addDays(new Date(), 1));
    expect(value).toEqual(addHours(date, 10));
  });

  test("finds no available times if the duration is too long", () => {
    const today = new Date();
    const shortTimeList = reservableTimeMap.get(formatApiDateUnsafe(today));
    if (!shortTimeList) {
      throw new Error("Mock data broken");
    }
    mockOpenTimes(today, 5, shortTimeList);
    const input = createInput({
      start: today,
      duration: 160,
    });
    const value = getNextAvailableTime(input);
    expect(value).toBeNull();
  });

  test("Finds a date even if there are empty ranges before it", () => {
    const today = new Date();
    mockOpenTimes(today, 7, []);
    const date = addDays(today, 7);
    reservableTimeMap.set(formatApiDateUnsafe(date), [
      {
        start: constructDate(date, 10, 0),
        end: constructDate(date, 15, 0),
      },
    ]);
    const input = createInput({
      start: today,
      duration: 30,
    });
    const value = getNextAvailableTime(input);
    expect(value).toEqual(addHours(startOfDay(date), 10));
  });

  test("Finds a single date after two months", () => {
    const today = new Date();
    mockOpenTimes(today, 7, []);
    const date = addMonths(today, 2);
    reservableTimeMap.set(formatApiDateUnsafe(date), [
      {
        start: constructDate(date, 10, 0),
        end: constructDate(date, 15, 0),
      },
    ]);
    const input = createInput({
      start: today,
      duration: 30,
    });
    const value = getNextAvailableTime(input);
    expect(value).toEqual(addHours(startOfDay(date), 10));
  });

  test("Finds a date after a requested date", () => {
    const today = new Date();
    const date1 = addMonths(today, 1);
    const date2 = addMonths(today, 6);
    mockOpenTimes(today, 7, []);
    reservableTimeMap.set(formatApiDateUnsafe(today), [
      {
        start: constructDate(date1, 10, 0),
        end: constructDate(date1, 15, 0),
      },
    ]);
    reservableTimeMap.set(formatApiDateUnsafe(date2), [
      {
        start: constructDate(date2, 10, 0),
        end: constructDate(date2, 15, 0),
      },
    ]);
    const input = createInput({
      start: addDays(date1, 1),
      duration: 30,
    });
    const value = getNextAvailableTime(input);
    expect(value).toEqual(addHours(startOfDay(date2), 10));
  });

  describe("reservationsMinDaysBefore check", () => {
    test("Min days before 0, should find today", () => {
      const today = new Date();
      mockOpenTimes(today, 2 * 7);
      const input = createInput({
        start: today,
        duration: 60,
        reservationsMinDaysBefore: 0,
      });
      const value = getNextAvailableTime(input);
      const date = startOfDay(today);
      expect(value).toEqual(addHours(date, 10));
    });

    test("Min days before 1, should find tomorrow", () => {
      const today = new Date();
      mockOpenTimes(today, 2 * 7);
      const input = createInput({
        start: today,
        duration: 60,
        reservationsMinDaysBefore: 1,
      });
      const value = getNextAvailableTime(input);
      const date = startOfDay(addDays(today, 1));
      expect(value).toEqual(addHours(date, 10));
    });

    test("finds the next available time a week from now", () => {
      const today = new Date();
      mockOpenTimes(today, 2 * 7);
      const input = createInput({
        start: today,
        duration: 60,
        reservationsMinDaysBefore: 7,
      });
      const value = getNextAvailableTime(input);
      const date = startOfDay(addDays(today, 7));
      expect(value).toEqual(addHours(date, 10));
    });

    test("NO times if times are only available before reservationsMinDaysBefore", () => {
      const today = new Date();
      const cpy = new Date(today);
      mockOpenTimes(today, 7);
      const input = createInput({
        start: today,
        duration: 60,
        reservationsMinDaysBefore: 7,
      });
      const value = getNextAvailableTime(input);
      expect(value).toBeNull();
      // date should not be modified
      expect(today).toEqual(cpy);
    });
  });

  describe("reservationsMaxDaysBefore check", () => {
    test("Max days before 0, should find a week from now", () => {
      const today = new Date();
      mockOpenTimes(today, 2 * 7);
      const input = createInput({
        start: addDays(today, 7),
        duration: 60,
        reservationsMaxDaysBefore: 0,
      });
      const value = getNextAvailableTime(input);
      const date = startOfDay(addDays(today, 7));
      expect(value).toEqual(addHours(date, 10));
    });

    test("Max days before undefined is equal to 0", () => {
      const today = new Date();
      mockOpenTimes(today, 2 * 7);
      const input = createInput({
        start: addDays(today, 7),
        duration: 60,
        reservationsMaxDaysBefore: undefined,
      });
      const value = getNextAvailableTime(input);
      const date = startOfDay(addDays(today, 7));
      expect(value).toEqual(addHours(date, 10));
    });

    test("Max days before 6, should not find a week from now", () => {
      const today = new Date();
      mockOpenTimes(today, 2 * 7);
      const input = createInput({
        start: addDays(today, 7),
        duration: 60,
        reservationsMaxDaysBefore: 6,
      });
      const value = getNextAvailableTime(input);
      expect(value).toBeNull();
    });

    test("NO times if times are only available after reservationsMaxDaysBefore", () => {
      const today = new Date();
      const cpy = new Date(today);
      reservableTimeMap.set(formatApiDateUnsafe(today), []);
      const input = createInput({
        start: today,
        duration: 30,
        reservationsMaxDaysBefore: 1,
      });
      const value = getNextAvailableTime(input);
      expect(value).toBeNull();
      // date should not be modified
      expect(today).toEqual(cpy);
    });
  });

  describe("activeApplicationRounds", () => {
    test("finds the next available time after activeApplicationRounds", () => {
      const today = new Date();
      mockOpenTimes(today, 30);
      const end = addDays(today, 7);
      const activeApplicationRoundList: RoundPeriod[] = [
        {
          reservationPeriodBeginDate: formatApiDateUnsafe(addDays(today, -7)),
          reservationPeriodEndDate: formatApiDateUnsafe(end),
        },
      ];
      const input = createInput({
        start: today,
        duration: 60,
        activeApplicationRounds: activeApplicationRoundList,
      });
      const value = getNextAvailableTime(input);
      const date = startOfDay(addDays(end, 1));
      expect(value).toEqual(addHours(date, 10));
    });

    test("multiple overlapping activeApplicationRounds", () => {
      const today = new Date();
      mockOpenTimes(today, 30);
      const end = addDays(today, 7);
      const activeApplicationRoundList: RoundPeriod[] = [
        {
          reservationPeriodBeginDate: formatApiDateUnsafe(addDays(today, -7)),
          reservationPeriodEndDate: formatApiDateUnsafe(end),
        },
        {
          reservationPeriodBeginDate: formatApiDateUnsafe(addDays(today, -5)),
          reservationPeriodEndDate: formatApiDateUnsafe(addDays(end, 2)),
        },
      ];
      const input = createInput({
        start: today,
        duration: 60,
        activeApplicationRounds: activeApplicationRoundList,
      });
      const value = getNextAvailableTime(input);
      const date = startOfDay(addDays(end, 3));
      expect(value).toEqual(addHours(date, 10));
    });

    test("finds a time between non-overlapping activeApplicationRounds", () => {
      const today = new Date();
      mockOpenTimes(today, 60);
      const middle = addDays(today, 7);
      const activeApplicationRoundList: RoundPeriod[] = [
        {
          reservationPeriodBeginDate: formatApiDateUnsafe(addDays(today, -7)),
          reservationPeriodEndDate: formatApiDateUnsafe(middle),
        },
        {
          reservationPeriodBeginDate: formatApiDateUnsafe(addDays(middle, 2)),
          reservationPeriodEndDate: formatApiDateUnsafe(addDays(middle, 10)),
        },
      ];
      const input = createInput({
        start: today,
        duration: 60,
        activeApplicationRounds: activeApplicationRoundList,
      });
      const value = getNextAvailableTime(input);
      const date = startOfDay(addDays(middle, 1));
      expect(value).toEqual(addHours(date, 10));
    });

    test("no times available after activeApplicationRound", () => {
      const today = new Date();
      mockOpenTimes(today, 30);
      const end = addDays(today, 31);
      const activeApplicationRoundList: RoundPeriod[] = [
        {
          reservationPeriodBeginDate: formatApiDateUnsafe(addDays(today, -7)),
          reservationPeriodEndDate: formatApiDateUnsafe(end),
        },
      ];
      const input = createInput({
        start: addDays(end, 1),
        duration: 60,
        activeApplicationRounds: activeApplicationRoundList,
      });
      const value = getNextAvailableTime(input);
      expect(value).toBeNull();
    });

    test("finds the first Helsinki day after the round in New York", () => {
      // The round ends on 7 June in Helsinki. The unit opens at 02:00 in Helsinki,
      // which is 19:00 on the day before in New York.
      // The first free slot is 02:00 on 8 June in Helsinki, which is 7 June in New York.
      const originalNow = new Date();
      vi.setSystemTime(new Date("2026-06-01T09:00:00Z"));
      try {
        withTimeZone("America/New_York", () => {
          const spanList = Array.from({ length: 20 }, (_, i) => ({
            startDatetime: new Date(Date.UTC(2026, 4, 31 + i, 23, 0)).toISOString(),
            endDatetime: new Date(Date.UTC(2026, 5, 1 + i, 3, 0)).toISOString(),
          }));
          const input = createInput({
            start: new Date(),
            duration: 60,
            activeApplicationRounds: [
              { reservationPeriodBeginDate: "2026-05-25", reservationPeriodEndDate: "2026-06-07" },
            ],
          });
          const value = getNextAvailableTime({ ...input, reservableTimes: generateReservableMap(spanList) });
          expect(value).toEqual(new Date("2026-06-07T23:00:00Z"));
        });
      } finally {
        vi.setSystemTime(originalNow);
      }
    });

    test("performance: finds the next available time after a long application round", () => {
      mockOpenTimes(new Date(), 2 * 365);
      const activeApplicationRoundList: RoundPeriod[] = [
        {
          reservationPeriodBeginDate: formatApiDateUnsafe(new Date()),
          reservationPeriodEndDate: formatApiDateUnsafe(addDays(new Date(), 365)),
        },
      ];
      const today = new Date();
      const input = createInput({
        start: today,
        duration: 60,
        activeApplicationRounds: activeApplicationRoundList,
      });
      const perfStart = performance.now();
      const value = getNextAvailableTime(input);
      const perfEnd = performance.now();
      const perfTime = perfEnd - perfStart;
      expect(value).toBeInstanceOf(Date);
      expect(perfTime).toBeLessThan(100);
    });
  });
});

describe("formatNDays", () => {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const mockT = ((key: string, record: any) => `${record.count} ${key}`) as TFunction;

  // The same options as in the admin UI. This is the main use case.
  test.for([
    { value: 14, label: "2 common:weeks" },
    { value: 30, label: "1 common:months" },
    { value: 60, label: "2 common:months" },
    { value: 90, label: "3 common:months" },
    { value: 182, label: "6 common:months" },
    { value: 365, label: "12 common:months" },
    { value: 730, label: "24 common:months" },
  ])("formats $value days correctly as $label", ({ value, label }) => {
    const result = formatNDays(mockT, value);
    expect(result).toBe(label);
  });

  test.for([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13])("formats < 2 weeks as days", (val) => {
    const result = formatNDays(mockT, val);
    expect(result).toBe(`${val} common:days`);
  });

  test("formats 0 days as a empty string", () => {
    const result = formatNDays(mockT, 0);
    expect(result).toBe("");
  });

  test.for([14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29])("formats %s days as weeks", (val) => {
    const result = formatNDays(mockT, val);
    expect(result).toBe(`${Math.floor(val / 7)} common:weeks`);
  });

  test.for(Array.from({ length: 30 }, (_, i) => 30 + Math.random() * 10 * i).map(Math.floor))(
    "formats %s days > as months",
    (days) => {
      const result = formatNDays(mockT, days);
      expect(result).toBe(`${Math.floor(days / 30)} common:months`);
    }
  );

  test.for(Array.from({ length: 30 }, () => Math.random() * 365))("removes decimals from %s", (days) => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const t = ((_key: string, record: any) => `${record.count}`) as TFunction;
    const result = formatNDays(t, days);
    expect(result).toBe(Math.floor(Number(result)).toString());
  });

  test("formats negative days as empty string", () => {
    const result = formatNDays(mockT, -5);
    expect(result).toBe("");
  });
});

describe("isInTimeSpan", () => {
  const start = new Date("2024-01-10T10:00:00.000Z");
  const end = new Date("2024-01-12T10:00:00.000Z");
  const timeSpan = {
    startDatetime: start.toISOString(),
    endDatetime: end.toISOString(),
  };

  test("accepts days inside the timespan and rejects days outside it", () => {
    expect(isInTimeSpan(new Date("2024-01-10T12:00:00.000Z"), timeSpan)).toBe(true);
    expect(isInTimeSpan(new Date("2024-01-11T12:00:00.000Z"), timeSpan)).toBe(true);
    expect(isInTimeSpan(new Date("2024-01-09T12:00:00.000Z"), timeSpan)).toBe(false);
    expect(isInTimeSpan(new Date("2024-01-13T12:00:00.000Z"), timeSpan)).toBe(false);
  });

  test("returns false for incomplete timespans", () => {
    expect(
      isInTimeSpan(new Date(), { startDatetime: null, endDatetime: null } as unknown as NonNullable<
        ReservationUnitNode["reservableTimeSpans"]
      >[0])
    ).toBe(false);
  });
});

describe("getReservationUnitAccessPeriods", () => {
  test("builds end dates from the next period begin dates", () => {
    const periodList = getReservationUnitAccessPeriods([
      {
        pk: 1,
        accessType: "open" as unknown as AccessType,
        beginDate: "2024-01-01",
      },
      {
        pk: 2,
        accessType: "restricted" as unknown as AccessType,
        beginDate: "2024-01-10",
      },
      {
        pk: 3,
        accessType: "closed" as unknown as AccessType,
        beginDate: "invalid-date",
      },
    ]);

    expect(
      periodList.map(({ accessType, pk, beginDate, endDate }) => ({
        accessType,
        pk,
        beginDate: formatApiDateUnsafe(beginDate),
        endDate: endDate ? formatApiDateUnsafe(endDate) : null,
      }))
    ).toEqual([
      {
        accessType: "open",
        pk: 1,
        beginDate: "2024-01-01",
        endDate: "2024-01-09",
      },
      {
        accessType: "restricted",
        pk: 2,
        beginDate: "2024-01-10",
        endDate: null,
      },
    ]);
  });
});
