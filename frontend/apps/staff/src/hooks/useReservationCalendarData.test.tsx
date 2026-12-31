import React from "react";
import { MockedProvider } from "@apollo/client/testing";
import { renderHook, waitFor } from "@testing-library/react";
import { GraphQLError } from "graphql";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { MockedResponse } from "@apollo/client/testing";
import { createNodeId } from "ui/src/modules/helpers";
import { ReservationsByReservationUnitDocument, ReservationStateChoice } from "@gql/gql-types";
import { useReservationCalendarData } from "./useReservationCalendarData";

const mockErrorToast = vi.fn();
vi.mock("ui/src/components/toast", () => ({
  errorToast: (...args: unknown[]) => mockErrorToast(...args),
}));

const RESERVATION_UNIT_PK = 1;

function createErrorMock(): MockedResponse {
  return {
    request: {
      query: ReservationsByReservationUnitDocument,
      variables: {
        id: createNodeId("ReservationUnitNode", RESERVATION_UNIT_PK),
        pk: RESERVATION_UNIT_PK,
        beginDate: "2024-01-01",
        endDate: "2024-01-07",
        state: [
          ReservationStateChoice.Confirmed,
          ReservationStateChoice.RequiresHandling,
          ReservationStateChoice.Denied,
          ReservationStateChoice.WaitingForPayment,
        ],
      },
    },
    result: { errors: [new GraphQLError("Error")] },
  };
}

function useCalendarDataOfTestWeek() {
  return useReservationCalendarData({
    begin: new Date(2024, 0, 1),
    end: new Date(2024, 0, 7),
    reservationUnitPk: RESERVATION_UNIT_PK,
    reservationPk: null,
  });
}

beforeEach(() => {
  mockErrorToast.mockReset();
});

describe("useReservationCalendarData", () => {
  it("shows an error toast when the query fails", async () => {
    renderHook(() => useCalendarDataOfTestWeek(), {
      wrapper: ({ children }) => <MockedProvider mocks={[createErrorMock()]}>{children}</MockedProvider>,
    });

    await waitFor(() => expect(mockErrorToast).toHaveBeenCalledWith({ text: "errors:errorFetchingData" }));
  });
});
