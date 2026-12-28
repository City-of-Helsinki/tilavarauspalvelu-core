import React from "react";
import { MockedProvider } from "@apollo/client/testing";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { VisibleHours, WeekdayInterval } from "@ui/components/WeeklyPatternCalendar/types";
import {
  ApplicationRoundStatusChoice,
  ApplicationSectionStatusChoice,
  Priority,
  ReservationStartInterval,
  ReserveeType,
  Weekday,
} from "@gql/gql-types";
import { AllocationColumn } from "./AllocationColumn";
import type {
  AllocatedTimeSlotNodeT,
  ReservationUnitOptionNodeT,
  SectionNodeT,
  SuitableTimeRangeNodeT,
} from "./modules/applicationRoundAllocation";
import { SelectedSlotsContextProvider, useSelectedSlots } from "./SelectedSlotsContext";

// The status line counts, so this fake t appends the count when the component passes one.
// Other keys read as their own name, as in the shared test setup.
vi.mock("next-i18next/pages", () => ({
  useTranslation: () => ({
    t: (key: string, params?: { count?: number }) => (params?.count == null ? key : `${key}:${params.count}`),
    i18n: {
      changeLanguage: () => new Promise(() => {}),
      language: "fi",
      exists: () => true,
    },
  }),
  initReactI18next: { type: "3rdParty", init: () => {} },
}));

// Two hours, so the time fields offer a handful of options and not the whole day.
const extent: VisibleHours = { beginMinutes: 10 * 60, endMinutes: 12 * 60 };

const RESERVATION_UNIT = { pk: 1 };

function createOption(overrides: Partial<ReservationUnitOptionNodeT> = {}): ReservationUnitOptionNodeT {
  return {
    pk: 10,
    allocatedTimeSlots: [],
    reservationUnit: {
      pk: RESERVATION_UNIT.pk,
      reservationStartInterval: ReservationStartInterval.Interval_15Minutes,
    },
    ...overrides,
  } as ReservationUnitOptionNodeT;
}

function createSection(overrides: Partial<SectionNodeT> = {}): SectionNodeT {
  return {
    pk: 1,
    name: "Section name",
    status: ApplicationSectionStatusChoice.Unallocated,
    reservationMinDuration: 3600,
    reservationMaxDuration: 3600,
    appliedReservationsPerWeek: 1,
    suitableTimeRanges: [],
    reservationUnitOptions: [createOption()],
    application: {
      pk: 1,
      applicantType: ReserveeType.Individual,
      contactPersonFirstName: "First",
      contactPersonLastName: "Last",
      organisationName: null,
    },
    ...overrides,
  } as SectionNodeT;
}

/** Wants Monday 10:00 to 12:00, so every Selection inside those hours gets a request card from it. */
function createRequesting(pk: number): SectionNodeT {
  const range = {
    dayOfTheWeek: Weekday.Monday,
    beginTime: "10:00:00",
    endTime: "12:00:00",
    priority: Priority.Primary,
  } as SuitableTimeRangeNodeT;

  return createSection({ pk, suitableTimeRanges: [range] });
}

/** Already has Monday 10:00 to 11:00 on this reservation unit, so it gets an allocation card. */
function createAllocated(pk: number): SectionNodeT {
  const slot = {
    pk: 5,
    dayOfTheWeek: Weekday.Monday,
    beginTime: "10:00:00",
    endTime: "11:00:00",
  } as AllocatedTimeSlotNodeT;

  return createSection({
    pk,
    status: ApplicationSectionStatusChoice.Handled,
    reservationUnitOptions: [createOption({ pk: 11, allocatedTimeSlots: [slot] })],
  });
}

/** Shows the Selection the context holds, and writes one the way the grid does. */
function SelectionProbe({ grid }: Readonly<{ grid: WeekdayInterval }>): React.ReactElement {
  const { selection, setSelection } = useSelectedSlots();

  return (
    <>
      <button type="button" onClick={() => setSelection(grid)}>
        {"drag the grid"}
      </button>
      <span data-testid="selection">
        {selection == null ? "none" : `${selection.weekday} ${selection.beginMinutes} ${selection.endMinutes}`}
      </span>
    </>
  );
}

function renderColumn({
  sections: sectionList = [],
  grid = { weekday: Weekday.Monday, beginMinutes: 630, endMinutes: 690 },
}: {
  sections?: SectionNodeT[];
  grid?: WeekdayInterval;
} = {}) {
  return render(
    <MockedProvider mocks={[]}>
      <SelectedSlotsContextProvider reservationUnitPk={RESERVATION_UNIT.pk}>
        <AllocationColumn
          applicationSections={sectionList}
          reservationUnit={RESERVATION_UNIT}
          refetchApplicationEvents={vi.fn()}
          applicationRoundStatus={ApplicationRoundStatusChoice.InAllocation}
          affecting={[]}
          priorityFilter={null}
          extent={extent}
          formId="allocation-form"
        />
        <SelectionProbe grid={grid} />
      </SelectedSlotsContextProvider>
    </MockedProvider>
  );
}

