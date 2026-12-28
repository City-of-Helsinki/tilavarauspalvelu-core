import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterAll, beforeAll, vi, afterEach, expect } from "vitest";
// vitest-axe only exports the matchers as a namespace
// oxlint-disable-next-line import/no-namespace
import * as axeMatchers from "vitest-axe/matchers";

expect.extend(axeMatchers);

beforeAll(() => {
  // react-testing-library calls jest timer functions when fake timers are on, so map them to vi.
  vi.stubGlobal("jest", {
    advanceTimersByTime: vi.advanceTimersByTime.bind(vi),
  });
});

afterAll(() => {
  vi.unstubAllGlobals();
});

// Without vitest globals, react-testing-library does not clean up by itself.
afterEach(() => {
  cleanup();
});

vi.mock("next-i18next/pages", () => ({
  useTranslation: () => {
    return {
      t: (str: string) => str,
      i18n: {
        changeLanguage: () => new Promise(() => {}),
        language: "fi",
        exists: (str: string) => {
          if (/failExistsOnPurpose/i.test(str)) {
            return false;
          }
          return true;
        },
      },
    };
  },
  initReactI18next: {
    type: "3rdParty",
    init: () => {},
  },
}));
