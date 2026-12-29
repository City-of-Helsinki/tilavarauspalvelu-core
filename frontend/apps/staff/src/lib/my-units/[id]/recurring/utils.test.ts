import { set } from "date-fns";
import { describe, test, expect } from "vitest";
import { isOverlapping } from "./utils";

describe("isOverlapping", () => {
  test("21:00 - 22:15 and 22:00 - 23:00 on the same day overlap", () => {
    const date = new Date(2024, 1, 1);
    const firstRange = {
      begin: set(date, { hours: 21, minutes: 0 }),
      end: set(date, { hours: 22, minutes: 15 }),
    };
    const secondRange = {
      begin: set(date, { hours: 22, minutes: 0 }),
      end: set(date, { hours: 23, minutes: 0 }),
    };
    expect(isOverlapping(firstRange, secondRange)).toBeTruthy();
    expect(isOverlapping(secondRange, firstRange)).toBeTruthy();
  });

  test("9:15 - 10:15 and 9:00 - 10:00 on the same day overlap", () => {
    const date = new Date(2024, 1, 1);
    const firstRange = {
      begin: set(date, { hours: 9, minutes: 15 }),
      end: set(date, { hours: 10, minutes: 15 }),
    };
    const secondRange = {
      begin: set(date, { hours: 10, minutes: 0 }),
      end: set(date, { hours: 11, minutes: 0 }),
    };
    expect(isOverlapping(firstRange, secondRange)).toBeTruthy();
    expect(isOverlapping(secondRange, firstRange)).toBeTruthy();
  });

  test("same range 9:00 - 10:00 on the same day overlap", () => {
    const date = new Date(2024, 1, 1);
    const firstRange = {
      begin: set(date, { hours: 9, minutes: 0 }),
      end: set(date, { hours: 10, minutes: 0 }),
    };
    expect(isOverlapping(firstRange, firstRange)).toBeTruthy();
  });

  test("two ranges on different days have no overlap", () => {
    const firstRange = { begin: new Date(2024, 1, 1), end: new Date(2024, 1, 2) };
    const secondRange = { begin: new Date(2024, 1, 3), end: new Date(2024, 1, 4) };
    expect(isOverlapping(firstRange, secondRange)).toBeFalsy();
    expect(isOverlapping(secondRange, firstRange)).toBeFalsy();
  });

  test("ranges 9:00 - 10:00 and 10:00 - 11:00 on the same day have no overlap", () => {
    const date = new Date(2024, 1, 1);
    const firstRange = {
      begin: set(date, { hours: 9, minutes: 0 }),
      end: set(date, { hours: 10, minutes: 0 }),
    };
    const secondRange = {
      begin: set(date, { hours: 10, minutes: 0 }),
      end: set(date, { hours: 11, minutes: 0 }),
    };
    expect(isOverlapping(firstRange, secondRange)).toBeFalsy();
    expect(isOverlapping(secondRange, firstRange)).toBeFalsy();
  });
});
