import { useForm } from "react-hook-form";
import { MockedProvider } from "@apollo/client/testing";
import { zodResolver } from "@hookform/resolvers/zod";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { GraphQLError } from "graphql";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { MockedResponse } from "@apollo/client/testing";
import { AdjustReservationTimeDocument } from "@gql/gql-types";
import type { EditPageReservationFragment } from "@gql/gql-types";
import { transformReservation } from "@/modules/reservation";
import { PendingReservationFormSchema } from "@/modules/schemas/reservationUnit";
import type { PendingReservationFormType } from "@/modules/schemas/reservationUnit";
import { getReservationPath } from "@/modules/urls";
import {
  createMockReservation,
  createOptionsMock,
  createReservationPriceLine,
  createReservationPriceQueryMock,
} from "@test/reservation.mocks";
import { EditStep1 } from "./EditStep1";

// SummaryFields.test.tsx covers SummaryGeneralFields and SummaryReserveeFields.
// Stub them, so this test covers only the submit, terms and navigation logic of EditStep1.
vi.mock("@/components/reservation", async (importOriginal) => ({
  ...(await importOriginal()),
  SummaryGeneralFields: () => <div data-testid="mock-general-fields" />,
  SummaryReserveeFields: () => <div data-testid="mock-reservee-fields" />,
}));

const { mockedRouterPush, useRouter } = vi.hoisted(() => {
  const mockedRouterPush = vi.fn();
  return {
    mockedRouterPush,
    useRouter: () => ({
      push: mockedRouterPush,
    }),
  };
});

const { mockedDisplayError } = vi.hoisted(() => ({ mockedDisplayError: vi.fn() }));

vi.mock("next/router", () => ({ useRouter }));
vi.mock("@ui/hooks", async (importOriginal) => ({
  ...(await importOriginal()),
  useDisplayError: () => mockedDisplayError,
}));

function buildReservation(): EditPageReservationFragment {
  const base = createMockReservation({ pk: 1 });
  return {
    ...base,
    reservationUnit: {
      ...base.reservationUnit,
      applicationRounds: [],
      reservableTimeSpans: [],
      minReservationDuration: null,
      maxReservationDuration: null,
      reservationStartInterval: null,
    },
  } as unknown as EditPageReservationFragment;
}

function createAdjustReservationTimeMock({
  data,
  errors,
}: {
  data?: Record<string, unknown>;
  errors?: ReadonlyArray<GraphQLError>;
} = {}) {
  return {
    request: {
      query: AdjustReservationTimeDocument,
    },
    variableMatcher: () => true,
    result: errors ? { errors } : { data: { adjustReservationTime: data } },
  };
}

async function acceptAllTerms(): Promise<void> {
  const checkboxList = screen.getAllByTestId("terms-box__checkbox--accept-terms");
  for (const checkbox of checkboxList) {
    await userEvent.click(checkbox);
  }
}

function nthElement(elementList: ReadonlyArray<HTMLElement>, index: number): HTMLElement {
  const element = elementList[index];
  if (element == null) {
    throw new Error(`Expected an element at index ${index}`);
  }
  return element;
}

function Wrapper({
  reservation,
  onBack,
}: Readonly<{
  reservation: EditPageReservationFragment;
  onBack: () => void;
}>): React.ReactElement {
  const form = useForm<PendingReservationFormType>({
    defaultValues: transformReservation(reservation),
    mode: "onChange",
    resolver: zodResolver(PendingReservationFormSchema),
  });
  return <EditStep1 reservation={reservation} options={createOptionsMock()} onBack={onBack} form={form} />;
}

function customRender({
  reservation = buildReservation(),
  mocks = [],
  onBack = vi.fn(),
}: {
  reservation?: EditPageReservationFragment;
  mocks?: ReadonlyArray<MockedResponse>;
  onBack?: () => void;
} = {}): ReturnType<typeof render> {
  const priceMock = createReservationPriceQueryMock({
    reservationUnit: reservation.reservationUnit?.pk ?? undefined,
    beginsAt: new Date(reservation.beginsAt),
    endsAt: new Date(reservation.endsAt),
    price: { total: "40.00", canApplyForDiscount: false, lines: [createReservationPriceLine()] },
  });
  return render(
    <MockedProvider mocks={[priceMock, ...mocks]}>
      <Wrapper reservation={reservation} onBack={onBack} />
    </MockedProvider>
  );
}

