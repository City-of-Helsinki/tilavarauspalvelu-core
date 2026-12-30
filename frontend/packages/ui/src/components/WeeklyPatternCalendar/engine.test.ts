import { describe, expect, test } from "vitest";
import { Weekday } from "../../../gql/gql-types";
import {
  assertValidStep,
  cellExtent,
  changedRuns,
  gridToPattern,
  groupAvailability,
  createIsEditable,
  isRangeOpen,
  mergeRanges,
  paintModeFor,
  paintRange,
  patternToGrid,
  resolveVisibleHours,
  isShallowEqual,
} from "./engine";
import type { WeeklyPatternValue } from "./types";

type Data = { priority: string };
const primary: Data = { priority: "primary" };
const secondary: Data = { priority: "secondary" };

describe("isShallowEqual", () => {
  test("compares contents, not references", () => {
    expect(isShallowEqual({ priority: "a" }, { priority: "a" })).toBe(true);
    expect(isShallowEqual({ priority: "a" }, { priority: "b" })).toBe(false);
    expect(isShallowEqual({ a: 1 }, { a: 1, b: 2 })).toBe(false);
    expect(isShallowEqual({ a: undefined }, { b: undefined })).toBe(false);
  });
});

describe("assertValidStep", () => {
  test.each([5, 15, 30, 60, 120, 180])("accepts %i", (step) => {
    expect(() => assertValidStep(step)).not.toThrow();
  });
  test.each([0, -15, 7, 90, 45.5])("rejects %f", (step) => {
    expect(() => assertValidStep(step)).toThrow(RangeError);
  });
});

describe("mergeRanges / isRangeOpen", () => {
  test("merges overlapping and adjacent ranges and drops empty ones", () => {
    expect(
      mergeRanges([
        { beginMinutes: 600, endMinutes: 660 },
        { beginMinutes: 660, endMinutes: 720 },
        { beginMinutes: 900, endMinutes: 900 },
      ])
    ).toEqual([{ beginMinutes: 600, endMinutes: 720 }]);
  });
  test("a span is open only when fully inside one range", () => {
    const rangeList = [{ beginMinutes: 600, endMinutes: 720 }];
    expect(isRangeOpen(rangeList, 600, 615)).toBe(true);
    expect(isRangeOpen(rangeList, 705, 735)).toBe(false);
  });
});

describe("patternToGrid / gridToPattern", () => {
  const value: WeeklyPatternValue<Data> = [
    { weekday: Weekday.Monday, beginMinutes: 600, endMinutes: 660, data: primary },
    { weekday: Weekday.Monday, beginMinutes: 660, endMinutes: 720, data: { priority: "primary" } },
    { weekday: Weekday.Monday, beginMinutes: 720, endMinutes: 780, data: secondary },
  ];

  test("adjacent spans with equal data in different objects merge back into one span", () => {
    const grid = patternToGrid(value, 15);
    expect(gridToPattern(grid, 15, isShallowEqual)).toEqual([
      { weekday: Weekday.Monday, beginMinutes: 600, endMinutes: 720, data: primary },
      { weekday: Weekday.Monday, beginMinutes: 720, endMinutes: 780, data: secondary },
    ]);
  });

  test("with reference equality the same input stays split", () => {
    const grid = patternToGrid(value, 15);
    expect(gridToPattern(grid, 15, Object.is)).toHaveLength(3);
  });

  test("a span reaching the end of the day round-trips", () => {
    const end: WeeklyPatternValue<Data> = [
      { weekday: Weekday.Sunday, beginMinutes: 1380, endMinutes: 1440, data: primary },
    ];
    expect(gridToPattern(patternToGrid(end, 60), 60, isShallowEqual)).toEqual(end);
  });
});

describe("paintModeFor", () => {
  test("open cell: paint, or erase when it already holds the brush", () => {
    expect(paintModeFor(undefined, primary, { isOpen: true, isDataEqual: isShallowEqual })).toEqual({
      kind: "paint",
      data: primary,
    });
    expect(paintModeFor(secondary, primary, { isOpen: true, isDataEqual: isShallowEqual })).toEqual({
      kind: "paint",
      data: primary,
    });
    expect(paintModeFor({ priority: "primary" }, primary, { isOpen: true, isDataEqual: isShallowEqual })).toEqual({
      kind: "erase",
    });
  });
  test("no brush means nothing can be painted", () => {
    expect(paintModeFor(undefined, undefined, { isOpen: true, isDataEqual: isShallowEqual })).toBeNull();
  });
  test("closed cell can only be erased, even without a brush", () => {
    expect(paintModeFor(undefined, primary, { isOpen: false, isDataEqual: isShallowEqual })).toBeNull();
    expect(paintModeFor(secondary, primary, { isOpen: false, isDataEqual: isShallowEqual })).toEqual({ kind: "erase" });
    expect(paintModeFor(secondary, undefined, { isOpen: false, isDataEqual: isShallowEqual })).toEqual({
      kind: "erase",
    });
  });
});

