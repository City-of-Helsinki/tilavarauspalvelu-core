import { render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useToastIfQueryParam } from "ui/src/hooks/useToastIfQueryParam";
import { OrderStatus, ReservationStateChoice } from "@gql/gql-types";
import type { ReservationTypeChoice } from "@gql/gql-types";
import Reservation from "@/pages/reservations/[id]";
import { createGraphQLMocks } from "@test/gql.mocks";
import {
  createOptionsMock,
  createReservationPageMock,
  createTermsOfUseMock,
  reservationRenderProps,
} from "@test/reservation.mocks";
import type { ReservationPaymentOrderFragment } from "@test/reservation.mocks";
import type { CreateGraphQLMockProps } from "@test/test.gql.utils";
import { MockedGraphQLProvider } from "@test/test.react.utils";

const { mockedSearchParams, useSearchParams } = vi.hoisted(() => {
  const params = vi.fn();
  return {
    useSearchParams: params,
    mockedSearchParams: params,
  };
});

const { useRouter } = vi.hoisted(() => {
  const mockedRouterReplace = vi.fn();
  const query = {
    id: "1",
  };
  return {
    useRouter: () => ({
      replace: mockedRouterReplace,
      query,
    }),
    mockedRouterReplace,
  };
});

vi.mock("next/navigation", () => ({
  useSearchParams,
}));

vi.mock("next/router", () => ({
  useRouter,
}));

// mocking nextjs useRouter doesn't propagate to other packages so we have to mock the hook using it
vi.mock("ui/src/hooks/useToastIfQueryParam", () => ({
  useToastIfQueryParam: vi.fn(),
}));

beforeEach(() => {
  vi.useFakeTimers({
    now: new Date(2024, 0, 1, 0, 0, 0),
  });
  const params = new URLSearchParams();
  params.set("modalShown", false.toString());
  mockedSearchParams.mockReturnValue(params);
});

afterEach(() => {
  vi.runOnlyPendingTimers();
  vi.useRealTimers();
  vi.clearAllMocks();
});

type CustomRenderProps = {
  pk?: number;
  state?: ReservationStateChoice;
  begin?: string;
  end?: string;
  isHandled?: boolean;
  type?: ReservationTypeChoice;
  price?: string;
  paymentOrder?: ReservationPaymentOrderFragment & { handledPaymentDueBy: string };
  cancellable?: boolean;
} & CreateGraphQLMockProps;

function customRender(
  { state, pk, begin, end, isHandled, type, price, paymentOrder, cancellable, ...mockProps }: CustomRenderProps = {
    ...reservationRenderProps(),
  }
): ReturnType<typeof render> {
  const reservation = createReservationPageMock({
    pk,
    state,
    begin,
    end,
    isHandled,
    type,
    price,
    paymentOrder,
    cancellable,
  });
  const termsOfUse = createTermsOfUseMock();
  return render(
    <MockedGraphQLProvider mocks={createGraphQLMocks(mockProps)}>
      <Reservation termsOfUse={termsOfUse} reservation={reservation} options={createOptionsMock()} />
    </MockedGraphQLProvider>
  );
}

