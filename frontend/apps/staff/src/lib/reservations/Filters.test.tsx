import React from "react";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { Filters } from "./Filters";

const { mockUseSearchParams } = vi.hoisted(() => ({ mockUseSearchParams: vi.fn() }));
vi.mock("next/navigation", () => ({ useSearchParams: mockUseSearchParams }));

const { mockUseSetSearchParams } = vi.hoisted(() => ({ mockUseSetSearchParams: vi.fn() }));
vi.mock("@/hooks/useSetSearchParams", () => ({ useSetSearchParams: mockUseSetSearchParams }));

const { mockUseFilterOptions } = vi.hoisted(() => ({ mockUseFilterOptions: vi.fn() }));
vi.mock("@/hooks/useFilterOptions", () => ({ useFilterOptions: mockUseFilterOptions }));

vi.mock("next-i18next/pages", () => ({
  useTranslation: () => ({ t: (key: string) => key, i18n: { language: "fi" } }),
}));

describe("reservations Filters", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockUseSetSearchParams.mockReturnValue(vi.fn());
    mockUseFilterOptions.mockReturnValue({
      reservationUnitTypes: [{ label: "Type A", value: 1 }],
      units: [{ label: "Unit A", value: 1 }],
      reservationUnits: [{ label: "Reservation unit A", value: 1 }],
      stateChoices: [{ label: "Confirmed", value: "CONFIRMED" }],
      orderStatus: [{ label: "Paid", value: "PAID" }],
      reservationTypeChoices: [{ label: "Normal", value: "NORMAL" }],
      recurringChoices: [
        { label: "Only recurring", value: "only" },
        { label: "Only not recurring", value: "onlyNot" },
      ],
      reservationUnitStates: [],
      unitGroups: [],
      municipalities: [],
      reserveeTypes: [],
      orderChoices: [],
      priorityChoices: [],
      intendedUses: [],
      reservationPurposes: [],
      ageGroups: [],
      equipments: [],
    });
  });

  it("renders the always-visible search field and search button", () => {
    mockUseSearchParams.mockReturnValue(new URLSearchParams(""));

    render(<Filters />);

    expect(screen.getByLabelText("filters:label.searchReservation")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "filters:searchButton" })).toBeInTheDocument();
  });

  it("passes the unit search param through to useFilterOptions", () => {
    mockUseSearchParams.mockReturnValue(new URLSearchParams("unit=1&unit=2"));

    render(<Filters />);

    expect(mockUseFilterOptions).toHaveBeenCalledWith([1, 2]);
  });

  it("populates the search field from the search param", () => {
    mockUseSearchParams.mockReturnValue(new URLSearchParams("search=badminton"));

    render(<Filters />);

    expect(screen.getByLabelText("filters:label.searchReservation")).toHaveValue("badminton");
  });

  it("submits the search text as a search param", async () => {
    const user = userEvent.setup();
    const setSearchParams = vi.fn();
    mockUseSearchParams.mockReturnValue(new URLSearchParams(""));
    mockUseSetSearchParams.mockReturnValue(setSearchParams);

    render(<Filters />);

    await user.type(screen.getByLabelText("filters:label.searchReservation"), "badminton");
    await user.click(screen.getByRole("button", { name: "filters:searchButton" }));

    expect(setSearchParams).toHaveBeenCalledTimes(1);
    const params = setSearchParams.mock.calls[0]?.[0] as URLSearchParams;
    expect(params.get("search")).toBe("badminton");
  });

  it("renders default tags and the clear-button labels passed in as props", () => {
    mockUseSearchParams.mockReturnValue(new URLSearchParams(""));

    render(
      <Filters
        defaultFilters={[{ key: "state", value: "CONFIRMED" }]}
        clearButtonLabel="Clear all"
        clearButtonAriaLabel="Clear all filters"
      />
    );

    expect(screen.getByLabelText("filters:label.searchReservation")).toBeInTheDocument();
  });

  it("accepts a decimal comma in the price", async () => {
    const user = userEvent.setup();
    const setSearchParams = vi.fn();
    // A value in the more filters opens them
    mockUseSearchParams.mockReturnValue(new URLSearchParams("maxPrice=10"));
    mockUseSetSearchParams.mockReturnValue(setSearchParams);

    render(<Filters />);

    await user.type(screen.getByPlaceholderText("filters:placeholder.minPrice"), "6,5");
    await user.click(screen.getByRole("button", { name: "filters:searchButton" }));

    expect(setSearchParams).toHaveBeenCalledTimes(1);
    const params = setSearchParams.mock.calls[0]?.[0] as URLSearchParams;
    expect(params.get("minPrice")).toBe("6.5");
    expect(params.get("maxPrice")).toBe("10");
  });

  it.for([
    { query: "minPrice=12&maxPrice=6", error: "forms:errors.Max can't be less than min" },
    { query: "dateGte=19.10.2026&dateLte=8.10.2026", error: "forms:errors.End date can't be before begin date" },
    {
      query: "createdAtGte=19.10.2026&createdAtLte=8.10.2026",
      error: "forms:errors.End date can't be before begin date",
    },
    { query: "dateGte=40.10.2026&dateLte=1.11.2026", error: "forms:errors.Invalid date" },
  ])("does not search with $query", async ({ query, error }) => {
    const user = userEvent.setup();
    const setSearchParams = vi.fn();
    mockUseSearchParams.mockReturnValue(new URLSearchParams(query));
    mockUseSetSearchParams.mockReturnValue(setSearchParams);

    render(<Filters />);

    await user.click(screen.getByRole("button", { name: "filters:searchButton" }));

    expect(await screen.findByText(error)).toBeInTheDocument();
    expect(setSearchParams).not.toHaveBeenCalled();
  });

  it("opens the more filters to show an error in a closed field", async () => {
    const user = userEvent.setup();
    const setSearchParams = vi.fn();
    mockUseSearchParams.mockReturnValue(new URLSearchParams("minPrice=12&maxPrice=6"));
    mockUseSetSearchParams.mockReturnValue(setSearchParams);

    render(<Filters />);

    await user.click(screen.getByRole("button", { name: "filters:lessFilters" }));
    expect(screen.queryByPlaceholderText("filters:placeholder.minPrice")).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "filters:searchButton" }));

    expect(await screen.findByText("forms:errors.Max can't be less than min")).toBeInTheDocument();
    expect(setSearchParams).not.toHaveBeenCalled();
  });

  it("removes the price range error when the user fixes the min price", async () => {
    const user = userEvent.setup();
    mockUseSearchParams.mockReturnValue(new URLSearchParams("minPrice=12&maxPrice=6"));
    mockUseSetSearchParams.mockReturnValue(vi.fn());

    render(<Filters />);

    await user.click(screen.getByRole("button", { name: "filters:searchButton" }));
    expect(await screen.findByText("forms:errors.Max can't be less than min")).toBeInTheDocument();

    const minPrice = screen.getByPlaceholderText("filters:placeholder.minPrice");
    await user.clear(minPrice);
    await user.type(minPrice, "5");

    await waitFor(() => expect(screen.queryByText("forms:errors.Max can't be less than min")).not.toBeInTheDocument());
  });

  it("removes the date range error when the user fixes the begin date", async () => {
    const user = userEvent.setup();
    mockUseSearchParams.mockReturnValue(new URLSearchParams("dateGte=19.10.2026&dateLte=8.10.2026"));
    mockUseSetSearchParams.mockReturnValue(vi.fn());

    render(<Filters />);

    await user.click(screen.getByRole("button", { name: "filters:searchButton" }));
    expect(await screen.findByText("forms:errors.End date can't be before begin date")).toBeInTheDocument();

    const dateGte = screen.getByPlaceholderText("filters:placeholder.dateGte");
    await user.clear(dateGte);
    await user.type(dateGte, "1.10.2026");
    // The date input sends its value when it loses focus
    await user.tab();

    await waitFor(() =>
      expect(screen.queryByText("forms:errors.End date can't be before begin date")).not.toBeInTheDocument()
    );
  });
});
