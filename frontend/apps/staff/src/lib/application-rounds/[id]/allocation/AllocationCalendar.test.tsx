import React from "react";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { axe } from "vitest-axe";
import type { VisibleHours, WeeklyPatternValue } from "@ui/components/WeeklyPatternCalendar/types";
import { Weekday } from "@gql/gql-types";
import { AllocationCalendar } from "./AllocationCalendar";
import type { AllocationCellData, AllocationHighlight } from "./modules/allocationPattern";

// Two hours instead of the whole day, so a test renders 8 rows and not 68. The grid is the same either way.
const extent: VisibleHours = { beginMinutes: 10 * 60, endMinutes: 12 * 60 };

const pattern: WeeklyPatternValue<AllocationCellData> = [
  { weekday: Weekday.Monday, beginMinutes: 600, endMinutes: 660, data: { state: "demand", count: 3 } },
  { weekday: Weekday.Tuesday, beginMinutes: 600, endMinutes: 630, data: { state: "allocated" } },
  { weekday: Weekday.Wednesday, beginMinutes: 600, endMinutes: 630, data: { state: "affecting" } },
];

const FORM_ID = "allocation-form";

function renderCalendar(highlightList: ReadonlyArray<AllocationHighlight> = []) {
  // The form is in another column of the page. A stand-in is enough, so the skip link has a target.
  return render(
    <>
      <AllocationCalendar pattern={pattern} extent={extent} highlights={highlightList} formId={FORM_ID} />
      <fieldset id={FORM_ID} tabIndex={-1} />
    </>
  );
}

describe("AllocationCalendar", () => {
  it("names a cell after its state", () => {
    renderCalendar();

    expect(
      screen.getByRole("gridcell", {
        name: "common:weekdayLongEnum.MONDAY, 10:00–11:00, allocation:calendar.state.demand",
      })
    ).toBeInTheDocument();
    expect(
      screen.getByRole("gridcell", {
        name: "common:weekdayLongEnum.TUESDAY, 10:00–10:30, allocation:calendar.state.allocated",
      })
    ).toBeInTheDocument();
    expect(
      screen.getByRole("gridcell", {
        name: "common:weekdayLongEnum.WEDNESDAY, 10:00–10:30, allocation:calendar.state.affecting",
      })
    ).toBeInTheDocument();
    expect(
      screen.getByRole("gridcell", {
        name: "common:weekdayLongEnum.THURSDAY, 10:00–10:15, allocation:calendar.state.free",
      })
    ).toBeInTheDocument();
  });

  it("adds a word to the state of a cell in the Highlight", () => {
    renderCalendar([{ weekday: Weekday.Monday, beginMinutes: 600, endMinutes: 660, kind: "range" }]);

    expect(
      screen.getByRole("gridcell", {
        name: "common:weekdayLongEnum.MONDAY, 10:00–11:00, allocation:calendar.state.demand, allocation:calendar.state.highlighted",
      })
    ).toBeInTheDocument();
  });

  it("offers a skip link to the form, which does the same task", () => {
    renderCalendar();

    expect(screen.getByRole("link", { name: "allocation:calendar.skipToForm" })).toHaveAttribute("href", `#${FORM_ID}`);
  });

  it("gives every Demand bucket, icon and frame a legend row", () => {
    renderCalendar();

    expect(screen.getByText("allocation:calendar.legend.demandOne")).toBeInTheDocument();
    expect(screen.getByText("allocation:calendar.legend.demandFull")).toBeInTheDocument();
    expect(screen.getByText("allocation:calendar.legend.allocated")).toBeInTheDocument();
    expect(screen.getByText("allocation:calendar.legend.affecting")).toBeInTheDocument();
    expect(screen.getByText("allocation:calendar.legend.selection")).toBeInTheDocument();
    expect(screen.getByText("allocation:calendar.legend.highlightRange")).toBeInTheDocument();
    expect(screen.getByText("allocation:calendar.legend.highlightAllocation")).toBeInTheDocument();
  });

  it("has no axe violations", async () => {
    const { container } = renderCalendar([
      { weekday: Weekday.Tuesday, beginMinutes: 600, endMinutes: 630, kind: "allocation" },
    ]);

    expect(await axe(container)).toHaveNoViolations();
  });
});