describe("Page: View reservation", () => {
  it("shows a translated error when the payment of a handled reservation is no longer pending", async () => {
    const params = new URLSearchParams();
    params.set("error_code", "RESERVATION_PAYMENT_ORDER_NOT_PENDING");
    params.set("error_message", "Payment for reservation is not in status 'PENDING'");
    mockedSearchParams.mockReturnValue(params);
    const view = customRender(reservationRenderProps("default", OrderStatus.Expired));
    await waitForAddressSection(view);

    expect(useToastIfQueryParam).toHaveBeenCalledWith({
      key: "error_code",
      message: "reservation:reservationNoLongerPayable",
      type: "error",
    });
  });

  it("tells the user that a handled reservation is already paid when a second payment is refused", async () => {
    const params = new URLSearchParams();
    params.set("error_code", "RESERVATION_PAYMENT_ORDER_NOT_PENDING");
    params.set("error_message", "Payment for reservation is not in status 'PENDING'");
    mockedSearchParams.mockReturnValue(params);
    const view = customRender(reservationRenderProps("default", OrderStatus.Paid));
    await waitForAddressSection(view);

    expect(useToastIfQueryParam).toHaveBeenCalledWith({
      key: "error_code",
      message: "reservation:reservationAlreadyPaid",
      type: "success",
    });
  });

  it("renders reservation name as page title", async () => {
    const view = customRender();
    await waitForAddressSection(view);

    const name = view.getByRole("heading", { level: 1 });
    expect(name).toBeInTheDocument();
    expect(name).toHaveTextContent("reservation:reservationName");
  });

  describe("Status labels", () => {
    it.for(Object.values(ReservationStateChoice))("renders %s status label correctly", async (state) => {
      const view = customRender({ state: state });
      await waitForAddressSection(view);

      const headingSection = view.getByTestId("reservation__content").childNodes[0] as HTMLElement;
      const statusText = `reservation:state.${state}`;
      expect(within(headingSection).getByText(statusText)).toBeInTheDocument();
    });
  });

  describe("Action buttons", () => {
    it("shows appropriate text if the reservation can't be modified", async () => {
      const view = customRender(reservationRenderProps("inThePast"));
      await waitForAddressSection(view);

      const buttonSection = view.getByTestId("reservation__content").childNodes[2] as HTMLElement;
      const modificationText = "reservation:modifyTimeReasons:RESERVATION_MODIFICATION_NOT_ALLOWED";
      expect(within(buttonSection).getByText(modificationText)).toBeInTheDocument();
    });

    it("shows cancel button if the reservation can be cancelled", async () => {
      const view = customRender(reservationRenderProps("canBeCancelled"));
      await waitForAddressSection(view);

      const buttonSection = view.getByTestId("reservation__content").childNodes[2] as HTMLElement;
      expect(within(buttonSection).getByText("reservation:cancel.reservation")).toBeInTheDocument();
    });

    it("shows action buttons if the reservation can be modified", async () => {
      const view = customRender(reservationRenderProps("canBeMoved"));
      await waitForAddressSection(view);

      const buttonSection = view.getByTestId("reservation__content").childNodes[2] as HTMLElement;
      await waitFor(() =>
        expect(within(buttonSection).queryByTestId("reservation-detail__button--edit")).toBeInTheDocument()
      );
      await waitFor(() =>
        expect(within(buttonSection).queryByText("reservation:modifyReservationTime")).toBeInTheDocument()
      );
    });

    it("Should show the pay button if the reservation is waiting for payment", async () => {
      const view = customRender(reservationRenderProps("waitingForPayment"));
      await waitForAddressSection(view);

      const buttonSection = view.getByTestId("reservation__content").childNodes[2] as HTMLElement;
      const payLink = within(buttonSection).getByRole("link", { name: "reservation:payReservation" });
      expect(payLink).toHaveAttribute("aria-disabled", "true");
      expect(within(buttonSection).getAllByRole("link")).toHaveLength(1);
    });
  });

  describe("Past reservation", () => {
    it("Should show only the 'not cancellable/editable'-text, no action buttons", async () => {
      const view = customRender(reservationRenderProps("inThePast"));
      await waitForAddressSection(view);

      const buttonSection = view.getByTestId("reservation__content").childNodes[2] as HTMLElement;
      const modificationText = "reservation:modifyTimeReasons:RESERVATION_MODIFICATION_NOT_ALLOWED";
      expect(within(buttonSection).getByText(modificationText)).toBeInTheDocument();
      expect(within(buttonSection).queryByText("reservation:modifyReservationTime")).not.toBeInTheDocument();
      expect(within(buttonSection).queryByText("reservation:cancel.reservation")).not.toBeInTheDocument();
    });
  });

  const shouldHaveReceiptButton = new Set([OrderStatus.Paid, OrderStatus.PaidByInvoice, OrderStatus.Refunded]);

  describe("Sidebar", () => {
    it("should render a 'Save to calendar'-button when the reservation state is CONFIRMED", () => {
      const view = customRender(reservationRenderProps());
      expect(view.getByTestId("reservation__button--calendar-link")).toBeInTheDocument();
    });

    it.for(Object.entries(OrderStatus).filter((status, _idx) => shouldHaveReceiptButton.has(status[1])))(
      "should show a receipt button for a %s payment order",
      ([_, status]) => {
        customRender(reservationRenderProps("default", status));
        expect(screen.getByTestId("reservation__confirmation--button__receipt-link")).toBeInTheDocument();
      }
    );

    it.for(Object.entries(OrderStatus).filter((status) => !shouldHaveReceiptButton.has(status[1])))(
      "should not show a receipt button for a %s payment order",
      ([_, status]) => {
        customRender(reservationRenderProps("default", status));
        expect(screen.queryByTestId("reservation__confirmation--button__receipt-link")).not.toBeInTheDocument();
      }
    );

    it("should not show a receipt button if there is no receiptUrl", () => {
      customRender(reservationRenderProps("default", OrderStatus.Paid, null));
      expect(screen.queryByTestId("reservation__confirmation--button__receipt-link")).not.toBeInTheDocument();
    });
  });
});

// If you don't wait for something the mock query is still loading
// even if you don't need the statusLabel
// waiting for this is a proxy that the query has finished
async function waitForAddressSection(view: ReturnType<typeof customRender>): Promise<HTMLElement> {
  const addressSection = view.getByTestId("reservation-unit__address--container");
  await waitFor(() => expect(addressSection).toBeInTheDocument());
  return addressSection;
}
