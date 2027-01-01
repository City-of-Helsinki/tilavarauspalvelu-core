import React from "react";
import { MockedProvider } from "@apollo/client/testing";
import { renderHook, waitFor } from "@testing-library/react";
import { GraphQLError } from "graphql";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { MockedResponse } from "@apollo/client/testing";
import { ReservationDenyReasonOrderingChoices, ReservationDenyReasonsDocument } from "@gql/gql-types";
import { useDenyReasonOptions } from "./useDenyReasonOptions";

const mockErrorToast = vi.fn();
vi.mock("ui/src/components/toast", () => ({
  errorToast: (...args: unknown[]) => mockErrorToast(...args),
}));

function createErrorMock(): MockedResponse {
  return {
    request: {
      query: ReservationDenyReasonsDocument,
      variables: { orderBy: [ReservationDenyReasonOrderingChoices.RankAsc] },
    },
    result: { errors: [new GraphQLError("Error")] },
  };
}

beforeEach(() => {
  mockErrorToast.mockReset();
});

describe("useDenyReasonOptions", () => {
  it("shows an error toast when the query fails", async () => {
    renderHook(() => useDenyReasonOptions(), {
      wrapper: ({ children }) => <MockedProvider mocks={[createErrorMock()]}>{children}</MockedProvider>,
    });

    await waitFor(() => expect(mockErrorToast).toHaveBeenCalledWith({ text: "errors:errorFetchingData" }));
  });
});
