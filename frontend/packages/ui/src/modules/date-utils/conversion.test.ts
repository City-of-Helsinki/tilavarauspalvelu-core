import { afterEach, beforeEach, describe, expect, it, test, vi } from "vitest";
import { withTimeZone } from "./__test__/mocks";
import {
  parseApiDate,
  parseApiDateAsHelsinkiEndOfDay,
  parseApiDateAsHelsinkiStartOfDay,
  parseUIDate,
  parseUIDateUnsafe,
  dateForInput,
  timeForInput,
  parseStringTimeStruct,
  isValidDate,
  dateToMinutes,
  minutesToHoursString,
  timeToMinutes,
  setMondayFirst,
  setSundayFirst,
} from "./conversion";

describe("conversion", () => {
  describe("fromApiDate", () => {
    it("parses valid API date string", () => {
      const result = parseApiDate("2023-12-25");
      expect(result).toBeInstanceOf(Date);
      expect(result?.getFullYear()).toBe(2023);
      expect(result?.getMonth()).toBe(11); // December is month 11
      expect(result?.getDate()).toBe(25);
    });

    it("handles empty string", () => {
      expect(parseApiDate("")).toBeNull();
    });

    it("handles invalid date string", () => {
      expect(parseApiDate("invalid-date")).toBeNull();
    });

    it("handles malformed date string", () => {
      expect(parseApiDate("2023-13-45")).toBeNull();
    });

    it("parses ISO datetime strings", () => {
      const result = parseApiDate("2026-03-12T10:30:00Z");
      expect(result).toBeInstanceOf(Date);
      expect(result?.toISOString()).toBe("2026-03-12T10:30:00.000Z");
    });

    it("interprets date-only strings as local midnight", () => {
      const result = parseApiDate("2026-01-15");
      expect(result).toEqual(new Date(2026, 0, 15));
    });

    // The test scripts force Helsinki. There, Helsinki midnight and local midnight are the same instant.
    // Use a zone west of Helsinki, so that a return to Helsinki midnight fails this test.
    it("interprets date-only strings as local midnight outside Helsinki", () => {
      withTimeZone("America/New_York", () => {
        expect(parseApiDate("2026-01-15")?.toISOString()).toBe("2026-01-15T05:00:00.000Z");
      });
    });
  });

  describe("parseApiDateAsHelsinkiStartOfDay", () => {
    it("returns Helsinki midnight in summer time", () => {
      expect(parseApiDateAsHelsinkiStartOfDay("2026-05-31")?.toISOString()).toBe("2026-05-30T21:00:00.000Z");
    });

    it("returns Helsinki midnight in winter time", () => {
      expect(parseApiDateAsHelsinkiStartOfDay("2026-01-15")?.toISOString()).toBe("2026-01-14T22:00:00.000Z");
    });

    // The test scripts force Helsinki. Use zones west and east of Helsinki, so that local midnight fails this test.
    test.each(["Europe/London", "Asia/Tokyo"])("returns Helsinki midnight in %s", (timeZone) => {
      withTimeZone(timeZone, () => {
        expect(parseApiDateAsHelsinkiStartOfDay("2026-05-31")?.toISOString()).toBe("2026-05-30T21:00:00.000Z");
      });
    });

    test.each(["", "invalid-date", "2023-13-45", "2023-02-30", "2026-03-12T10:30:00Z"])(
      "returns null for %j",
      (date) => {
        expect(parseApiDateAsHelsinkiStartOfDay(date)).toBeNull();
      }
    );
  });

  describe("parseApiDateAsHelsinkiEndOfDay", () => {
    it("returns the last moment of the day in Helsinki", () => {
      expect(parseApiDateAsHelsinkiEndOfDay("2026-05-31")?.toISOString()).toBe("2026-05-31T20:59:59.999Z");
    });

    // The test scripts force Helsinki. Use zones west and east of Helsinki, so that local end of day fails this test.
    test.each(["Europe/London", "Asia/Tokyo"])("returns the last moment of the day in Helsinki in %s", (timeZone) => {
      withTimeZone(timeZone, () => {
        expect(parseApiDateAsHelsinkiEndOfDay("2026-05-31")?.toISOString()).toBe("2026-05-31T20:59:59.999Z");
      });
    });

    test.each(["", "invalid-date", "2023-13-45", "2023-02-30", "2026-03-12T10:30:00Z"])(
      "returns null for %j",
      (date) => {
        expect(parseApiDateAsHelsinkiEndOfDay(date)).toBeNull();
      }
    );
  });

  describe("fromUIDate", () => {
    it("parses valid UI date string", () => {
      const result = parseUIDate("25.12.2023");
      expect(result).toBeInstanceOf(Date);
      expect(result?.getFullYear()).toBe(2023);
      expect(result?.getMonth()).toBe(11);
      expect(result?.getDate()).toBe(25);
    });

    it("handles empty string", () => {
      expect(parseUIDate("")).toBeNull();
    });

    it("handles invalid date string", () => {
      expect(parseUIDate("invalid-date")).toBeNull();
    });

    it("handles malformed date string", () => {
      expect(parseUIDate("45.13.2023")).toBeNull();
    });
  });

  describe("fromUIDateUnsafe", () => {
    it("parses valid UI date string", () => {
      const result = parseUIDateUnsafe("25.12.2023");
      expect(result).toBeInstanceOf(Date);
      expect(result.getFullYear()).toBe(2023);
    });

    it("throws on invalid date", () => {
      expect(() => parseUIDateUnsafe("invalid")).toThrow("Invalid date:");
    });
  });

  describe("dateForInput", () => {
    it("handles Date object", () => {
      const date = new Date("2023-12-25T15:30:00");
      expect(dateForInput(date)).toBe("25.12.2023");
    });

    it("handles API date string", () => {
      expect(dateForInput("2023-12-25")).toBe("25.12.2023");
    });

    it("handles UI date string", () => {
      expect(dateForInput("25.12.2023")).toBe("25.12.2023");
    });

    it("falls back to current date on invalid input", () => {
      const result = dateForInput("invalid");
      expect(result).toMatch(/^\d{1,2}\.\d{1,2}\.\d{4}$/);
    });
  });

  describe("parseStringTimeStruct", () => {
    it("parses valid time string with double digits", () => {
      const result = parseStringTimeStruct("15:30");

      expect(result).toEqual({
        hours: 15,
        minutes: 30,
        seconds: 0,
      });
    });

    it("parses valid time string with single digit hours", () => {
      const result = parseStringTimeStruct("9:30");

      expect(result).toEqual({
        hours: 9,
        minutes: 30,
        seconds: 0,
      });
    });

    it("parses valid time string with single digit minutes", () => {
      const result = parseStringTimeStruct("15:05");

      expect(result).toEqual({
        hours: 15,
        minutes: 5,
        seconds: 0,
      });
    });

    it("parses valid time string with single digits for both", () => {
      const result = parseStringTimeStruct("9:05");

      expect(result).toEqual({
        hours: 9,
        minutes: 5,
        seconds: 0,
      });
    });

    it("handles midnight", () => {
      const result = parseStringTimeStruct("00:00");

      expect(result).toEqual({
        hours: 0,
        minutes: 0,
        seconds: 0,
      });
    });

    it("handles end of day", () => {
      const result = parseStringTimeStruct("23:59");

      expect(result).toEqual({
        hours: 23,
        minutes: 59,
        seconds: 0,
      });
    });

    it("returns null for empty string", () => {
      const result = parseStringTimeStruct("");
      expect(result).toBeNull();
    });

    it("returns null for string without colon", () => {
      const result = parseStringTimeStruct("1530");
      expect(result).toBeNull();
    });

    it("returns null for string with only hours", () => {
      const result = parseStringTimeStruct("15:");
      expect(result).toBeNull();
    });

    it("returns null for string with only minutes", () => {
      const result = parseStringTimeStruct(":30");
      expect(result).toBeNull();
    });

    it("returns null for hours out of range (too high)", () => {
      const result = parseStringTimeStruct("25:30");
      expect(result).toBeNull();
    });

    it("returns null for hours out of range (negative)", () => {
      const result = parseStringTimeStruct("-1:30");
      expect(result).toBeNull();
    });

    it("returns null for minutes out of range (too high)", () => {
      const result = parseStringTimeStruct("15:60");
      expect(result).toBeNull();
    });

    it("returns null for minutes out of range (negative)", () => {
      const result = parseStringTimeStruct("15:-1");
      expect(result).toBeNull();
    });

    it("returns null for non-numeric hours", () => {
      const result = parseStringTimeStruct("abc:30");
      expect(result).toBeNull();
    });

    it("returns null for non-numeric minutes", () => {
      const result = parseStringTimeStruct("15:abc");
      expect(result).toBeNull();
    });

    it("returns null for decimal hours", () => {
      const result = parseStringTimeStruct("1.5:30");
      expect(result).toBeNull();
    });

    it("returns null for completely invalid format", () => {
      const result = parseStringTimeStruct("invalid");
      expect(result).toBeNull();
    });

    it("ignores extra parts with multiple colons", () => {
      const result = parseStringTimeStruct("15:30:45");
      expect(result).toEqual({
        hours: 15,
        minutes: 30,
        seconds: 0,
      });
    });

    it("handles edge case: hour 24 should be invalid", () => {
      const result = parseStringTimeStruct("24:00");
      expect(result).toBeNull();
    });

    it("handles leading zeros correctly", () => {
      const result = parseStringTimeStruct("08:09");

      expect(result).toEqual({
        hours: 8,
        minutes: 9,
        seconds: 0,
      });
    });
  });

  describe("timeForInput", () => {
    beforeEach(() => {
      vi.useFakeTimers({ now: new Date(2023, 11, 25, 8, 15) });
    });
    afterEach(() => {
      vi.useRealTimers();
    });

    it("handles Date object", () => {
      const result = timeForInput(new Date(2023, 11, 25, 15, 30));
      expect(result).toBe("15:30");
    });

    it("handles valid time string", () => {
      const result = timeForInput("15:30");
      expect(result).toBe("15:30");
    });

    it("pads single digit hours", () => {
      const result = timeForInput("9:30");
      expect(result).toBe("09:30");
    });

    it("drops the seconds of an API time", () => {
      const result = timeForInput("15:30:00");
      expect(result).toBe("15:30");
    });

    it("handles ISO string", () => {
      const result = timeForInput("2023-12-25T13:30:00.000Z");
      expect(result).toBe("15:30");
    });

    it("falls back to current time on invalid input", () => {
      const result = timeForInput("invalid");
      expect(result).toBe("08:15");
    });

    it("falls back to current time on an invalid time", () => {
      const result = timeForInput("25:30");
      expect(result).toBe("08:15");
    });
  });

  describe("isValidDate", () => {
    it("accepts valid recent date", () => {
      const date = new Date("2023-12-25");
      expect(isValidDate(date)).toBe(true);
    });

    it("rejects very old dates", () => {
      const oldDate = new Date("999-12-31");
      expect(isValidDate(oldDate)).toBe(false);
    });

    it("rejects invalid dates", () => {
      const invalidDate = new Date("invalid");
      expect(isValidDate(invalidDate)).toBe(false);
    });

    it("rejects null dates", () => {
      expect(isValidDate(null as unknown as Date)).toBe(false);
    });

    it("accepts year 1000", () => {
      const date = new Date("1000-01-02");
      expect(isValidDate(date)).toBe(true);
    });
  });

  describe("dateToMinutes", () => {
    it("converts date to minutes", () => {
      const date = new Date("2023-12-25T15:30:00");
      expect(dateToMinutes(date)).toBe(15 * 60 + 30); // 930 minutes
    });

    it("handles midnight", () => {
      const date = new Date("2023-12-25T00:00:00");
      expect(dateToMinutes(date)).toBe(0);
    });

    it("handles late evening", () => {
      const date = new Date("2023-12-25T23:59:00");
      expect(dateToMinutes(date)).toBe(23 * 60 + 59); // 1439 minutes
    });
  });

  describe("minutesToHoursString", () => {
    test("should return 0:00 when given 0 when trailingMinutes is true", () => {
      expect(minutesToHoursString(0, { trailingMinutes: true })).toBe("0:00");
    });

    test("should return 0 when given 0 when trailingMinutes is false", () => {
      expect(minutesToHoursString(0, { trailingMinutes: false })).toBe("0");
    });

    it("converts minutes to hours string", () => {
      expect(minutesToHoursString(930)).toBe("15:30");
    });

    it("handles whole hours without trailing minutes", () => {
      expect(minutesToHoursString(900)).toBe("15"); // 15 * 60 = 900
    });

    it("shows trailing minutes when requested", () => {
      expect(minutesToHoursString(900, { trailingMinutes: true })).toBe("15:00");
    });

    it("always shows minutes when non-zero", () => {
      expect(minutesToHoursString(930)).toBe("15:30");
      expect(minutesToHoursString(930, { trailingMinutes: true })).toBe("15:30");
    });

    it("pads single digit minutes", () => {
      expect(minutesToHoursString(905)).toBe("15:05");
    });
  });

  describe("timeToMinutes", () => {
    it("converts time string to minutes", () => {
      expect(timeToMinutes("15:30")).toBe(930);
    });

    it("handles midnight", () => {
      expect(timeToMinutes("00:00")).toBe(0);
    });

    it("handles single digit hours", () => {
      expect(timeToMinutes("9:30")).toBe(570);
    });

    it("handles invalid time strings", () => {
      expect(timeToMinutes("invalid")).toBe(0);
      expect(timeToMinutes("")).toBe(0);
      expect(timeToMinutes("25:00")).toBe(25 * 60); // Function doesn't validate, just calculates
    });

    it("handles malformed strings", () => {
      expect(timeToMinutes("abc:def")).toBe(0);
    });
  });

  describe("Start of week conversions", () => {
    it("handles input 0 correctly to Monday first", () => {
      expect(setMondayFirst(0)).toBe(6);
    });
    it("handles input 0 correctly to Sunday first", () => {
      expect(setSundayFirst(0)).toBe(1);
    });

    it("handles input 0 correctly to Monday first", () => {
      expect(setMondayFirst(3)).toBe(2);
    });
    it("handles input 3 correctly to Sunday first", () => {
      expect(setSundayFirst(3)).toBe(4);
    });

    it("handles input 6 correctly to Monday first", () => {
      expect(setMondayFirst(6)).toBe(5);
    });
    it("handles input 6 correctly to Sunday first", () => {
      expect(setSundayFirst(6)).toBe(0);
    });
  });
});
