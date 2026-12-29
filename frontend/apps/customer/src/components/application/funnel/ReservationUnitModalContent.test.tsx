import { render, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, test, expect, vi, afterEach, beforeEach } from "vitest";
import { createMockApplicationRound } from "@test/application-round.mocks";
import { createGraphQLMocks } from "@test/gql.mocks";
import type { CreateGraphQLMockProps } from "@test/test.gql.utils";
import { MockedGraphQLProvider } from "@test/test.react.utils";
import { ReservationUnitModalContent } from "./ReservationUnitModalContent";
import type { ReservationUnitModalContentProps } from "./ReservationUnitModalContent";

const { mockedSearchParams, useSearchParams } = vi.hoisted(() => {
  const params = vi.fn();
  return {
    useSearchParams: params,
    mockedSearchParams: params,
  };
});

const { useRouter } = vi.hoisted(() => {
  const mockedRouterReplace = vi.fn();
  return {
    useRouter: () => ({
      replace: mockedRouterReplace,
      query: "",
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

type CustomRenderProps = {
  handleAdd?: () => void;
  handleRemove?: () => void;
  currentReservationUnits?: ReservationUnitModalContentProps["currentReservationUnits"];
} & CreateGraphQLMockProps;

function customRender(
  {
    handleAdd = vi.fn(),
    handleRemove = vi.fn(),
    currentReservationUnits: currentReservationUnitList = [],
    ...mockProps
  }: CustomRenderProps = {
    handleAdd: vi.fn(),
    handleRemove: vi.fn(),
    currentReservationUnits: [],
    isSearchError: false,
  }
): ReturnType<typeof render> {
  const mocks = createGraphQLMocks(mockProps);
  const round = createMockApplicationRound();
  const options: ReservationUnitModalContentProps["options"] = {
    units: [],
    intendedUses: [],
    reservationUnitTypes: [],
  } as const;
  return render(
    <MockedGraphQLProvider mocks={mocks}>
      <ReservationUnitModalContent
        handleAdd={handleAdd}
        handleRemove={handleRemove}
        currentReservationUnits={currentReservationUnitList}
        applicationRound={round}
        options={options}
      />
    </MockedGraphQLProvider>
  );
}

beforeEach(() => {
  mockedSearchParams.mockReturnValue(new URLSearchParams());
  // Timezone breaks toISOString for GraphQL query mocks
  vi.stubEnv("TZ", "UTC");
});

afterEach(() => {
  vi.resetAllMocks();
  vi.unstubAllEnvs();
});

describe("Modal render", () => {
  test("sanity", async () => {
    const view = customRender();
    await waitUntilReady(view);

    const cardList = view.getAllByTestId("ModalContent__reservationUnitCard");
    expect(cardList).toHaveLength(10);
    for (let i = 0; i < 10; i++) {
      expect(view.getByRole("heading", { name: `ReservationUnit ${i + 1} FI` })).toBeInTheDocument();
    }
  });

  test("should render buttons to all cards", async () => {
    const view = customRender();
    await waitUntilReady(view);
    const cardList = view.getAllByTestId("ModalContent__reservationUnitCard");
    expect(cardList).toHaveLength(10);
    for (const card of cardList) {
      expect(
        within(card).getByRole("button", {
          name: "reservationUnitModal:selectReservationUnit",
        })
      ).toBeInTheDocument();
    }
  });

  test("should have an external link in all cards", async () => {
    const view = customRender();
    await waitUntilReady(view);
    const cardList = view.getAllByTestId("ModalContent__reservationUnitCard");
    expect(cardList).toHaveLength(10);
    for (const card of cardList) {
      expect(
        within(card).getByRole("link", {
          name: "reservationUnitModal:openLinkToNewTab",
        })
      ).toBeInTheDocument();
    }
  });

  test("should render remove button for all", async () => {
    const currentReservationUnitList = Array.from({ length: 10 }, (_, i) => i + 1).map((i) => ({ pk: i }));
    const view = customRender({ currentReservationUnits: currentReservationUnitList });
    await waitUntilReady(view);
    const cardList = view.getAllByTestId("ModalContent__reservationUnitCard");
    expect(cardList).toHaveLength(10);
    for (const card of cardList) {
      expect(
        within(card).getByRole("button", {
          name: "reservationUnitModal:deselectReservationUnit",
        })
      ).toBeInTheDocument();
    }
  }, 10_000);
});

describe("Modal search", () => {
  test("should show an error if query fails", async () => {
    const view = customRender({ isSearchError: true });
    await waitUntilReady(view);
    expect(view.getByText("errors:search")).toBeInTheDocument();
  });
});

describe("modal card actions", () => {
  test.for(Array.from({ length: 10 }).map((_, i) => i))("should add correct %s reservation units", async (index) => {
    const addCallback = vi.fn();
    const view = customRender({ handleAdd: addCallback });
    await waitUntilReady(view);
    const user = userEvent.setup();

    const cardList = view.getAllByTestId("ModalContent__reservationUnitCard");
    expect(cardList).toHaveLength(10);
    const card = cardList[index];
    if (!card) {
      throw new Error("No card found");
    }
    const select = within(card).getByRole("button", {
      name: "reservationUnitModal:selectReservationUnit",
    });
    if (!select) {
      throw new Error("No select found");
    }
    await user.click(select);
    expect(addCallback).toHaveBeenCalledTimes(1);
    expect(addCallback).toHaveBeenLastCalledWith({
      pk: index + 1,
    });
    // button value is not changed since it is not a controlled component
    expect(
      within(card).getByRole("button", {
        name: "reservationUnitModal:selectReservationUnit",
      })
    ).toBeInTheDocument();
    expect(
      within(card).queryByRole("button", {
        name: "reservationUnitModal:deselectReservationUnit",
      })
    ).not.toBeInTheDocument();
  });

  test.for(Array.from({ length: 10 }).map((_, i) => i))("should remove selected %s reservation unit", async (index) => {
    const addCallback = vi.fn();
    const removeCallback = vi.fn();
    const view = customRender({
      handleAdd: addCallback,
      handleRemove: removeCallback,
      // Select all, and expect only the clicked one to be removed
      currentReservationUnits: Array.from({ length: 10 })
        .map((_, i) => i + 1)
        .map((pk) => ({ pk })),
    });
    await waitUntilReady(view);
    const user = userEvent.setup();

    const cardList = view.getAllByTestId("ModalContent__reservationUnitCard");
    expect(cardList).toHaveLength(10);
    const card = cardList[index];
    if (!card) {
      throw new Error("No card found");
    }
    const select = within(card).queryByRole("button", {
      name: "reservationUnitModal:deselectReservationUnit",
    });
    expect(
      within(card).queryByRole("button", {
        name: "reservationUnitModal:selectReservationUnit",
      })
    ).not.toBeInTheDocument();
    if (!select) {
      throw new Error("No select found");
    }
    await user.click(select);
    expect(removeCallback).toHaveBeenCalledTimes(1);
    expect(removeCallback).toHaveBeenLastCalledWith({
      pk: index + 1,
    });
    expect(addCallback).toHaveBeenCalledTimes(0);
  });
});

// Client side query will return loading on first render
// submit button in this case works as a proxy for the query loading state
async function waitUntilReady(view: ReturnType<typeof customRender>): Promise<HTMLElement> {
  const submitButton = view.getByRole("button", {
    name: "searchForm:searchButton",
  });
  expect(submitButton).toBeInTheDocument();
  await waitFor(() => expect(submitButton).not.toBeDisabled());
  return submitButton;
}
