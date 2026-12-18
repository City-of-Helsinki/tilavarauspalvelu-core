import { MockedProvider } from "@apollo/client/testing";
import { act, render, screen, waitFor } from "@testing-library/react";
import { GraphQLError } from "graphql";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { MockedResponse } from "@apollo/client/testing";
import { ReservationStateChoice, ReservationStateDocument } from "@gql/gql-types";
import type { DraftExpiryNotificationFragment, ReservationStateQuery } from "@gql/gql-types";
import { getReservationPath, getReservationUnitPath } from "@/modules/urls";
import { DraftExpiryNotification } from "./DraftExpiryNotification";

const { mockedRouterReplace, useRouter } = vi.hoisted(() => {
  const mockedRouterReplace = vi.fn();
  return {
    mockedRouterReplace,
    useRouter: () => ({
      replace: mockedRouterReplace,
    }),
  };
});

vi.mock("next/router", () => ({ useRouter }));

const NOW = new Date("2026-12-03T12:00:00Z");
const RESERVATION_ID = "UmVzZXJ2YXRpb25Ob2RlOjE=";

function createReservation(overrides: Partial<DraftExpiryNotificationFragment> = {}): DraftExpiryNotificationFragment {
  return {
    id: RESERVATION_ID,
    pk: 1,
    draftExpiresAt: new Date(NOW.getTime() + 5 * 60_000).toISOString(),
    reservationUnit: { id: "UmVzZXJ2YXRpb25Vbml0Tm9kZToy", pk: 2 },
    ...overrides,
  };
}

function createStateMock(reservation: ReservationStateQuery["reservation"]): MockedResponse<ReservationStateQuery> {
  return {
    request: { query: ReservationStateDocument, variables: { id: RESERVATION_ID } },
    result: { data: { reservation } },
  };
}

function createStateErrorMock(code: string): MockedResponse {
  return {
    request: { query: ReservationStateDocument, variables: { id: RESERVATION_ID } },
    result: { errors: [new GraphQLError("Error", { extensions: { code } })] },
  };
}

function customRender({
  reservation = createReservation(),
  mocks = [],
}: {
  reservation?: DraftExpiryNotificationFragment;
  mocks?: ReadonlyArray<MockedResponse>;
} = {}): void {
  render(
    <MockedProvider mocks={mocks}>
      <DraftExpiryNotification reservation={reservation} />
    </MockedProvider>
  );
}

async function returnToTab(): Promise<void> {
  await act(async () => {
    document.dispatchEvent(new Event("visibilitychange"));
    // Let the state query start before act returns.
    await Promise.resolve();
  });
}

beforeEach(() => {
  vi.useFakeTimers({ now: NOW, toFake: ["Date"] });
  mockedRouterReplace.mockReset();
});

afterEach(() => {
  vi.useRealTimers();
});

describe("DraftExpiryNotification", () => {
  it("shows the minutes left before the draft expires", () => {
    customRender();
    expect(screen.getByText('notification:draftExpiry.body {"count":5}')).toBeInTheDocument();
  });

  it("rounds a partial minute up", () => {
    const draftExpiresAt = new Date(NOW.getTime() + 30_000).toISOString();
    customRender({ reservation: createReservation({ draftExpiresAt }) });
    expect(screen.getByText('notification:draftExpiry.body {"count":1}')).toBeInTheDocument();
  });

  it("shows the expired text when the time has run out", () => {
    const draftExpiresAt = new Date(NOW.getTime() - 60_000).toISOString();
    customRender({ reservation: createReservation({ draftExpiresAt }) });
    expect(screen.getByText("notification:draftExpiry.expired")).toBeInTheDocument();
  });

  it("shows nothing when the reservation has no expiry time", () => {
    customRender({ reservation: createReservation({ draftExpiresAt: null }) });
    expect(screen.queryByTestId("draft-expiry-notification")).not.toBeInTheDocument();
  });

  it("updates the minutes left when the user comes back to the tab", async () => {
    customRender({
      mocks: [
        createStateMock({ id: RESERVATION_ID, pk: 1, state: ReservationStateChoice.Created, paymentOrder: null }),
      ],
    });
    vi.setSystemTime(new Date(NOW.getTime() + 3 * 60_000));
    await returnToTab();
    expect(screen.getByText('notification:draftExpiry.body {"count":2}')).toBeInTheDocument();
  });

  it("goes to the reservation unit page when the draft is gone", async () => {
    customRender({ mocks: [createStateMock(null)] });
    await returnToTab();
    const params = new URLSearchParams({ invalidReservation: "1" });
    await waitFor(() => expect(mockedRouterReplace).toHaveBeenCalledWith(getReservationUnitPath(2, params)));
  });

  it("goes to the reservation unit page when the query fails with NOT_FOUND", async () => {
    customRender({ mocks: [createStateErrorMock("NOT_FOUND")] });
    await returnToTab();
    const params = new URLSearchParams({ invalidReservation: "1" });
    await waitFor(() => expect(mockedRouterReplace).toHaveBeenCalledWith(getReservationUnitPath(2, params)));
  });

  it("goes to the reservation page when the draft was confirmed in another tab", async () => {
    customRender({
      mocks: [
        createStateMock({ id: RESERVATION_ID, pk: 1, state: ReservationStateChoice.Confirmed, paymentOrder: null }),
      ],
    });
    await returnToTab();
    await waitFor(() =>
      expect(mockedRouterReplace).toHaveBeenCalledWith(getReservationPath(1, undefined, "confirmed"))
    );
  });

  it("goes to the reservation page when the draft needs handling after the confirm", async () => {
    customRender({
      mocks: [
        createStateMock({
          id: RESERVATION_ID,
          pk: 1,
          state: ReservationStateChoice.RequiresHandling,
          paymentOrder: null,
        }),
      ],
    });
    await returnToTab();
    await waitFor(() =>
      expect(mockedRouterReplace).toHaveBeenCalledWith(getReservationPath(1, undefined, "requires_handling"))
    );
  });

  it("goes to the reservation page when the draft was denied", async () => {
    customRender({
      mocks: [createStateMock({ id: RESERVATION_ID, pk: 1, state: ReservationStateChoice.Denied, paymentOrder: null })],
    });
    await returnToTab();
    await waitFor(() => expect(mockedRouterReplace).toHaveBeenCalledWith(getReservationPath(1)));
  });

  it("stays on the page when the draft waits for payment, so that the checkout navigation can finish", async () => {
    customRender({
      mocks: [
        createStateMock({
          id: RESERVATION_ID,
          pk: 1,
          state: ReservationStateChoice.WaitingForPayment,
          paymentOrder: null,
        }),
      ],
    });
    await returnToTab();
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    expect(mockedRouterReplace).not.toHaveBeenCalled();
  });

  it("stays on the page when the draft still exists", async () => {
    customRender({
      mocks: [
        createStateMock({ id: RESERVATION_ID, pk: 1, state: ReservationStateChoice.Created, paymentOrder: null }),
      ],
    });
    await returnToTab();
    // Wait for the query to finish before the check, so that a late redirect cannot pass the test.
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    expect(mockedRouterReplace).not.toHaveBeenCalled();
  });

  it("stays on the page when the state query fails for another reason", async () => {
    customRender({ mocks: [createStateErrorMock("INTERNAL_SERVER_ERROR")] });
    await returnToTab();
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    expect(mockedRouterReplace).not.toHaveBeenCalled();
  });
});
