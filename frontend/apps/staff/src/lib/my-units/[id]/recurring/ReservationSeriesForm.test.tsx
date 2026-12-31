import React from "react";
import { MockedProvider } from "@apollo/client/testing";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { addDays } from "date-fns";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import type { InMemoryCache } from "@apollo/client";
import type { MockedResponse } from "@apollo/client/testing";
import { formatDate } from "ui/src/modules/date-utils";
import { Weekday } from "@gql/gql-types";
import {
  createCacheWithCurrentUser,
  createGraphQLMocks,
  createNotReservableSeriesMock,
  createReservationUnits,
  mondayMorningReservationList,
  YEAR,
} from "./__test__/mocks";
import { ReservationSeriesForm } from "./ReservationSeriesForm";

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

const { useRouter } = vi.hoisted(() => {
  const mockedRouterReplace = vi.fn();
  mockedSearchParams.mockReturnValue(new URLSearchParams());
  const query = {
    id: "1",
  };
  return {
    useRouter: () => ({
      replace: mockedRouterReplace,
      query,
    }),
  };
});

vi.mock("next/router", () => ({
  useRouter,
}));

const DEFAULT_DATES = {
  begin: new Date(YEAR, 0, 1),
  end: new Date(YEAR, 12, 31),
};

function customRender(
  props: {
    begin: Date;
    end: Date;
  } = DEFAULT_DATES,
  { extraMockList = [], cache }: { extraMockList?: MockedResponse[]; cache?: InMemoryCache } = {}
) {
  const mocks = [...createGraphQLMocks(props), ...extraMockList];
  const reservationUnitOptionList = createReservationUnits().map((unit) => ({
    label: unit.nameFi ?? "",
    value: unit.pk ?? 0,
  }));
  return render(
    <MockedProvider
      mocks={mocks}
      cache={cache}
      // Bypass the cache. Setting the cache to InMemoryCache is not enough.
      // A fetchPolicy in a query overrides this default.
      defaultOptions={{
        watchQuery: { fetchPolicy: "no-cache" },
        query: { fetchPolicy: "no-cache" },
        mutate: { fetchPolicy: "no-cache" },
      }}
    >
      <ReservationSeriesForm reservationUnitOptions={reservationUnitOptionList} unitPk={1} />
    </MockedProvider>
  );
}

const getReservationUnitButton = () => {
  // Find and click the button so the listbox is visible
  const button = screen.getByLabelText(/filters:label.reservationUnit/, {
    selector: "button",
  });
  expect(button).toBeInTheDocument();
  return button;
};

beforeEach(() => {
  vi.useFakeTimers({
    now: new Date(2024, 0, 1, 0, 0, 0),
  });
});
afterEach(() => {
  vi.runOnlyPendingTimers();
  vi.useRealTimers();
});

test("Render recurring reservation form with all but unit field disabled", async () => {
  const view = customRender();
  const user = userEvent.setup({
    advanceTimers: vi.advanceTimersByTime.bind(vi),
  });

  const reservationUnitSelectLabel = await screen.findByText("filters:label.reservationUnit");
  expect(reservationUnitSelectLabel).toBeDefined();

  const button = getReservationUnitButton();
  await user.click(button);
  expect(button).not.toBeRequired();

  const listbox = view.getByRole("listbox");

  const unitList = createReservationUnits();
  const name1 = unitList[0]?.nameFi;
  const name2 = unitList[1]?.nameFi;
  if (name1 == null || name2 == null) {
    throw new Error("Reservation unit names not defined");
  }
  expect(name1).toBeDefined();
  expect(name2).toBeDefined();
  expect(listbox).toBeInTheDocument();
  expect(within(listbox).getByText(name1)).toBeInTheDocument();
  expect(within(listbox).getByText(name2)).toBeInTheDocument();

  const selectorFieldList = ["repeatPattern"];
  for (const field of selectorFieldList) {
    const element = view.getByRole("combobox", { name: new RegExp(field) });
    expect(element).toBeInTheDocument();
    expect(element).toHaveAttribute("aria-disabled", "true");
  }
  const dateFieldList = ["startingDate", "endingDate"];
  for (const field of dateFieldList) {
    const labelElement = view.getByRole("textbox", { name: new RegExp(field) });
    expect(labelElement).toBeInTheDocument();
    expect(labelElement).toBeDisabled();
  }

  const submitButton = await screen.findByRole("button", {
    name: "common:reserve",
  });
  expect(submitButton).toBeDefined();

  const cancelButton = await screen.findByRole("link", {
    name: "common:cancel",
  });
  expect(cancelButton).toBeDefined();
  expect(cancelButton).toBeInTheDocument();
  expect(cancelButton).not.toBeDisabled();
});

