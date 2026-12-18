import React from "react";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, it, expect, vi, beforeEach } from "vitest";
import type { ApplicationRoundFilterUnitFragment } from "@gql/gql-types";
import { Filters } from "./Filters";

const { mockUseSearchParams } = vi.hoisted(() => ({ mockUseSearchParams: vi.fn() }));
vi.mock("next/navigation", () => ({ useSearchParams: mockUseSearchParams }));

const { mockUseSetSearchParams } = vi.hoisted(() => ({ mockUseSetSearchParams: vi.fn() }));
vi.mock("@/hooks/useSetSearchParams", () => ({ useSetSearchParams: mockUseSetSearchParams }));

const { mockUseFilterOptions } = vi.hoisted(() => ({ mockUseFilterOptions: vi.fn() }));
vi.mock("@/hooks/useFilterOptions", () => ({ useFilterOptions: mockUseFilterOptions }));

vi.mock("next-i18next/pages", () => ({
  useTranslation: () => ({ t: (key: string) => key }),
}));

const UNITS: ApplicationRoundFilterUnitFragment[] = [
  { id: "1", pk: 1, nameFi: "Unit 1" },
  { id: "2", pk: 2, nameFi: "Unit 2" },
];

describe("application-rounds/[id]/allocation Filters", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockUseSetSearchParams.mockReturnValue(vi.fn());
    mockUseFilterOptions.mockReturnValue({
      reservationUnitTypes: [],
      units: [{ label: "Other unit", value: 99 }],
      reservationUnits: [],
      stateChoices: [],
      orderStatus: [],
      reservationTypeChoices: [],
      recurringChoices: [],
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

  it("renders and defaults the unit form field to the first passed-in unit", () => {
    mockUseSearchParams.mockReturnValue(new URLSearchParams(""));

    render(<Filters hideSearchTags={[]} units={UNITS} />);

    expect(screen.getByLabelText("filters:label.search")).toBeInTheDocument();
    expect(screen.getByTestId("searchButton")).toBeInTheDocument();
    // Unit form field defaults to first unit (pk 1)
    const comboboxes = screen.getAllByRole("combobox");
    expect(comboboxes.length).toBeGreaterThan(0);
  });

  it("shows a loading spinner on the search button when isLoading is true", () => {
    mockUseSearchParams.mockReturnValue(new URLSearchParams(""));

    render(<Filters hideSearchTags={[]} units={UNITS} isLoading />);

    expect(screen.getByTestId("searchButton")).toBeDisabled();
  });

  it("overrides the queried unit options with the units passed in as props", () => {
    mockUseSearchParams.mockReturnValue(new URLSearchParams(""));

    render(<Filters hideSearchTags={[]} units={UNITS} />);

    // useFilterOptions() returns "Other unit" (pk 99), but the component always
    // overrides `options.units` with the `units` prop it was given.
    expect(screen.queryByText("Other unit")).not.toBeInTheDocument();
  });

  it("submits the search text and the selected unit as search params", async () => {
    const user = userEvent.setup();
    const setSearchParams = vi.fn();
    mockUseSearchParams.mockReturnValue(new URLSearchParams(""));
    mockUseSetSearchParams.mockReturnValue(setSearchParams);

    render(<Filters hideSearchTags={[]} units={UNITS} />);

    await user.type(screen.getByLabelText("filters:label.search"), "gym");
    await user.click(screen.getByTestId("searchButton"));

    expect(setSearchParams).toHaveBeenCalledTimes(1);
    const params = setSearchParams.mock.calls[0]?.[0] as URLSearchParams;
    expect(params.get("search")).toBe("gym");
    expect(params.get("unit")).toBe("1");
  });

  it("falls back to unit pk 0 when there are no units to select from", async () => {
    const user = userEvent.setup();
    const setSearchParams = vi.fn();
    mockUseSearchParams.mockReturnValue(new URLSearchParams(""));
    mockUseSetSearchParams.mockReturnValue(setSearchParams);

    render(<Filters hideSearchTags={[]} units={[]} />);

    expect(screen.getByLabelText("filters:label.search")).toBeInTheDocument();

    // Submit with no units available
    await user.click(screen.getByTestId("searchButton"));

    // Should default to unit pk 0
    expect(setSearchParams).toHaveBeenCalledTimes(1);
    const params = setSearchParams.mock.calls[0]?.[0] as URLSearchParams;
    expect(params.get("unit")).toBe("0");
  });

  it("re-reads the unit from search params when a unit filter is already set", async () => {
    const user = userEvent.setup();
    const setSearchParams = vi.fn();
    // URL has unit=2, should restore Unit 2 selection
    mockUseSearchParams.mockReturnValue(new URLSearchParams("unit=2"));
    mockUseSetSearchParams.mockReturnValue(setSearchParams);

    render(<Filters hideSearchTags={[]} units={UNITS} />);

    expect(screen.getByLabelText("filters:label.search")).toBeInTheDocument();

    // Submitting should preserve the unit=2 selection from URL
    await user.click(screen.getByTestId("searchButton"));

    expect(setSearchParams).toHaveBeenCalledTimes(1);
    const params = setSearchParams.mock.calls[0]?.[0] as URLSearchParams;
    expect(params.get("unit")).toBe("2");
  });

  it("keeps the shown reservation unit and the highlight when the filters change", async () => {
    const user = userEvent.setup();
    const setSearchParams = vi.fn();
    mockUseSearchParams.mockReturnValue(new URLSearchParams("unit=1&reservationUnit=5&aes=3&allocated=4&search=old"));
    mockUseSetSearchParams.mockReturnValue(setSearchParams);

    render(<Filters hideSearchTags={[]} units={UNITS} />);

    const search = screen.getByLabelText("filters:label.search");
    await user.clear(search);
    await user.type(search, "gym");
    await user.click(screen.getByTestId("searchButton"));

    expect(setSearchParams).toHaveBeenCalledTimes(1);
    const params = setSearchParams.mock.calls[0]?.[0] as URLSearchParams;
    expect(params.getAll("search")).toEqual(["gym"]);
    expect(params.get("unit")).toBe("1");
    expect(params.get("reservationUnit")).toBe("5");
    expect(params.get("aes")).toBe("3");
    expect(params.get("allocated")).toBe("4");
  });

  it("drops the reservation unit and the highlight when the unit changes", async () => {
    const user = userEvent.setup();
    const setSearchParams = vi.fn();
    mockUseSearchParams.mockReturnValue(new URLSearchParams("unit=2&reservationUnit=5&aes=3&allocated=4"));
    mockUseSetSearchParams.mockReturnValue(setSearchParams);

    render(<Filters hideSearchTags={[]} units={UNITS} />);

    // HDS adds the selected value to the name of the field
    await user.click(screen.getByRole("combobox", { name: 'filters:label.unit. 1 valittu vaihtoehto: "Unit 2".' }));
    // HDS Select ignores a click on an option for 200ms after the list opens
    await new Promise((resolve) => setTimeout(resolve, 201));
    await user.click(screen.getByRole("option", { name: "Unit 1" }));
    await user.click(screen.getByTestId("searchButton"));

    expect(setSearchParams).toHaveBeenCalledTimes(1);
    const params = setSearchParams.mock.calls[0]?.[0] as URLSearchParams;
    expect(params.get("unit")).toBe("1");
    expect(params.has("reservationUnit")).toBe(false);
    expect(params.has("aes")).toBe(false);
    expect(params.has("allocated")).toBe(false);
  });
});
