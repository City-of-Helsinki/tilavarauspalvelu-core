import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { vi, expect, afterEach, afterAll, beforeAll } from "vitest";
import type { Mock } from "vitest";

beforeAll(() => {
  // react-testing-library calls jest timer functions directly when fake timers are on.
  vi.stubGlobal("jest", {
    advanceTimersByTime: vi.advanceTimersByTime.bind(vi),
  });
});
afterAll(() => {
  vi.unstubAllGlobals();
});

// react-testing-library does not clean up by itself without vitest globals.
afterEach(() => {
  cleanup();
});

vi.mock("next-i18next/pages", async (importOriginal) => {
  return {
    ...(await importOriginal()),
    useTranslation: () => {
      return {
        t: (str: string, args: unknown) => `${str}${args ? " " + JSON.stringify(args) : ""}`,
        i18n: {
          changeLanguage: () => new Promise(() => {}),
          language: "fi",
          exists: (str: string) => {
            return !/failExistsOnPurpose/i.test(str);
          },
        },
      };
    },
    Trans: ({ i18nKey, values }: { i18nKey: string; values?: unknown }) =>
      `${i18nKey}${values ? " " + JSON.stringify(values) : ""}`,
  };
});

expect.extend({
  // Checks that the nth router call saved these search params with no scroll and a shallow update.
  searchParamCall(received: Mock, params: URLSearchParams, nth = 0) {
    if (received.mock.calls.length < nth + 1) {
      return {
        pass: false,
        message: () => `Expected at least ${nth + 1} calls, but received ${received.mock.calls.length}`,
      };
    }
    const [one, two, three] = received.mock.calls[nth] ?? [];
    const prefix = nth !== 0 ? `${nth}th ` : "";
    if (one == null) {
      return {
        pass: this.isNot && one == null && two == null && three == null,
        message: () => `${prefix}mock was not called with any parameters`,
      };
    }
    return {
      pass:
        three != null &&
        one?.query === params.toString() &&
        two === undefined &&
        three?.scroll === false &&
        three?.shallow === true,
      message: () => `Expected ${prefix}mock call ${params.toString()} to ${this.isNot ? " not" : ""}be ${one.query}`,
    };
  },
});