test.todo("Selecting unit should replace url params with reservation unit id");

describe("With unit selected", () => {
  beforeEach(() => {
    const params = new URLSearchParams();
    params.set("reservationUnit", Number(1).toString());
    mockedSearchParams.mockReturnValue(params);
  });

  test("allows input to other mandatory fields", async () => {
    const view = customRender();

    await waitForFormToBeEnabled();

    const labelElement = view.getByRole("combobox", { name: new RegExp(/repeatPattern/) });
    expect(labelElement).toBeInTheDocument();
    expect(labelElement).not.toBeDisabled();

    const dateFieldList = ["startingDate", "endingDate"];
    for (const field of dateFieldList) {
      const labelElement = view.getByRole("textbox", { name: new RegExp(field) });
      expect(labelElement).toBeInTheDocument();
      expect(labelElement).not.toBeDisabled();
    }
  });

  test("Submit is disabled if all mandatory fields are not set", async () => {
    customRender();
    await waitForFormToBeEnabled();
    const submit = screen.getByRole("button", { name: "common:reserve" });
    expect(submit).toBeInTheDocument();
    expect(submit).toBeDisabled();
  });

  test("Form has meta when reservation unit is selected.", async () => {
    const view = customRender();
    const user = userEvent.setup({
      advanceTimers: vi.advanceTimersByTime.bind(vi),
    });

    await waitForFormToBeEnabled();

    const typeStaff = view.getByLabelText(/STAFF/);
    expect(typeStaff).toBeInTheDocument();
    const typeClosed = view.getByLabelText(/BLOCKED/);
    expect(typeClosed).toBeInTheDocument();
    const typeBehalf = view.getByLabelText(/BEHALF/);
    expect(typeBehalf).toBeInTheDocument();

    await user.click(typeBehalf);

    // One meta field is enough to test the logic of this form. The meta fields have their own tests.
    const metaView = view.getByTestId("reservation__form--reservee-info");
    expect(metaView).toBeInTheDocument();
    const emailInput = await within(metaView).findByLabelText(/reserveeEmail/);
    expect(emailInput).toBeInTheDocument();
  });
});

test("Form doesn't have meta without a reservation unit.", () => {
  customRender();
  // Reverse of meta field exists check
  const emailInput = screen.queryByLabelText(/reserveeEmail/);
  expect(emailInput).not.toBeInTheDocument();
});

test("Form is disabled if it's not filled", () => {
  const view = customRender();
  const submit = view.getByRole("button", { name: /common:reserve/ });
  expect(submit).toBeInTheDocument();
  expect(submit).toBeDisabled();
});

