import { describe, expect, test } from "vitest";
import type { TFunction } from "next-i18next/pages";
import { translateReserveeFormError } from "./utils";

// Returns the key, the same as the test setup does for useTranslation
const t = ((key: string) => key) as TFunction;

describe("translateReserveeFormError", () => {
  // Zod gives the integer check the type "invalid_type", the same as a missing value
  test("translates the integer error of the number of persons", () => {
    expect(translateReserveeFormError(t, "label", { type: "invalid_type", message: "integer" })).toBe(
      "forms:integerNumPersons"
    );
  });

  test("translates a missing value as required", () => {
    expect(translateReserveeFormError(t, "label", { type: "invalid_type", message: "Invalid input" })).toBe(
      "forms:Required"
    );
  });
});
