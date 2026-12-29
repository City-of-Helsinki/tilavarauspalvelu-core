import React from "react";
import type { ReactElement } from "react";
import { MockedProvider } from "@apollo/client/testing";
import { render, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi, describe, test, expect, beforeEach } from "vitest";
import { createNodeId } from "ui/src/modules/helpers";
import type { UseStaffReservationFragment } from "@gql/gql-types";
import { MUTATION_DATA, createMocks } from "./__test__/mocks";
import { useStaffReservationMutation } from "./useStaffReservationMutation";
import type { MutationInputParams } from "./useStaffReservationMutation";

export function createMockReservation({ pk }: { pk: number }): UseStaffReservationFragment {
  return {
    id: createNodeId("ReservationNode", pk),
    pk,
    reservationSeries: null,
  };
}

function TestComponent({
  reservation,
  onSuccess,
  seriesName,
}: Readonly<{
  reservation: UseStaffReservationFragment;
  onSuccess: () => void;
  seriesName?: string;
}>): ReactElement {
  const mutationFunction = useStaffReservationMutation({
    reservation,
    onSuccess,
  });

  const input: MutationInputParams = {
    ...MUTATION_DATA.input,
    ...MUTATION_DATA.workingMemo,
    seriesName,
  };

  return (
    <button type="button" onClick={() => mutationFunction(input)}>
      {"mutate"}
    </button>
  );
}

const successCallback = vi.fn(() => {});

beforeEach(() => {
  successCallback.mockReset();
});

describe("edit mutation hook single reservation", () => {
  const wrappedRender = (pk: number, onSuccess: () => void) => {
    const reservation = createMockReservation({ pk });
    return render(
      <MockedProvider mocks={createMocks()}>
        <TestComponent reservation={reservation} onSuccess={onSuccess} />
      </MockedProvider>
    );
  };

  test("edit mutation hook single reservation", async () => {
    const view = wrappedRender(1, successCallback);
    const button = view.getByRole("button", { name: /mutate/i });
    expect(button).toBeInTheDocument();
    const user = userEvent.setup();
    await user.click(button);

    await waitFor(() => expect(successCallback).toHaveBeenCalled());
  });

  test("reservation failing with GQL error", async () => {
    const view = wrappedRender(111, successCallback);
    const button = view.getByRole("button", { name: /mutate/i });
    expect(button).toBeInTheDocument();
    const user = userEvent.setup();
    await user.click(button);

    expect(successCallback).not.toHaveBeenCalled();
  });

  test("reservation 666 doesn't exist causes an Error", async () => {
    const view = wrappedRender(666, successCallback);
    const button = view.getByRole("button", { name: /mutate/i });
    expect(button).toBeInTheDocument();
    const user = userEvent.setup();
    await user.click(button);

    expect(successCallback).not.toHaveBeenCalled();
  });
});