describe("Filling the form", () => {
  beforeEach(() => {
    const params = new URLSearchParams();
    params.set("reservationUnit", Number(1).toString());
    mockedSearchParams.mockReturnValue(params);
  });
  async function fillForm({
    begin,
    end,
    weekday,
  }: {
    // FI time format for keyboard input
    begin: string;
    end: string;
    weekday: Weekday;
  }) {
    const user = userEvent.setup({
      advanceTimers: vi.advanceTimersByTime.bind(vi),
    });

    await waitForFormToBeEnabled();

    const startDateLabel = screen.getByRole("textbox", {
      name: /common:startingDate/,
    });
    expect(startDateLabel).not.toBeDisabled();
    await user.click(startDateLabel);
    await user.keyboard(begin);
    expect(startDateLabel).toHaveValue(begin);

    await user.tab();
    await user.tab();
    await user.keyboard(end);
    const endDateLabel = screen.getByRole("textbox", {
      name: /common:endingDate/,
    });
    expect(endDateLabel).toHaveValue(end);

    await user.tab();
    await user.tab();
    // Use default value: "weekly"
    await user.tab();

    await user.keyboard("10");
    await user.keyboard("00");
    await user.tab();

    // Label selectors do not work for these HDS components.
    const startTime = screen.getByTestId("recurring-reservation-start-time");
    expect(startTime).toBeInTheDocument();
    expect(startTime).toHaveValue("10:00");

    await user.keyboard("11");
    await user.keyboard("00");
    await user.tab();
    const endTime = screen.getByTestId("recurring-reservation-end-time");
    expect(endTime).toBeInTheDocument();
    expect(endTime).toHaveValue("11:00");

    const button = screen.getByRole("button", {
      name: `translation:dayShort.${weekday}`,
    });
    expect(button).toBeInTheDocument();
    await user.click(button);

    // The component marks a selected day with a class, not with a checked state. So toBeChecked does not work.
    expect(button.getAttribute("class")).toContain("active");
  }

  test("Form can't be submitted without reservation type selection", async () => {
    const begin = new Date(YEAR, 5, 1);
    const end = addDays(begin, 30);
    const view = customRender({ begin, end });
    await fillForm({
      begin: formatDate(begin),
      end: formatDate(end),
      weekday: Weekday.Tuesday,
    });
    const user = userEvent.setup({
      advanceTimers: vi.advanceTimersByTime.bind(vi),
    });

    const submit = view.getByRole("button", { name: /common:reserve/ });
    expect(submit).toBeInTheDocument();
    expect(submit).not.toBeDisabled();
    await user.click(submit);
    await waitFor(() => expect(view.queryByText(/required/i)).toBeInTheDocument());
  }, 20_000);

  test("Form submission without any blocking reservations", async () => {
    const user = userEvent.setup({
      advanceTimers: vi.advanceTimersByTime.bind(vi),
    });
    const begin = new Date(YEAR, 5, 1);
    const end = addDays(begin, 30);
    const view = customRender({ begin, end });
    await fillForm({
      begin: formatDate(begin),
      end: formatDate(end),
      weekday: Weekday.Tuesday,
    });

    const typeStaff = screen.getByLabelText(/STAFF/);
    await user.click(typeStaff);

    const list = view.getByTestId("reservations-list");
    expect(list).toBeInTheDocument();

    const elementList = within(list).getAllByText(/ti (?:\d+\.\d+\.\d+), 10:00-11:00/);
    expect(elementList).toHaveLength(4);
    const overlapList = within(list).queryAllByText(/overlapping/);
    expect(overlapList).toHaveLength(0);

    const submit = screen.getByText(/common:reserve/);
    expect(submit).toBeInTheDocument();
    expect(submit).not.toBeDisabled();
    await user.click(submit);

    expect(view.queryByText(/required/)).not.toBeInTheDocument();
  }, 20_000);

  test("Shows an error when the time is not reservable on some of the days", async () => {
    const user = userEvent.setup({
      advanceTimers: vi.advanceTimersByTime.bind(vi),
    });
    const begin = new Date(YEAR, 5, 1);
    const end = addDays(begin, 30);
    customRender(
      { begin, end },
      { extraMockList: [createNotReservableSeriesMock()], cache: createCacheWithCurrentUser() }
    );
    await fillForm({
      begin: formatDate(begin),
      end: formatDate(end),
      weekday: Weekday.Tuesday,
    });
    await user.click(screen.getByLabelText(/BLOCKED/));

    await user.click(screen.getByRole("button", { name: "common:reserve" }));

    expect(await screen.findByText("myUnits:ReservationSeriesForm.notReservableError")).toBeInTheDocument();
  }, 20_000);

  test("Form submission with a lot of blocking reservations", async () => {
    const begin = new Date(YEAR, 0, 1);
    const end = new Date(YEAR, 11, 31);
    const view = customRender({ begin, end });
    const user = userEvent.setup({
      advanceTimers: vi.advanceTimersByTime.bind(vi),
    });
    await fillForm({
      begin: formatDate(begin),
      end: formatDate(end),
      weekday: Weekday.Monday,
    });

    const typeStaff = screen.getByLabelText(/STAFF/);
    await user.click(typeStaff);

    // Handle 52 / 53 mondays in a year
    let nMondays = 0;
    for (let day = 0; day < 367; day += 1) {
      const isMonday = (d: Date) => d.getDay() === 1;
      const date = new Date(YEAR, 0, day);
      if (date.getFullYear() > YEAR) {
        break;
      }
      if (isMonday(date)) {
        nMondays += 1;
      }
    }

    const list = view.getByTestId("reservations-list");
    expect(list).toBeInTheDocument();
    const elementList = within(list).getAllByText(/ma (?:\d+\.\d+\.\d+), 10:00-11:00/);
    expect(elementList).toHaveLength(nMondays);

    // Can't check the count printed before the list because it's using i18n (would need to modify the TFunction mock)
    const listCountLabel = view.getByText(/ReservationSeriesForm.reservationsList/);
    expect(listCountLabel).toBeInTheDocument();

    const overlapList = within(list).queryAllByText(/overlapping/);
    expect(overlapList).toHaveLength(mondayMorningReservationList.length);
  }, 20_000);

  test("Reservations can be removed and restored", async () => {
    const begin = new Date(YEAR, 5, 1);
    const end = addDays(begin, 30);
    const view = customRender({ begin, end });
    const user = userEvent.setup({
      advanceTimers: vi.advanceTimersByTime.bind(vi),
    });
    await fillForm({
      begin: formatDate(begin),
      end: formatDate(end),
      weekday: Weekday.Tuesday,
    });

    const typeStaff = screen.getByLabelText(/STAFF/);
    await user.click(typeStaff);

    const list = view.getByTestId("reservations-list");
    expect(list).toBeInTheDocument();

    const elementList = within(list).getAllByText(/ti (?:\d+\.\d+\.\d+), 10:00-11:00/);
    expect(elementList).toHaveLength(4);
    const overlapList = within(list).queryAllByText(/overlapping/);
    expect(overlapList).toHaveLength(0);

    const removeButtonList = within(list).queryAllByRole("button");
    expect(removeButtonList).toHaveLength(4);
    for (const b of removeButtonList) {
      expect(b).toHaveTextContent(/common:remove/);
    }

    const testButton = removeButtonList[0];
    if (testButton == null) {
      throw new Error("No remove button found");
    }
    await user.click(testButton);
    await within(list).findByText(/common:restore/);
    const restore = within(list).getByText(/common:restore/);
    expect(within(list).queryAllByText(/common:remove/)).toHaveLength(3);

    await user.click(restore);
    await waitFor(async () => (await within(list).findAllByText(/common:remove/)).length === 4);
  }, 20_000);
});

// This needs a fix to the submission check first.
test.todo("Removed reservations are not included in the mutation");

test.todo("Submit without any valid dates is disabled even though form is fully filled");

test.todo("Form has reservation type selection.");
test.todo("Form submission can bypass required meta field");
test.todo("Cancel button returns to previous page");
test.todo("Succesful form submission calls makes a GQL request");
test.todo("Succesful form submission calls a cb after GQL request");
test.todo("Form can't be submitted if all fields are not defined");
test.todo("If STAFF or BEHALF form shows and requires seriesName");
test.todo("If STAFF or BEHALF form shows metafields");
test.todo("If BLOCKED form has no metafields or seriesName");

// Have to await because of gql query
async function waitForFormToBeEnabled() {
  await waitFor(() => expect(screen.getByLabelText(/ReservationSeriesForm.name/)).toBeInTheDocument());
}
