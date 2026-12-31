import { ApolloError } from "@apollo/client";
import { describe, expect, test } from "vitest";
import type { TFunction } from "next-i18next/pages";
import { withTimeZone } from "ui/src/modules/date-utils/__test__/mocks";
import { getReservationSeriesErrorMessage } from "./reservationSeriesError";

const t = ((key: string, options: Record<string, unknown>) =>
  `${key} ${JSON.stringify(options)}`) as unknown as TFunction;

function createSeriesError(extensions: Record<string, unknown>): ApolloError {
  return new ApolloError({
    graphQLErrors: [{ message: "Not all reservations can be made.", extensions }],
  });
}

describe("getReservationSeriesErrorMessage", () => {
  test("gives the days that are not reservable", () => {
    const error = createSeriesError({
      code: "RESERVATION_SERIES_NOT_OPEN",
      not_reservable: [
        { begin: "2026-03-29T04:00:00+03:00", end: "2026-03-29T04:30:00+03:00" },
        { begin: "2027-03-28T04:00:00+03:00", end: "2027-03-28T04:30:00+03:00" },
      ],
    });

    expect(getReservationSeriesErrorMessage(t, error)).toBe(
      'myUnits:ReservationSeriesForm.notReservableError {"dates":"su 29.3.2026, su 28.3.2027"}'
    );
  });

  test("gives the day in Helsinki when the browser is in another zone", () => {
    const error = createSeriesError({
      code: "RESERVATION_SERIES_NOT_OPEN",
      not_reservable: [{ begin: "2026-03-29T04:00:00+03:00", end: "2026-03-29T04:30:00+03:00" }],
    });

    withTimeZone("America/New_York", () => {
      expect(getReservationSeriesErrorMessage(t, error)).toBe(
        'myUnits:ReservationSeriesForm.notReservableError {"dates":"su 29.3.2026"}'
      );
    });
  });

  test("gives the number of overlapping reservations", () => {
    const error = createSeriesError({
      code: "RESERVATION_SERIES_OVERLAPS",
      overlapping: [
        { begin: "2026-03-02T10:00:00+02:00", end: "2026-03-02T11:00:00+02:00" },
        { begin: "2026-03-09T10:00:00+02:00", end: "2026-03-09T11:00:00+02:00" },
      ],
    });

    expect(getReservationSeriesErrorMessage(t, error)).toBe(
      'myUnits:ReservationSeriesForm.newOverlapError {"count":2}'
    );
  });

  test("gives nothing for an error that is not about some of the reservations", () => {
    const error = createSeriesError({ code: "MUTATION_VALIDATION_ERROR" });

    expect(getReservationSeriesErrorMessage(t, error)).toBeNull();
    expect(getReservationSeriesErrorMessage(t, new Error("Mutation failed"))).toBeNull();
  });
});
