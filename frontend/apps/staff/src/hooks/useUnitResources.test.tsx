import React from "react";
import { MockedProvider } from "@apollo/client/testing";
import { renderHook, waitFor } from "@testing-library/react";
import { GraphQLError } from "graphql";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { MockedResponse } from "@apollo/client/testing";
import { RELATED_RESERVATION_STATES } from "ui/src/modules/const";
import { createNodeId } from "ui/src/modules/helpers";
import { ReservationUnitsByUnitDocument } from "@gql/gql-types";
import { useUnitResources } from "./useUnitResources";

const mockErrorToast = vi.fn();
vi.mock("ui/src/components/toast", () => ({
  errorToast: (...args: unknown[]) => mockErrorToast(...args),
}));

const UNIT_PK = 1;

function createErrorMock(): MockedResponse {
  return {
    request: {
      query: ReservationUnitsByUnitDocument,
      variables: {
        id: createNodeId("UnitNode", UNIT_PK),
        pk: UNIT_PK,
        beginDate: "2024-01-01",
        endDate: "2024-01-01",
        state: RELATED_RESERVATION_STATES,
      },
    },
    result: { errors: [new GraphQLError("Error")] },
  };
}

function useResourcesOfTestDay() {
  return useUnitResources({ begin: new Date(2024, 0, 1), unitPk: UNIT_PK, reservationUnitOptions: [] });
}

beforeEach(() => {
  mockErrorToast.mockReset();
});

describe("useUnitResources", () => {
  it("shows an error toast when the query fails", async () => {
    renderHook(() => useResourcesOfTestDay(), {
      wrapper: ({ children }) => <MockedProvider mocks={[createErrorMock()]}>{children}</MockedProvider>,
    });

    await waitFor(() => expect(mockErrorToast).toHaveBeenCalledWith({ text: "errors:errorFetchingData" }));
  });
});
