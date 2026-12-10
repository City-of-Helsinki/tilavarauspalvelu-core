import React from "react";
import { render, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { addYears } from "date-fns";
import { renderToString } from "react-dom/server";
import { describe, test, expect, vi, afterEach, beforeEach } from "vitest";
import type { OptionsListT } from "ui/src/modules/search";
import { SEASONAL_SELECTED_PARAM_KEY } from "@/hooks/useReservationUnitList";
import { getApplicationPath } from "@/modules/urls";
import SeasonalSearch from "@/pages/recurring/[id]";
import { ApplicationRoundBuilder } from "@test/application-round.mocks";
import { createGraphQLMocks } from "@test/gql.mocks";
import { createOptionMock } from "@test/test.gql.utils";
import type { CreateGraphQLMockProps } from "@test/test.gql.utils";
import { MockedGraphQLProvider } from "@test/test.react.utils";

const { mockedRouterReplace, useRouter } = vi.hoisted(() => {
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

const { mockedSearchParams, useSearchParams } = vi.hoisted(() => {
  const params = vi.fn();
  return {
    useSearchParams: params,
    mockedSearchParams: params,
  };
});

vi.mock("next/navigation", async (importOriginal) => {
  return {
    ...(await importOriginal()),
    useSearchParams,
  };
});

vi.mock("next/router", () => ({
  useRouter,
}));

function createPage(props: CreateGraphQLMockProps = {}): React.ReactElement {
  const mocks = createGraphQLMocks(props);
  const round = new ApplicationRoundBuilder()
    .withApplicationPeriod({ beginsAt: new Date(2024, 0, 1, 0, 0, 0), endsAt: addYears(new Date(), 1) })
    .build();
  const options: OptionsListT = createOptionMock();
  return (
    <MockedGraphQLProvider mocks={mocks}>
      <SeasonalSearch applicationRound={round} options={options} />
    </MockedGraphQLProvider>
  );
}

function customRender(props: CreateGraphQLMockProps = {}): ReturnType<typeof render> {
  return render(createPage(props));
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

describe("Page: SeasonalSearch", () => {
  test("should render page", async () => {
    const view = customRender();
    const title = view.getByRole("heading", {
      name: "applicationRound:search.title",
    });
    expect(title).toBeInTheDocument();
    const subtitle = view.getByText("applicationRound:search.subtitle");
    expect(subtitle).toBeInTheDocument();
    expect(view.getByRole("link", { name: "breadcrumb:frontpage" })).toBeInTheDocument();
    expect(view.getByRole("link", { name: "breadcrumb:recurring" })).toBeInTheDocument();
    expect(view.getByText("ApplicationRound 1 FI")).toBeInTheDocument();

    await isReady(view);

    // list of ten cards
    const cardsSelects = view.getAllByTestId("recurring-card__button--toggle");
    expect(cardsSelects).toHaveLength(10);
    // sanity check that the cards have some data
    for (let i = 0; i < 10; i++) {
      expect(view.getByRole("heading", { name: `ReservationUnit ${i + 1} FI` })).toBeInTheDocument();
    }
    expect(view.queryByRole("button", { name: "shoppingCart:nextShort" })).not.toBeInTheDocument();
  }, 10_000);

  test("selecting card should set query params", async () => {
    const view = customRender();
    await isReady(view);
    const user = userEvent.setup();

    expect(mockedRouterReplace).not.toHaveBeenCalled();
    const cardsSelects = view.getAllByTestId("recurring-card__button--toggle");
    const select = cardsSelects[0];
    if (!select) {
      throw new Error("No select found");
    }
    await user.click(select);
    const params = new URLSearchParams();
    params.set(SEASONAL_SELECTED_PARAM_KEY, "1");
    params.set("id", "1");
    expect(mockedRouterReplace).toHaveBeenCalledTimes(1);
    expect(mockedRouterReplace).searchParamCall(params);
  });

  test("selecting another card should add to query params", async () => {
    const params = new URLSearchParams();
    params.set("id", "1");
    params.set(SEASONAL_SELECTED_PARAM_KEY, "1");
    mockedSearchParams.mockReturnValue(params);
    const view = customRender();
    await isReady(view);
    const user = userEvent.setup();

    expect(mockedRouterReplace).not.toHaveBeenCalled();
    const cardsSelects = view.getAllByTestId("recurring-card__button--toggle");
    const select = cardsSelects[2];
    if (!select) {
      throw new Error("No select found");
    }
    await user.click(select);
    expect(mockedRouterReplace).toHaveBeenCalledTimes(1);
    params.append(SEASONAL_SELECTED_PARAM_KEY, "3");
    expect(mockedRouterReplace).searchParamCall(params);
  });

  test("deselecting should remove from query params", async () => {
    const params = new URLSearchParams();
    params.set("id", "1");
    params.set(SEASONAL_SELECTED_PARAM_KEY, "4");
    mockedSearchParams.mockReturnValue(params);
    const view = customRender();
    await isReady(view);
    const user = userEvent.setup();

    expect(mockedRouterReplace).not.toHaveBeenCalled();
    const cardsSelects = view.getAllByTestId("recurring-card__button--toggle");
    const select = cardsSelects[3];
    if (!select) {
      throw new Error("No select found");
    }
    await user.click(select);
    expect(mockedRouterReplace).toHaveBeenCalledTimes(1);
    params.delete(SEASONAL_SELECTED_PARAM_KEY);
    expect(mockedRouterReplace).searchParamCall(params);
  });

  // doesn't require interaction, just check the query params
  test("should show start application bar if selected", async () => {
    const params = new URLSearchParams();
    params.set("id", "1");
    params.set(SEASONAL_SELECTED_PARAM_KEY, "1");
    mockedSearchParams.mockReturnValue(params);
    const view = customRender();
    await isReady(view);

    const cardsSelects = view.getAllByTestId("recurring-card__button--toggle");
    expect(cardsSelects).toHaveLength(10);
    expect(view.getByText(/shoppingCart:count/)).toBeInTheDocument();
    expect(view.getByRole("button", { name: "shoppingCart:nextShort" })).toBeInTheDocument();
  }, 10_000);

  test("no start application bar if not selected", async () => {
    const view = customRender();
    await isReady(view);

    const cardsSelects = view.getAllByTestId("recurring-card__button--toggle");
    expect(cardsSelects).toHaveLength(10);
    expect(view.queryByText(/shoppingCart:count/)).not.toBeInTheDocument();
    expect(view.queryByRole("button", { name: "shoppingCart:nextShort" })).not.toBeInTheDocument();
  }, 10_000);

  test("should show login button instead of start if user is not logged in", async () => {
    const params = new URLSearchParams();
    params.set(SEASONAL_SELECTED_PARAM_KEY, "1");
    mockedSearchParams.mockReturnValue(params);
    const view = customRender({ noUser: true });
    await isReady(view);

    const cardsSelects = view.getAllByTestId("recurring-card__button--toggle");
    expect(cardsSelects).toHaveLength(10);
    expect(view.getByText(/shoppingCart:count/)).toBeInTheDocument();
    expect(view.getByRole("button", { name: "shoppingCart:loginAndApply" })).toBeInTheDocument();
  }, 10_000);

  test("should filter based on query params", async () => {
    const params = new URLSearchParams();
    params.set("textSearch", "foobar");
    mockedSearchParams.mockReturnValue(params);
    const view = customRender();
    await isReady(view);
    const cardsSelects = view.getAllByTestId("recurring-card__button--toggle");
    expect(cardsSelects).toHaveLength(1);
  });

  test("should redirect on start application click", async () => {
    const params = new URLSearchParams();
    params.set(SEASONAL_SELECTED_PARAM_KEY, "1");
    mockedSearchParams.mockReturnValue(params);
    const user = userEvent.setup();
    const view = customRender();
    await isReady(view);

    const startBtn = view.getByRole("button", {
      name: "shoppingCart:nextShort",
    });
    await user.click(startBtn);
    expect(mockedRouterReplace).toHaveBeenCalledTimes(1);
    expect(mockedRouterReplace).toHaveBeenLastCalledWith(`${getApplicationPath(1, "page1")}?${params.toString()}`);
  }, 10_000);

  test("should show an error if query fails", async () => {
    const view = customRender({ isSearchError: true });
    await isReady(view);
    expect(view.getByRole("heading", { name: "applicationRound:search.title" })).toBeInTheDocument();
    expect(view.getByText("applicationRound:search.subtitle")).toBeInTheDocument();
    expect(view.getByText("errors:search")).toBeInTheDocument();
  });

  test("renders on the server without the start application bar", () => {
    const params = new URLSearchParams();
    params.set(SEASONAL_SELECTED_PARAM_KEY, "1");
    mockedSearchParams.mockReturnValue(params);
    const html = renderToString(createPage());
    expect(html).toContain("applicationRound:search.title");
    expect(html).not.toContain("shoppingCart:nextShort");
  });

  test.todo("pagination should work");
});

// Client side query will return loading on first render
// submit button in this case works as a proxy for the query loading state
async function isReady(view: ReturnType<typeof customRender>): Promise<HTMLElement> {
  const submitBtn = view.getByRole("button", {
    name: "searchForm:searchButton",
  });
  expect(submitBtn).toBeInTheDocument();
  await waitFor(() => expect(submitBtn).not.toBeDisabled());
  return submitBtn;
}