/** The three fields of the form, in the order they are read. */
function formFields(): { weekday: HTMLElement; begin: HTMLElement; end: HTMLElement } {
  const [weekday, begin, end] = screen.getAllByRole("combobox");
  if (weekday == null || begin == null || end == null) {
    throw new Error("Expected the weekday, the begin time and the end time fields");
  }
  return { weekday, begin, end };
}

// HDS Select ignores a click on an option for a short time after the list opens.
const HDS_SELECT_TOGGLE_DEBOUNCE_MS = 200;

async function choose(user: ReturnType<typeof userEvent.setup>, field: HTMLElement, label: string): Promise<void> {
  await user.click(field);
  const option = within(screen.getByRole("listbox")).getByRole("option", { name: label });
  await new Promise((resolve) => setTimeout(resolve, HDS_SELECT_TOGGLE_DEBOUNCE_MS + 1));
  await user.click(option);
}

function statusLine(): HTMLElement {
  return screen.getByRole("status");
}

describe("the allocation form", () => {
  it("is the target of the grid's skip link", () => {
    renderColumn();

    const form = screen.getByRole("group", { name: "allocation:form.legend" });
    expect(form).toHaveAttribute("id", "allocation-form");
    // The link can only move the focus to an element that takes it.
    expect(form).toHaveAttribute("tabindex", "-1");
  });

  it("offers no time until a weekday says which day it is", () => {
    renderColumn();

    const { begin, end } = formFields();
    expect(begin).toHaveAttribute("aria-disabled", "true");
    expect(end).toHaveAttribute("aria-disabled", "true");
  });

  it("makes the same Selection as the grid from a weekday, a begin time and an end time", async () => {
    const user = userEvent.setup();
    const grid: WeekdayInterval = { weekday: Weekday.Monday, beginMinutes: 630, endMinutes: 690 };
    renderColumn({ grid });

    // A weekday alone starts a Selection, so the form needs nothing from the grid.
    await choose(user, formFields().weekday, "translation:dayLong.0");
    expect(screen.getByTestId("selection")).toHaveTextContent(`${Weekday.Monday} 600 615`);

    await choose(user, formFields().begin, "10:30");
    await choose(user, formFields().end, "11:30");

    // Which is what a drag from 10:30 to 11:30 on Monday writes.
    expect(screen.getByTestId("selection")).toHaveTextContent(
      `${grid.weekday} ${grid.beginMinutes} ${grid.endMinutes}`
    );
  });

  it("keeps the times when the weekday changes", async () => {
    const user = userEvent.setup();
    renderColumn();

    await choose(user, formFields().weekday, "translation:dayLong.0");
    await choose(user, formFields().end, "11:00");
    await choose(user, formFields().weekday, "translation:dayLong.2");

    expect(screen.getByTestId("selection")).toHaveTextContent(`${Weekday.Wednesday} 600 660`);
  });

  it("moves the end one step on when the begin time reaches it", async () => {
    const user = userEvent.setup();
    renderColumn();

    await choose(user, formFields().weekday, "translation:dayLong.0");
    await choose(user, formFields().begin, "11:00");

    expect(screen.getByTestId("selection")).toHaveTextContent(`${Weekday.Monday} 660 675`);
  });

  it("states the time and both card counts after a change made in the form", async () => {
    const user = userEvent.setup();
    renderColumn({ sections: [createRequesting(1), createRequesting(2), createAllocated(3)] });

    await choose(user, formFields().weekday, "translation:dayLong.0");
    await choose(user, formFields().begin, "10:30");
    await choose(user, formFields().end, "11:30");

    expect(statusLine()).toHaveTextContent(
      "translation:dayLong.0 10:30–11:30. allocation:form.status.demand:2, allocation:form.status.allocation:1."
    );
  });

  it("keeps the focus in the form after each choice", async () => {
    const user = userEvent.setup();
    renderColumn();

    await choose(user, formFields().weekday, "translation:dayLong.0");
    expect(formFields().weekday).toHaveFocus();

    await choose(user, formFields().begin, "10:30");
    expect(formFields().begin).toHaveFocus();

    await choose(user, formFields().end, "11:30");
    expect(formFields().end).toHaveFocus();
  });

  it("stays quiet when the grid is what changed, because the grid says it itself", async () => {
    const user = userEvent.setup();
    renderColumn({ sections: [createRequesting(1)] });

    await user.click(screen.getByRole("button", { name: /drag the grid/i }));

    expect(screen.getByTestId("selection")).toHaveTextContent(`${Weekday.Monday} 630 690`);
    expect(statusLine()).toBeEmptyDOMElement();
  });

  it("falls quiet again when the grid moves a Selection the form made", async () => {
    const user = userEvent.setup();
    renderColumn({ sections: [createRequesting(1)] });

    await choose(user, formFields().weekday, "translation:dayLong.0");
    expect(statusLine()).not.toBeEmptyDOMElement();

    await user.click(screen.getByRole("button", { name: /drag the grid/i }));

    expect(statusLine()).toBeEmptyDOMElement();
  });
});