beforeEach(() => {
  mockedRouterPush.mockReset();
  mockedDisplayError.mockReset();
});

describe("EditStep1", () => {
  it("disables the continue button until both terms are accepted", async () => {
    customRender();
    const continueButton = screen.getByTestId("reservation__button--continue");
    expect(continueButton).toBeDisabled();

    const checkboxList = screen.getAllByTestId("terms-box__checkbox--accept-terms");
    expect(checkboxList).toHaveLength(2);
    await userEvent.click(nthElement(checkboxList, 0));
    expect(continueButton).toBeDisabled();

    await userEvent.click(nthElement(checkboxList, 1));
    expect(continueButton).toBeEnabled();
  });

  it("calls onBack when the prev button is clicked", async () => {
    const onBack = vi.fn();
    customRender({ onBack });

    await userEvent.click(screen.getByTestId("reservation-edit__button--back"));

    expect(onBack).toHaveBeenCalledTimes(1);
  });

  it("submits the adjusted time and navigates to the reservation with timeUpdated on success", async () => {
    const reservation = buildReservation();
    const mocks = [
      createAdjustReservationTimeMock({
        data: { pk: reservation.pk, state: "CONFIRMED", beginsAt: reservation.beginsAt, endsAt: reservation.endsAt },
      }),
    ];
    customRender({ reservation, mocks });

    await acceptAllTerms();
    await userEvent.click(screen.getByTestId("reservation__button--continue"));

    await waitFor(() =>
      expect(mockedRouterPush).toHaveBeenCalledWith(`${getReservationPath(reservation.pk)}?timeUpdated=true`)
    );
  });

  it("does not navigate when the mutation fails", async () => {
    const reservation = buildReservation();
    const mocks = [
      createAdjustReservationTimeMock({
        errors: [new GraphQLError("Boom", { extensions: { code: "GENERIC_ERROR" } })],
      }),
    ];
    customRender({ reservation, mocks });

    await acceptAllTerms();
    await userEvent.click(screen.getByTestId("reservation__button--continue"));

    await waitFor(() => expect(mockedDisplayError).toHaveBeenCalled());
    expect(mockedRouterPush).not.toHaveBeenCalled();
  });

  it("stays on the step when the mutation fails with another error", async () => {
    const onBack = vi.fn();
    const mocks = [
      createAdjustReservationTimeMock({
        errors: [new GraphQLError("Boom", { extensions: { code: "GENERIC_ERROR" } })],
      }),
    ];
    customRender({ mocks, onBack });

    await acceptAllTerms();
    await userEvent.click(screen.getByTestId("reservation__button--continue"));

    await waitFor(() => expect(mockedDisplayError).toHaveBeenCalled());
    expect(onBack).not.toHaveBeenCalled();
  });

  it("goes back to the calendar when the new time overlaps another reservation", async () => {
    const onBack = vi.fn();
    const mocks = [
      createAdjustReservationTimeMock({
        errors: [
          new GraphQLError("Mutation was unsuccessful.", {
            extensions: {
              code: "MUTATION_VALIDATION_ERROR",
              errors: [
                {
                  field: "nonFieldErrors",
                  message: "Reservation overlaps with existing reservations.",
                  code: "OVERLAPPING_RESERVATIONS",
                },
              ],
            },
          }),
        ],
      }),
    ];
    customRender({ mocks, onBack });

    await acceptAllTerms();
    await userEvent.click(screen.getByTestId("reservation__button--continue"));

    await waitFor(() => expect(onBack).toHaveBeenCalledTimes(1));
    expect(mockedDisplayError).toHaveBeenCalled();
    expect(mockedRouterPush).not.toHaveBeenCalled();
  });
});