describe("paintRange", () => {
  const empty = patternToGrid<Data>([], 60);
  const isOpen = (index: number) => index >= 8 && index < 12;

  test("paints only editable cells, in either drag direction", () => {
    const mode = { kind: "paint", data: primary } as const;
    const grid = paintRange(empty, Weekday.Monday, 13, 7, mode, createIsEditable(mode, isOpen), isShallowEqual);
    expect(grid[Weekday.Monday].map((cell) => cell !== undefined).indexOf(true)).toBe(8);
    expect(grid[Weekday.Monday].filter((cell) => cell !== undefined)).toHaveLength(4);
  });

  test("erase works on closed cells", () => {
    const painted = patternToGrid<Data>(
      [{ weekday: Weekday.Monday, beginMinutes: 300, endMinutes: 420, data: primary }],
      60
    );
    const mode = { kind: "erase" } as const;
    const grid = paintRange(painted, Weekday.Monday, 5, 6, mode, createIsEditable(mode, isOpen), isShallowEqual);
    expect(grid[Weekday.Monday].filter((cell) => cell !== undefined)).toHaveLength(0);
  });

  test("returns the same grid when nothing changes, even for equal but distinct data objects", () => {
    const painted = patternToGrid<Data>(
      [{ weekday: Weekday.Monday, beginMinutes: 480, endMinutes: 540, data: primary }],
      60
    );
    const mode = { kind: "paint", data: { priority: "primary" } } as const;
    expect(paintRange(painted, Weekday.Monday, 8, 8, mode, createIsEditable(mode, isOpen), isShallowEqual)).toBe(
      painted
    );
  });
});

describe("changedRuns", () => {
  test("splits the span at cells that were not editable or already held the data", () => {
    const before = patternToGrid<Data>(
      [{ weekday: Weekday.Monday, beginMinutes: 600, endMinutes: 660, data: primary }],
      60
    );
    const mode = { kind: "paint", data: primary } as const;
    const editable = createIsEditable(mode, (index) => index !== 9);
    const after = paintRange(before, Weekday.Monday, 8, 12, mode, editable, isShallowEqual);
    expect(changedRuns(before[Weekday.Monday], after[Weekday.Monday], 8, 12)).toEqual([
      { first: 8, last: 8 },
      { first: 11, last: 12 },
    ]);
  });

  test("returns no runs when nothing changed", () => {
    const grid = patternToGrid<Data>([], 60);
    expect(changedRuns(grid[Weekday.Monday], grid[Weekday.Monday], 0, 23)).toEqual([]);
  });
});

describe("resolveVisibleHours", () => {
  const byDay = groupAvailability([
    { weekday: Weekday.Monday, beginMinutes: 600, endMinutes: 1200 },
    { weekday: Weekday.Tuesday, beginMinutes: 540, endMinutes: 1080 },
  ]);

  test("derives the extent from availability, snapped outward", () => {
    expect(resolveVisibleHours(undefined, byDay, [], 60)).toEqual({ beginMinutes: 540, endMinutes: 1200 });
    expect(
      resolveVisibleHours(
        undefined,
        groupAvailability([{ weekday: Weekday.Monday, beginMinutes: 510, endMinutes: 1000 }]),
        [],
        60
      )
    ).toEqual({ beginMinutes: 480, endMinutes: 1020 });
  });

  test("an override replaces the derived extent", () => {
    expect(resolveVisibleHours({ beginMinutes: 420, endMinutes: 1440 }, byDay, [], 15)).toEqual({
      beginMinutes: 420,
      endMinutes: 1440,
    });
  });

  test("painted spans outside the extent still extend it", () => {
    expect(
      resolveVisibleHours({ beginMinutes: 420, endMinutes: 1440 }, byDay, [{ beginMinutes: 300, endMinutes: 360 }], 60)
    ).toEqual({ beginMinutes: 300, endMinutes: 1440 });
  });

  test("returns null when there is nothing to show", () => {
    expect(resolveVisibleHours(undefined, groupAvailability([]), [], 15)).toBeNull();
  });
});

describe("cellExtent", () => {
  const cellList = [undefined, primary, primary, secondary, undefined, primary];

  test("a run stops where the data changes", () => {
    const isSameAsPrimary = (cell: Data | undefined) => cell !== undefined && isShallowEqual(cell, primary);
    expect(cellExtent(cellList, 2, isSameAsPrimary)).toEqual({ first: 1, last: 2 });
  });

  test("a block runs over touching cells of any data, and stops at a gap", () => {
    const isPainted = (cell: Data | undefined) => cell !== undefined;
    expect(cellExtent(cellList, 1, isPainted)).toEqual({ first: 1, last: 3 });
    expect(cellExtent(cellList, 5, isPainted)).toEqual({ first: 5, last: 5 });
  });
});