describe("a second Allocation on the same day", () => {
  it("offers the free part of a range that already holds an Allocation of the same section", async () => {
    const user = userEvent.setup();
    const allocation = {
      pk: 5,
      dayOfTheWeek: Weekday.Monday,
      beginTime: "10:00:00",
      endTime: "10:30:00",
    } as AllocatedTimeSlotNodeT;
    const section = createSection({
      ...createRequesting(1),
      status: ApplicationSectionStatusChoice.InAllocation,
      appliedReservationsPerWeek: 2,
      reservationUnitOptions: [createOption({ allocatedTimeSlots: [allocation] })],
    });
    renderColumn({ sections: [section], grid: { weekday: Weekday.Monday, beginMinutes: 660, endMinutes: 720 } });

    await user.click(screen.getByRole("button", { name: "drag the grid" }));

    expect(screen.getByRole("heading", { name: "Section name" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /allocation:acceptSlot/ })).toBeEnabled();
  });

  it("shows a card for each Allocation of the section that the Selection covers", async () => {
    const user = userEvent.setup();
    const allocationList = [
      { pk: 5, dayOfTheWeek: Weekday.Monday, beginTime: "10:00:00", endTime: "10:30:00" },
      { pk: 6, dayOfTheWeek: Weekday.Monday, beginTime: "11:00:00", endTime: "11:30:00" },
    ] as AllocatedTimeSlotNodeT[];
    const section = createSection({
      ...createRequesting(1),
      status: ApplicationSectionStatusChoice.InAllocation,
      appliedReservationsPerWeek: 3,
      reservationUnitOptions: [createOption({ allocatedTimeSlots: allocationList })],
    });
    renderColumn({ sections: [section], grid: { weekday: Weekday.Monday, beginMinutes: 600, endMinutes: 720 } });

    await user.click(screen.getByRole("button", { name: "drag the grid" }));

    expect(screen.getAllByRole("button", { name: "allocation:removeAllocation" })).toHaveLength(2);
  });
});

describe("the heading outline", () => {
  it("names the column by the Selection and puts the cards under it", async () => {
    const user = userEvent.setup();
    const allocation = {
      pk: 5,
      dayOfTheWeek: Weekday.Monday,
      beginTime: "10:00:00",
      endTime: "10:30:00",
    } as AllocatedTimeSlotNodeT;
    const section = createSection({
      ...createRequesting(1),
      status: ApplicationSectionStatusChoice.InAllocation,
      appliedReservationsPerWeek: 2,
      reservationUnitOptions: [createOption({ allocatedTimeSlots: [allocation] })],
    });
    renderColumn({ sections: [section], grid: { weekday: Weekday.Monday, beginMinutes: 600, endMinutes: 720 } });

    await user.click(screen.getByRole("button", { name: "drag the grid" }));

    const outline = screen
      .getAllByRole("heading")
      .map((heading) => `${heading.tagName} ${heading.textContent?.replaceAll(/\s+/g, " ").trim()}`);
    expect(outline).toEqual([
      "H2 allocation:form.legend: translation:dayLong.0 10:00–12:00",
      "H3 Section name",
      "H4 allocation:showTimeRequests",
      "H3 Section name",
    ]);
  });

  it("keeps the column heading when nothing is selected", () => {
    renderColumn({ sections: [] });

    expect(screen.getByRole("heading", { level: 2, name: "allocation:form.legend" })).toBeInTheDocument();
  });
});

describe("the close button", () => {
  it("names the button that clears the Selection", async () => {
    const user = userEvent.setup();
    renderColumn();

    await user.click(screen.getByRole("button", { name: "drag the grid" }));
    await user.click(screen.getByRole("button", { name: "allocation:form.clearSelection" }));

    expect(screen.getByRole("heading", { level: 2, name: "allocation:form.legend" })).toBeInTheDocument();
  });
});
