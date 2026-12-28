import { describe, expect, test } from "vitest";
import type { TFunction } from "next-i18next/pages";
import { getTranslatedTooltipTex } from "./utils";

const t = ((key: string) => key) as TFunction;

describe("getTranslatedTooltipTex", () => {
  test.for([
    "reservationPendingInstructionsFi",
    "reservationConfirmedInstructionsFi",
    "reservationCancelledInstructionsFi",
  ])("gives the %s field its own tooltip", (fieldName) => {
    expect(getTranslatedTooltipTex(t, fieldName)).toBe(`reservationUnitEditor:tooltip.${fieldName}`);
  });
});
