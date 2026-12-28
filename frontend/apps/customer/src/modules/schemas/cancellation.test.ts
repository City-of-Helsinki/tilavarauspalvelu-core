import { describe, expect, test } from "vitest";
import { ReservationCancelReasonChoice } from "@gql/gql-types";
import { CancelFormSchema } from "./cancellation";

describe("CancelFormSchema", () => {
  test("accepts a cancel reason", () => {
    const result = CancelFormSchema.safeParse({ reason: ReservationCancelReasonChoice.ChangeOfPlans });
    expect(result.success).toBe(true);
  });

  test("rejects a missing reason with the required error", () => {
    const result = CancelFormSchema.safeParse({});
    expect(result.success).toBe(false);
    expect(result.error?.issues[0]?.message).toBe("forms:Required");
  });
});
