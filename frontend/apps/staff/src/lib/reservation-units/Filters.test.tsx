import React from "react";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, it, expect, vi, beforeEach } from "vitest";
import type { TagOptionsList } from "@/modules/search";
import { Filters } from "./Filters";

const { mockUseSearchParams } = vi.hoisted(() => ({ mockUseSearchParams: vi.fn() }));
vi.mock("next/navigation", () => ({ useSearchParams: mockUseSearchParams }));

const { mockUseSetSearchParams } = vi.hoisted(() => ({ mockUseSetSearchParams: vi.fn() }));
vi.mock("@/hooks/useSetSearchParams", () => ({ useSetSearchParams: mockUseSetSearchParams }));

vi.mock("next-i18next/pages", () => ({
  useTranslation: () => ({ t: (key: string) => key }),
}));

const EMPTY_OPTIONS: TagOptionsList = {
  units: [],
  equipments: [],
  intendedUses: [],
  reservationPurposes: [],
  reservationUnitTypes: [{ label: "Type A", value: 1 }],
  ageGroups: [],
  municipalities: [],
  stateChoices: [],
  reservationUnits: [],
  unitGroups: [{ label: "Group A", value: 1 }],
  reservationUnitStates: [],
  priorityChoices: [],
  orderChoices: [],
  orderStatus: [],
  reservationTypeChoices: [],
  recurringChoices: [],
  reserveeTypes: [],
};

describe("reservation-units Filters", () => {
  const onChangedCriteria = vi.fn();

  beforeEach(() => {
    vi.clearAllMocks();
    mockUseSetSearchParams.mockReturnValue(vi.fn());
  });

  it("renders the filter fields and calls onChangedCriteria on mount", () => {
    mockUseSearchParams.mockReturnValue(new URLSearchParams(""));

    render(<Filters options={EMPTY_OPTIONS} onChangedCriteria={onChangedCriteria} />);

    expect(screen.getByLabelText("filters:label.reservationUnit")).toBeInTheDocument();
    expect(onChangedCriteria).toHaveBeenCalled();
  });

  it("keeps the more filters closed without a value in them", () => {
    mockUseSearchParams.mockReturnValue(new URLSearchParams(""));

    render(<Filters options={EMPTY_OPTIONS} onChangedCriteria={onChangedCriteria} />);

    expect(screen.getByRole("button", { name: "filters:moreFilters" })).toBeInTheDocument();
    expect(screen.queryByPlaceholderText("filters:placeholder.maxPersonsGte")).not.toBeInTheDocument();
  });

  it("opens the more filters with a unit group in the search params", () => {
    mockUseSearchParams.mockReturnValue(new URLSearchParams("unitGroup=1"));

    render(<Filters options={EMPTY_OPTIONS} onChangedCriteria={onChangedCriteria} />);

    expect(screen.getByRole("button", { name: "filters:lessFilters" })).toBeInTheDocument();
    expect(screen.getByPlaceholderText("filters:placeholder.maxPersonsGte")).toBeInTheDocument();
  });

  it("populates the search field from the search param", () => {
    mockUseSearchParams.mockReturnValue(new URLSearchParams("search=pool"));

    render(<Filters options={EMPTY_OPTIONS} onChangedCriteria={onChangedCriteria} />);

    expect(screen.getByLabelText("filters:label.reservationUnit")).toHaveValue("pool");
  });

  it("submits the search text as a search param", async () => {
    const user = userEvent.setup();
    const setSearchParams = vi.fn();
    mockUseSearchParams.mockReturnValue(new URLSearchParams(""));
    mockUseSetSearchParams.mockReturnValue(setSearchParams);

    render(<Filters options={EMPTY_OPTIONS} onChangedCriteria={onChangedCriteria} />);

    await user.type(screen.getByLabelText("filters:label.reservationUnit"), "sauna");
    await user.click(screen.getByRole("button", { name: "filters:searchButton" }));

    expect(setSearchParams).toHaveBeenCalledTimes(1);
    const params = setSearchParams.mock.calls[0]?.[0] as URLSearchParams;
    expect(params.get("search")).toBe("sauna");
  });

  it("blocks the decimal separators in the number of persons", async () => {
    const user = userEvent.setup();
    const setSearchParams = vi.fn();
    mockUseSearchParams.mockReturnValue(new URLSearchParams(""));
    mockUseSetSearchParams.mockReturnValue(setSearchParams);

    render(<Filters options={EMPTY_OPTIONS} onChangedCriteria={onChangedCriteria} />);

    await user.click(screen.getByRole("button", { name: "filters:moreFilters" }));
    const input = screen.getByPlaceholderText("filters:placeholder.maxPersonsGte");
    await user.type(input, "1.5,2");
    expect(input).toHaveValue(152);
    await user.click(screen.getByRole("button", { name: "filters:searchButton" }));

    expect(setSearchParams).toHaveBeenCalledTimes(1);
    const params = setSearchParams.mock.calls[0]?.[0] as URLSearchParams;
    expect(params.get("maxPersonsGte")).toBe("152");
  });

  it.for([{ query: "maxPersonsGte=20&maxPersonsLte=10" }, { query: "surfaceAreaGte=100&surfaceAreaLte=50" }])(
    "does not search with $query",
    async ({ query }) => {
      const user = userEvent.setup();
      const setSearchParams = vi.fn();
      mockUseSearchParams.mockReturnValue(new URLSearchParams(query));
      mockUseSetSearchParams.mockReturnValue(setSearchParams);

      render(<Filters options={EMPTY_OPTIONS} onChangedCriteria={onChangedCriteria} />);

      await user.click(screen.getByRole("button", { name: "filters:searchButton" }));

      expect(await screen.findByText("forms:errors.Max can't be less than min")).toBeInTheDocument();
      expect(setSearchParams).not.toHaveBeenCalled();
    }
  );
});
