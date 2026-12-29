import { render, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, test, expect, vi, afterEach, beforeEach } from "vitest";
import { selectOption } from "@test/test.utils";
import { SeasonalSearchForm } from "./SeasonalSearchForm";
import type { SeasonalSearchFormProps } from "./SeasonalSearchForm";

const { mockedRouterReplace, useRouter } = vi.hoisted(() => {
  const mockedRouterReplace = vi.fn();
  return {
    useRouter: () => ({
      replace: mockedRouterReplace,
      query: "",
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

vi.mock("next/navigation", () => ({
  useSearchParams,
}));

vi.mock("next/router", () => ({
  useRouter,
}));

function constructOption(label: string, value: number) {
  return Array.from({ length: value })
    .map((_, i) => i + 1)
    .map((i) => ({
      value: i,
      label: `${label} ${i}`,
    }));
}
function constructOptions({
  nReservationUnitTypeOptions = 6,
  nPurposeOptions = 5,
  nUnitOptions = 8,
} = {}): SeasonalSearchFormProps["options"] {
  return {
    reservationUnitTypes: constructOption("reservationUnitTypes", nReservationUnitTypeOptions),
    intendedUses: constructOption("intendedUses", nPurposeOptions),
    units: constructOption("units", nUnitOptions),
  } as const;
}

function customRender({
  options = constructOptions(),
  handleSearch = vi.fn(),
  isLoading = false,
}: Partial<SeasonalSearchFormProps> = {}) {
  return render(<SeasonalSearchForm options={options} handleSearch={handleSearch} isLoading={isLoading} />);
}

beforeEach(() => {
  mockedSearchParams.mockReturnValue(new URLSearchParams());
});

afterEach(() => {
  vi.resetAllMocks();
});

describe("SeasonalSearchForm", () => {
  test("should render empty search form", () => {
    const view = customRender();
    const searchButton = view.getByRole("button", {
      name: "searchForm:searchButton",
    });
    expect(searchButton).toBeInTheDocument();
    expect(searchButton).not.toBeDisabled();
  });

  test("should be disabled while loading", () => {
    const view = customRender({ isLoading: true });
    const searchButton = view.getByRole("button", {
      name: "searchForm:searchButton",
    });
    expect(searchButton).toBeDisabled();
  });

  test("should search (update query params) on submit", async () => {
    const handleSearch = vi.fn();
    const options = constructOptions();
    const view = customRender({ options, handleSearch });
    const user = userEvent.setup();
    const selected = options.intendedUses[0] ?? { label: "", value: 0 };
    await selectOption(view, "searchForm:labels.intendedUses", selected.label);
    expect(handleSearch).toHaveBeenCalledTimes(0);
    const searchButton = view.getByRole("button", {
      name: "searchForm:searchButton",
    });
    expect(searchButton).toBeInTheDocument();
    await user.click(searchButton);
    expect(handleSearch).toHaveBeenCalledTimes(1);
  });

  test.for([{ key: "intendedUses" }, { key: "reservationUnitTypes" }, { key: "units" }] as const)(
    "should disable %key select if no options are available",
    ({ key }) => {
      const options = { ...constructOptions() };
      options[key] = [];
      const view = customRender({ options });
      const button = view.getByLabelText(`searchForm:labels.${key}`, {
        selector: "button",
      });
      expect(button).toBeInTheDocument();
      // HDS doesn't actually disable the select in DOM, but sets aria-disabled
      expect(button).toHaveAttribute("aria-disabled", "true");
    }
  );

  test("should preselect based on query params", () => {
    const options = constructOptions();
    const selected = options.intendedUses[0] ?? { label: "", value: 0 };
    const params = new URLSearchParams();
    params.set("intendedUses", selected.value.toString());
    mockedSearchParams.mockReturnValue(params);
    const view = customRender({ options });
    const label = "searchForm:labels.intendedUses";
    const button = view.getByLabelText(label, {
      selector: "button",
    });
    expect(within(button).getByText(selected.label)).toBeInTheDocument();
  });

  test("allow input text search but dont search automatically", async () => {
    const user = userEvent.setup();
    const handleSearch = vi.fn();
    const view = customRender({ handleSearch });
    const searchLabel = "searchForm:labels.textSearch";
    const searchValue = "foobar";
    expect(view.getByLabelText(searchLabel)).toBeInTheDocument();
    await user.type(view.getByLabelText(searchLabel), searchValue);
    expect(handleSearch).toHaveBeenCalledTimes(0);
    const searchButton = view.getByRole("button", {
      name: "searchForm:searchButton",
    });
    expect(searchButton).toBeInTheDocument();
    await user.click(searchButton);
    expect(handleSearch).toHaveBeenCalledTimes(1);
  });

  test("allow select reservation unit type but dont search automatically", async () => {
    const user = userEvent.setup();
    const handleSearch = vi.fn();
    const view = customRender({ handleSearch });
    const listboxLabel = "searchForm:labels.reservationUnitTypes";
    const optionLabel = "reservationUnitTypes 1";
    await selectOption(view, listboxLabel, optionLabel);
    expect(handleSearch).toHaveBeenCalledTimes(0);
    const searchButton = view.getByRole("button", {
      name: "searchForm:searchButton",
    });
    expect(searchButton).toBeInTheDocument();
    await user.click(searchButton);
    expect(handleSearch).toHaveBeenCalledTimes(1);
  });

  test.for([
    // the test setup adds the arguments of t to the key
    { value: "0", error: 'forms:minNumPersons {"minValue":1}' },
    { value: "2.5", error: 'forms:integerNumPersons {"minValue":1}' },
  ])("should not search if persons allowed is $value", async ({ value, error }) => {
    // a URL value is not blocked by the key and paste handlers
    mockedSearchParams.mockReturnValue(new URLSearchParams({ personsAllowed: value }));
    const user = userEvent.setup();
    const handleSearch = vi.fn();
    const view = customRender({ handleSearch });
    await user.click(view.getByRole("button", { name: "searchForm:searchButton" }));
    expect(handleSearch).not.toHaveBeenCalled();
    expect(await view.findByText(error)).toBeInTheDocument();
  });

  test("should search with a whole number of persons", async () => {
    mockedSearchParams.mockReturnValue(new URLSearchParams({ personsAllowed: "12" }));
    const user = userEvent.setup();
    const handleSearch = vi.fn();
    const view = customRender({ handleSearch });
    await user.click(view.getByRole("button", { name: "searchForm:searchButton" }));
    expect(handleSearch).toHaveBeenCalledWith(expect.objectContaining({ personsAllowed: 12 }));
  });
});

// Tags are based on the search params, but submit search operates on a callback
describe("Tags should modify search params", () => {
  test("no tags should be visible by default", () => {
    const handleSearch = vi.fn();
    const view = customRender({ handleSearch });
    const tags = view.getByTestId("search-form__filter--tags");
    expect(tags).toBeInTheDocument();
    expect(tags.children).toHaveLength(0);
  });

  test("query params should be shown as tags", () => {
    const handleSearch = vi.fn();
    const params = new URLSearchParams();
    const options = constructOptions();
    const selected = options.intendedUses[0] ?? { label: "", value: 0 };
    params.set("intendedUses", selected.value.toString());
    mockedSearchParams.mockReturnValue(params);
    const view = customRender({ options, handleSearch });
    const tags = view.getByTestId("search-form__filter--tags");
    expect(tags).toBeInTheDocument();
    // check that we have one tag + the clear all button
    expect(tags.children).toHaveLength(2);
    expect(within(tags).getByText("common:clear")).toBeInTheDocument();
    expect(within(tags).getByText(`intendedUses ${selected.value}`)).toBeInTheDocument();
  });

  test.for([{ key: "intendedUses" }, { key: "reservationUnitTypes" }, { key: "units" }] as const)(
    "multiple tags for same option should be visible $key",
    ({ key }) => {
      const handleSearch = vi.fn();
      const options = constructOptions();
      const list = options[key];
      const params = new URLSearchParams();
      const selected1 = list[0];
      const selected2 = list[1];
      if (selected1 == null || selected2 == null) {
        throw new Error("No second option found");
      }
      params.append(key, selected1.value.toString());
      params.append(key, selected2.value.toString());
      mockedSearchParams.mockReturnValue(params);
      const view = customRender({ options, handleSearch });
      const tags = view.getByTestId("search-form__filter--tags");
      expect(tags).toBeInTheDocument();
      // check that we have one tag + the clear all button
      expect(within(tags).getByText("common:clear")).toBeInTheDocument();
      expect(within(tags).getByText(`${key} ${selected1.value}`)).toBeInTheDocument();
      expect(within(tags).getByText(`${key} ${selected2.value}`)).toBeInTheDocument();
    }
  );

  test("multiple tags for different options should be visible", () => {
    const handleSearch = vi.fn();
    const params = new URLSearchParams();
    const options = constructOptions();
    const selected1 = options.intendedUses[0];
    const selected2 = options.reservationUnitTypes[1];
    if (selected1 == null || selected2 == null) {
      throw new Error("No option found");
    }
    params.append("intendedUses", selected1.value.toString());
    params.append("reservationUnitTypes", selected2.value.toString());
    mockedSearchParams.mockReturnValue(params);
    const view = customRender({ options, handleSearch });
    const tags = view.getByTestId("search-form__filter--tags");
    expect(tags).toBeInTheDocument();
    // check that we have one tag + the clear all button
    expect(tags.children).toHaveLength(3);
    expect(within(tags).getByText("common:clear")).toBeInTheDocument();
    expect(within(tags).getByText(`intendedUses ${selected1.value}`)).toBeInTheDocument();
    expect(within(tags).getByText(`reservationUnitTypes ${selected2.value}`)).toBeInTheDocument();
  });

  test("tags should be removable", async () => {
    const user = userEvent.setup();
    const handleSearch = vi.fn();
    const params = new URLSearchParams();
    const options = constructOptions();
    const selected = options.intendedUses[0];
    const selected2 = options.intendedUses[1];
    if (selected == null || selected2 == null) {
      throw new Error("No option found");
    }
    params.append("intendedUses", selected.value.toString());
    params.append("intendedUses", selected2.value.toString());
    mockedSearchParams.mockReturnValue(params);
    const view = customRender({ options, handleSearch });
    const tags = view.getByTestId("search-form__filter--tags");
    expect(tags).toBeInTheDocument();
    // check that we have one tag + the clear all button
    expect(tags.children).toHaveLength(3);
    expect(within(tags).getByText("common:clear")).toBeInTheDocument();
    const tagButtonList = within(tags).getAllByRole("button", {
      name: 'searchForm:removeFilter {"value":"intendedUses 1"}',
    });
    const removeButton = tagButtonList[0];
    if (!removeButton) {
      throw new Error("No remove button found");
    }
    expect(removeButton).toBeInTheDocument();
    expect(removeButton).toHaveTextContent(`intendedUses ${selected.value}`);
    await user.click(removeButton);
    expect(mockedRouterReplace).toHaveBeenCalledTimes(1);
    // check we only removed the first tag
    expect(mockedRouterReplace).toHaveBeenCalledWith({ query: "intendedUses=2" }, undefined, {
      scroll: false,
      shallow: true,
    });
  });

  test("all tags should be clearable at once", async () => {
    const user = userEvent.setup();
    const handleSearch = vi.fn();
    const params = new URLSearchParams();
    const options = constructOptions();
    const selected = options.intendedUses[0] ?? { label: "", value: 0 };
    const selected2 = options.intendedUses[1] ?? { label: "", value: 0 };
    params.append("intendedUses", selected.value.toString());
    params.append("intendedUses", selected2.value.toString());
    mockedSearchParams.mockReturnValue(params);
    const view = customRender({ options, handleSearch });
    const tags = view.getByTestId("search-form__filter--tags");
    expect(tags).toBeInTheDocument();
    const resetButton = within(tags).getByRole("button", {
      name: "common:clear",
    });
    expect(resetButton).toBeInTheDocument();
    await user.click(resetButton);
    expect(mockedRouterReplace).toHaveBeenCalledTimes(1);
    expect(mockedRouterReplace).toHaveBeenCalledWith({ query: "" }, undefined, {
      scroll: false,
      shallow: true,
    });
  });
});
