import { renderHook } from "@testing-library/react";
import { describe, expect, test } from "vitest";
import { ReservationTypeChoice, Weekday } from "@gql/gql-types";
import { useMultipleReservation } from "./useMultipleReservation";

describe("useMultipleReservation", () => {
  test("gives each reservation the before and after buffers of the reservation unit", () => {
    const { result } = renderHook(() =>
      useMultipleReservation({
        values: {
          startingDate: "4.1.2027",
          endingDate: "10.1.2027",
          startTime: "10:00",
          endTime: "11:00",
          repeatPattern: "weekly",
          repeatOnDays: [Weekday.Monday],
          type: ReservationTypeChoice.Staff,
          enableBufferTimeBefore: true,
          enableBufferTimeAfter: true,
        },
        reservationUnit: { bufferTimeBefore: 900, bufferTimeAfter: 1800 },
      })
    );

    expect(result.current).toHaveLength(1);
    expect(result.current[0]?.buffers).toEqual({ before: 900, after: 1800 });
  });
});
