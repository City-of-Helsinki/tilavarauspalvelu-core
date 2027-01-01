import React from "react";
import { MockedProvider } from "@apollo/client/testing";
import { renderHook, waitFor } from "@testing-library/react";
import { GraphQLError } from "graphql";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { MockedResponse } from "@apollo/client/testing";
import { RELATED_RESERVATION_STATES } from "ui/src/modules/const";
import { createNodeId } from "ui/src/modules/helpers";
import { ReservationsByReservationUnitDocument, ReservationTypeChoice } from "@gql/gql-types";
import { useCheckCollisions } from "./useCheckCollisions";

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
        endDate: "2024-01-02",
        state: RELATED_RESERVATION_STATES,
      },
    },
    result: { errors: [new GraphQLError("Error")] },
  };
}

function useCollisionsOfTestTime() {
  return useCheckCollisions({
    reservationUnitPk: RESERVATION_UNIT_PK,
    start: new Date(2024, 0, 1, 10),
    end: new Date(2024, 0, 2, 12),
    buffers: { before: 0, after: 0 },
    reservationType: ReservationTypeChoice.Normal,
  });
}

beforeEach(() => {
  mockErrorToast.mockReset();
});

describe("useCheckCollisions", () => {
  it("shows an error toast when the query fails", async () => {
    renderHook(() => useCollisionsOfTestTime(), {
      wrapper: ({ children }) => <MockedProvider mocks={[createErrorMock()]}>{children}</MockedProvider>,
    });

    await waitFor(() => expect(mockErrorToast).toHaveBeenCalledWith({ text: "errors:errorFetchingData" }));
  });
});
