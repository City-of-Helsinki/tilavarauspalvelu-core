import { FormProvider, useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, test, vi } from "vitest";
import { ToastContainer } from "ui/src/components/toast";
import { WEEKDAYS_SORTED } from "ui/src/modules/const";
import { formatApiTimeUnsafe } from "ui/src/modules/date-utils";
import { createNodeId, formatTimeStruct } from "ui/src/modules/helpers";
import { Priority, Weekday } from "@gql/gql-types";
import type { TimeSelectorFragment } from "@gql/gql-types";
import { ApplicationPage2SchemaRefined } from "@/modules/schemas/application";
import type { ApplicationPage2FormValues } from "@/modules/schemas/application";
import { applicationFilledUpTo } from "@test/application.mocks";
import type { ApplicationMock } from "@test/application.mocks";
import { getSelectOptionLabels, getSelectOptions, selectOption } from "@test/test.utils";
import { convertApplicationPage2 } from "./form";
import { TimeSelectorForm } from "./TimeSelector";
import type { TimeSelectorFormProps } from "./TimeSelector";
import { TimesErrorSummary } from "./TimesErrorSummary";

const STEP = 15;

function hhmm(minutes: number): string {
  return formatTimeStruct({ hour: Math.floor(minutes / 60), minute: minutes % 60 });
}

// Every weekday open from 07:00 until midnight, the window that the funnel calendar shows.
const OPEN_ALL_WEEK: TimeSelectorFragment[] = WEEKDAYS_SORTED.map((weekday, index) => ({
  id: createNodeId("TimeSelector", index),
  weekday,
  isClosed: false,
  reservableTimes: [{ begin: "07:00:00", end: "00:00:00" }],
}));

type WrapTimeSelectorProps = Readonly<{
  /** Defaults to an application with valid page 1 data. */
  application?: ApplicationMock;
  onSubmit?: (applicationToSave: ApplicationPage2FormValues) => Promise<void>;
  reservationUnitOpeningHours?: TimeSelectorFormProps["reservationUnitOpeningHours"];
  /** Defaults to the shown unit's opening hours, as if the section listed only that unit. */
  sectionOpeningHours?: TimeSelectorFormProps["sectionOpeningHours"];
  /** Validates with the page's schema, and adds a "validate" button that runs it. */
  shouldValidate?: boolean;
  /** Overrides the mock's applied reservations per week. */
  appliedReservationsPerWeek?: number;
  /** Defaults to `sectionOpeningHours` for every section. */
  allSectionsOpeningHours?: TimeSelectorFormProps["allSectionsOpeningHours"];
  /** Called when a section's link in the error summary is followed. */
  onShowSection?: (index: number) => void;
}>;

function customRender(props: WrapTimeSelectorProps = {}): ReturnType<typeof render> {
  return render(<WrapTimeSelector {...props} />);
}

// A wrapper component, because the form hooks need one
function WrapTimeSelector({
  onSubmit = vi.fn(),
  reservationUnitOpeningHours: reservationUnitOpeningHourList = OPEN_ALL_WEEK,
  sectionOpeningHours: sectionOpeningHourList = reservationUnitOpeningHourList,
  allSectionsOpeningHours: allSectionsOpeningHourList,
  shouldValidate = false,
  appliedReservationsPerWeek,
  onShowSection = vi.fn(),
  application = applicationFilledUpTo({ page: "page1" }),
}: WrapTimeSelectorProps) {
  const sectionsOpeningHourList =
    allSectionsOpeningHourList ?? application.applicationSections.map(() => sectionOpeningHourList);
  const defaultValues = convertApplicationPage2(application);
  if (appliedReservationsPerWeek != null) {
    for (const section of defaultValues.applicationSections) {
      section.appliedReservationsPerWeek = appliedReservationsPerWeek;
    }
  }
  const form = useForm<ApplicationPage2FormValues>({
    mode: "onChange",
    defaultValues,
    resolver: shouldValidate ? zodResolver(ApplicationPage2SchemaRefined(sectionsOpeningHourList)) : undefined,
  });

  const onSubmitHandler = async (data: ApplicationPage2FormValues) => {
    await onSubmit(data);
  };
  const { handleSubmit } = form;

  const reservationUnitOptionList =
    application.applicationSections?.flatMap((section) =>
      section.reservationUnitOptions.map((x) => ({
        label: x.reservationUnit.nameFi ?? "",
        value: x.reservationUnit.pk ?? 0,
      }))
    ) ?? [];
  return (
    <form noValidate onSubmit={handleSubmit(onSubmitHandler)}>
      <FormProvider {...form}>
        <TimeSelectorForm
          index={0}
          reservationUnitOptions={reservationUnitOptionList}
          reservationUnitOpeningHours={reservationUnitOpeningHourList}
          sectionOpeningHours={sectionOpeningHourList}
          allSectionsOpeningHours={sectionsOpeningHourList}
        />
        <button type="submit">{"submit"}</button>
        <ToastContainer />
        {shouldValidate && (
          <>
            <TimesErrorSummary
              allSectionsOpeningHours={sectionsOpeningHourList}
              onShowSection={onShowSection}
              getSectionId={(i) => `timeSelector-${i}`}
            />
            <button type="button" onClick={() => void form.trigger()}>
              {"validate"}
            </button>
          </>
        )}
      </FormProvider>
    </form>
  );
}

function createMockSubmitValues(
  valueList: Array<{ pk?: number; day: Weekday; start: number; end: number; priority?: Priority }>
): ApplicationPage2FormValues {
  const suitableTimeRangeList = valueList.map((val) => ({
    beginTime: hhmm(val.start),
    endTime: hhmm(val.end % (24 * 60)),
    pk: val.pk,
    dayOfTheWeek: val.day,
    priority: val.priority ?? Priority.Primary,
  }));
  return {
    applicationSections: [
      {
        appliedReservationsPerWeek: 1,
        minDuration: 7200,
        name: "foobar",
        pk: 1,
        priority: Priority.Primary,
        reservationUnitPk: 1,
        suitableTimeRanges: suitableTimeRangeList,
        multipleReservationsPerDayWish: "",
      },
    ],
    pk: 1,
  };
}

// The mocked t() returns the key, so the weekday name is its translation key.
function weekdayLabel(day: Weekday): string {
  return `common:weekdayLongEnum.${day}`;
}

// The first cell of a painted run is named after the whole run, so pass its end.
// A run shorter than the section's minimum duration (2 h in the mocks) is also named as too short.
function cellName(
  state: "open" | "closed" | "unavailable" | "primary" | "secondary",
  day: Weekday,
  start: number,
  end: number = start + STEP,
  { tooShort = false }: { tooShort?: boolean | "nextToPrimary" } = {}
): string | RegExp {
  const name = `${weekdayLabel(day)}, ${hhmm(start)}–${hhmm(end)}, application:TimeSelector.legend.${state}`;
  if (!tooShort) {
    return name;
  }
  // The mocked t() appends its options (the formatted minimum duration), so match the reason up to them.
  const key = tooShort === "nextToPrimary" ? "tooShortNextToPrimary" : "tooShort";
  const escaped = `${name}, application:TimeSelector.${key}`.replaceAll(/[.*+?^${}()|[\]\\]/g, String.raw`\$&`);
  return new RegExp(`^${escaped}(?![A-Za-z])`);
}

function getGrid(view: ReturnType<typeof render>) {
  return view.getByRole("grid", { name: "application:TimeSelector.calendarLabel" });
}

/** Shows the form tab, where only one tab panel is rendered at a time, and returns the form. */
async function openFormTab(view: ReturnType<typeof render>): Promise<HTMLElement> {
  await userEvent.setup().click(view.getByRole("tab", { name: "application:TimeSelector.formLabel" }));
  return view.getByTestId("time-selector__form-0");
}

/** Shows the calendar tab again and returns the calendar. */
async function openCalendarTab(view: ReturnType<typeof render>): Promise<HTMLElement> {
  await userEvent.setup().click(view.getByRole("tab", { name: "application:TimeSelector.calendarLabel" }));
  return getGrid(view);
}

describe("TimeSelector render single section", () => {
  test("should have priority radio buttons", () => {
    const view = customRender();
    const group = view.getByRole("group", { name: "application:Page2.prioritySelectLabel" });
    expect(
      within(group)
        .getAllByRole("radio")
        .map((radio) => radio.getAttribute("id"))
    ).toEqual([
      `applicationSections.0.priority.${Priority.Primary}`,
      `applicationSections.0.priority.${Priority.Secondary}`,
    ]);
  });

  test("should have reservation unit select", () => {
    const view = customRender();
    expect(
      view.getByLabelText("application:Page2.reservationUnitSelectLabel", {
        selector: "button",
      })
    ).toBeInTheDocument();
  });

  test("should have a quarter-hour time selector spanning the opening hours", () => {
    const view = customRender();
    const calendar = getGrid(view);

    // 07:00 - 24:00 is 17 hours of 4 cells, for each of 7 days
    expect(within(calendar).getAllByRole("gridcell", { hidden: true })).toHaveLength(7 * 17 * 4);
    expect(within(calendar).getAllByRole("columnheader", { hidden: true })).toHaveLength(7);
    expect(within(calendar).getAllByRole("rowheader", { hidden: true })).toHaveLength(17);

    for (const day of WEEKDAYS_SORTED) {
      const cell = within(calendar).getByLabelText(cellName("open", day, 14 * 60));
      expect(cell).toHaveAttribute("aria-selected", "false");
      expect(cell).not.toHaveAttribute("aria-disabled");
    }
  });

  test("shows every cell as unavailable when the reservation unit has no opening hours", () => {
    const view = customRender({ reservationUnitOpeningHours: [] });
    const calendar = getGrid(view);

    expect(within(calendar).getAllByRole("gridcell", { hidden: true })).toHaveLength(7 * 17 * 4);
    expect(within(calendar).queryAllByLabelText(/legend\.open/)).toHaveLength(0);
  });

  test("should have Legend for time selector", () => {
    const view = customRender();
    const legend = view.getByTestId("weekly-pattern__legend");
    expect(legend).toBeInTheDocument();
    const open = within(legend).getByText("application:TimeSelector.legend.open");
    expect(open).toBeInTheDocument();
    const unavailable = within(legend).getByText("application:TimeSelector.legend.unavailable");
    expect(unavailable).toBeInTheDocument();
    expect(within(legend).getByText("application:TimeSelector.legend.invalid")).toBeInTheDocument();
    // The priority radio buttons show what Primary and Secondary look like, so the legend leaves them out.
    expect(within(legend).queryByText("application:TimeSelector.legend.secondary")).not.toBeInTheDocument();
    expect(within(legend).queryByText("application:TimeSelector.legend.primary")).not.toBeInTheDocument();
  });

  test.for([
    {
      label: "one on wednesday",
      days: [{ day: Weekday.Wednesday, times: [{ start: 8, end: 16 }] }],
    },
    {
      label: "one on friday",
      days: [{ day: Weekday.Friday, times: [{ start: 11, end: 17 }] }],
    },
    {
      label: "on monday and thursday",
      days: [
        { day: Weekday.Monday, times: [{ start: 11, end: 17 }] },
        { day: Weekday.Thursday, times: [{ start: 9, end: 15 }] },
      ],
    },
    {
      label: "thursday with a gap",
      days: [
        {
          day: Weekday.Thursday,
          times: [
            { start: 8, end: 11 },
            { start: 14, end: 17 },
          ],
        },
      ],
    },
  ])("should render open and unavailable cells based on opening hours $label", ({ days: dayList }) => {
    const openTimeList: TimeSelectorFragment[] = dayList.map((day, index) => ({
      id: createNodeId("TimeSelector", index),
      weekday: day.day,
      isClosed: false,
      reservableTimes: day.times.map((time) => ({
        begin: formatApiTimeUnsafe(time.start),
        end: formatApiTimeUnsafe(time.end),
      })),
    }));
    const view = customRender({ reservationUnitOpeningHours: openTimeList });
    const calendar = getGrid(view);

    // the funnel always shows 07:00 to 24:00, whatever the opening hours are
    const axisStart = 7 * 60;
    const axisEnd = 24 * 60;
    const totalCells = (7 * (axisEnd - axisStart)) / STEP;
    const openCells = dayList.reduce(
      (acc, d) => acc + d.times.reduce((count, t) => count + ((t.end - t.start) * 60) / STEP, 0),
      0
    );

    expect(within(calendar).getAllByRole("gridcell", { hidden: true })).toHaveLength(totalCells);
    expect(within(calendar).getAllByLabelText(/legend\.open/)).toHaveLength(openCells);
    expect(within(calendar).getAllByLabelText(/legend\.unavailable/)).toHaveLength(totalCells - openCells);

    for (const day of WEEKDAYS_SORTED) {
      for (let minutes = axisStart; minutes < axisEnd; minutes += STEP) {
        const isOpen = dayList.some(
          (d) => d.day === day && d.times.some((t) => minutes >= t.start * 60 && minutes < t.end * 60)
        );
        expect(
          within(calendar).getByLabelText(cellName(isOpen ? "open" : "unavailable", day, minutes))
        ).toBeInTheDocument();
      }
    }
  });

  test("does not round opening hours to whole hours", () => {
    const openTimeList: TimeSelectorFragment[] = [
      {
        id: createNodeId("TimeSelector", 0),
        weekday: Weekday.Monday,
        isClosed: false,
        reservableTimes: [{ begin: "08:30:00", end: "10:00:00" }],
      },
      {
        id: createNodeId("TimeSelector", 1),
        weekday: Weekday.Tuesday,
        isClosed: false,
        reservableTimes: [{ begin: "08:00:00", end: "10:00:00" }],
      },
    ];
    const view = customRender({ reservationUnitOpeningHours: openTimeList });
    const calendar = getGrid(view);

    expect(within(calendar).getByLabelText(cellName("unavailable", Weekday.Monday, 8 * 60 + 15))).toBeInTheDocument();
    expect(within(calendar).getByLabelText(cellName("open", Weekday.Monday, 8 * 60 + 30))).toBeInTheDocument();
  });

  test("single application section should not have copy button", () => {
    const view = customRender();
    expect(view.queryByText("application:Page2.copyTimes")).not.toBeInTheDocument();
  });

  test("should have a copy buttons if more than one section", () => {
    // The page2 mock has a time on Wednesday to copy.
    const view = customRender({ application: applicationFilledUpTo({ page: "page2", sectionCount: 2 }) });
    expect(view.getByRole("button", { name: "application:Page2.copyTimes" })).toBeInTheDocument();
  });

  test("should not have a copy button if there are no times to copy", () => {
    // The page1 mock has no times.
    const view = customRender({ application: applicationFilledUpTo({ page: "page1", sectionCount: 2 }) });
    expect(view.queryByRole("button", { name: "application:Page2.copyTimes" })).not.toBeInTheDocument();
  });
});

describe("TimeSelector time slot selecting", () => {
  test("time slots can be selected", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    const view = customRender({ onSubmit });
    // tuesday 14:00 - 14:15
    const select = within(getGrid(view)).getByLabelText(cellName("open", Weekday.Tuesday, 14 * 60));
    await user.click(select);
    const button = view.getByRole("button", { name: "submit" });
    await user.click(button);
    expect(onSubmit).toHaveBeenCalledOnce();
    const values = createMockSubmitValues([{ day: Weekday.Tuesday, start: 14 * 60, end: 14 * 60 + STEP }]);
    expect(onSubmit).toHaveBeenCalledWith(values);
  });

  test("a run being dragged shows as valid until the mouse button is released", async () => {
    const user = userEvent.setup();
    const view = customRender({ application: applicationFilledUpTo({ page: "page2" }) });
    const calendar = getGrid(view);
    // A finished click leaves too short runs on Monday and on Tuesday morning.
    await user.click(within(calendar).getByLabelText(cellName("open", Weekday.Monday, 9 * 60)));
    await user.click(within(calendar).getByLabelText(cellName("open", Weekday.Tuesday, 9 * 60)));
    const shortRun = (day: Weekday) =>
      within(calendar).getByLabelText(cellName("primary", day, 9 * 60, undefined, { tooShort: true }));
    expect(shortRun(Weekday.Monday)).toHaveAttribute("data-invalid");
    expect(shortRun(Weekday.Tuesday)).toHaveAttribute("data-invalid");

    // Holding the button down paints Tuesday's cells, but the run isn't checked yet.
    await user.pointer({
      keys: "[MouseLeft>]",
      target: within(calendar).getByLabelText(cellName("open", Weekday.Tuesday, 14 * 60)),
    });
    await user.pointer({ target: within(calendar).getByLabelText(cellName("open", Weekday.Tuesday, 14 * 60 + STEP)) });
    expect(
      within(calendar).getByLabelText(cellName("primary", Weekday.Tuesday, 14 * 60, 14 * 60 + 2 * STEP))
    ).not.toHaveAttribute("data-invalid");
    // Only the time being painted waits. The other runs keep showing as invalid, also the one on the same day.
    expect(shortRun(Weekday.Monday)).toHaveAttribute("data-invalid");
    expect(shortRun(Weekday.Tuesday)).toHaveAttribute("data-invalid");

    // Released at 30 min, shorter than the 2 h minimum.
    await user.pointer({ keys: "[/MouseLeft]" });
    expect(
      within(calendar).getByLabelText(
        cellName("primary", Weekday.Tuesday, 14 * 60, 14 * 60 + 2 * STEP, { tooShort: true })
      )
    ).toHaveAttribute("data-invalid");
  });

  test("a Shift+Arrow sweep is checked when Shift is released", async () => {
    const user = userEvent.setup();
    const view = customRender({ application: applicationFilledUpTo({ page: "page2" }) });
    const calendar = getGrid(view);

    within(calendar)
      .getByLabelText(cellName("open", Weekday.Monday, 9 * 60))
      .focus();
    await user.keyboard("{Shift>}{ArrowDown}{ArrowDown}");
    expect(
      within(calendar).getByLabelText(cellName("primary", Weekday.Monday, 9 * 60, 9 * 60 + 3 * STEP))
    ).not.toHaveAttribute("data-invalid");

    await user.keyboard("{/Shift}");
    expect(
      within(calendar).getByLabelText(
        cellName("primary", Weekday.Monday, 9 * 60, 9 * 60 + 3 * STEP, { tooShort: true })
      )
    ).toHaveAttribute("data-invalid");
  });

  test("time slots can be deselected", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    const view = customRender({ onSubmit });
    const calendar = getGrid(view);
    const submittedRanges = () => onSubmit.mock.lastCall?.[0]?.applicationSections[0]?.suitableTimeRanges;
    // A secondary time covers only the clicked cell, so the same click removes all of it.
    await user.click(view.getByRole("radio", { name: "application:Page2.priorityLabels.secondary" }));
    await user.click(within(calendar).getByLabelText(cellName("open", Weekday.Tuesday, 14 * 60)));
    const button = view.getByRole("button", { name: "submit" });
    await user.click(button);
    expect(submittedRanges()).toEqual([
      { dayOfTheWeek: Weekday.Tuesday, beginTime: "14:00", endTime: "14:15", priority: Priority.Secondary },
    ]);

    await user.click(
      within(calendar).getByLabelText(cellName("secondary", Weekday.Tuesday, 14 * 60, undefined, { tooShort: true }))
    );
    await user.click(button);
    expect(onSubmit).toHaveBeenCalledTimes(2);
    expect(submittedRanges()).toEqual([]);
  });

  test("all time slots should match the existing application section", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    const view = customRender({ application: applicationFilledUpTo({ page: "page2" }), onSubmit });
    const button = view.getByRole("button", { name: "submit" });
    await user.click(button);
    expect(onSubmit).toHaveBeenCalledOnce();
    const values = createMockSubmitValues([{ pk: 1, day: Weekday.Wednesday, start: 8 * 60, end: 16 * 60 }]);
    expect(onSubmit).toHaveBeenLastCalledWith(values);
  });

  test("a run shorter than the minimum duration is marked invalid, a long enough one is not", async () => {
    const user = userEvent.setup();
    const view = customRender({ application: applicationFilledUpTo({ page: "page2" }) });
    const calendar = getGrid(view);

    // The existing Wednesday 08:00-16:00 run is longer than the 2 h minimum.
    expect(
      within(calendar).getByLabelText(cellName("primary", Weekday.Wednesday, 8 * 60, 16 * 60))
    ).not.toHaveAttribute("data-invalid");

    // A secondary time is not lengthened, so a single cell of it is too short.
    await user.click(view.getByRole("radio", { name: "application:Page2.priorityLabels.secondary" }));
    await user.click(within(calendar).getByLabelText(cellName("open", Weekday.Tuesday, 14 * 60)));
    const shortRun = within(calendar).getByLabelText(
      cellName("secondary", Weekday.Tuesday, 14 * 60, undefined, { tooShort: true })
    );
    expect(shortRun).toHaveAttribute("data-invalid");
    // The end time is its own element, so it can be styled on its own.
    expect(shortRun.querySelector("[data-run-end-time]")).toHaveTextContent("14:15");
  });

  test("a secondary buffer next to a too short primary run is too short too", async () => {
    const user = userEvent.setup();
    const view = customRender({ application: applicationFilledUpTo({ page: "page2" }) });
    const calendar = getGrid(view);

    // 15 min of primary, then secondary right after it up to 16:00: a 2 h block, the minimum in the mocks.
    await user.click(within(calendar).getByLabelText(cellName("open", Weekday.Tuesday, 14 * 60)));
    await user.click(view.getByRole("radio", { name: "application:Page2.priorityLabels.secondary" }));
    for (let minutes = 14 * 60 + STEP; minutes < 16 * 60; minutes += STEP) {
      await user.click(within(calendar).getByLabelText(cellName("open", Weekday.Tuesday, minutes)));
    }

    // The primary run is too short by itself, so the shorter buffer touching it is too short too.
    expect(
      within(calendar).getByLabelText(cellName("primary", Weekday.Tuesday, 14 * 60, undefined, { tooShort: true }))
    ).toHaveAttribute("data-invalid");
    const buffer = within(calendar).getByLabelText(
      cellName("secondary", Weekday.Tuesday, 14 * 60 + STEP, 16 * 60, { tooShort: "nextToPrimary" })
    );
    expect(buffer).toHaveAttribute("data-invalid");
    // The reason names the primary run's duration (15 min), the one to lengthen, not the buffer's own.
    expect(buffer.getAttribute("aria-label")).toContain(String.raw`"duration":"common:minute {\"count\":15}"`);
  });

  test("a long enough primary run with a short secondary buffer after it is valid", async () => {
    const user = userEvent.setup();
    const view = customRender({ application: applicationFilledUpTo({ page: "page2" }) });
    const calendar = getGrid(view);

    // 2 h of primary, then 30 min of secondary right after it.
    for (let minutes = 14 * 60; minutes < 16 * 60; minutes += STEP) {
      await user.click(within(calendar).getByLabelText(cellName("open", Weekday.Tuesday, minutes)));
    }
    await user.click(view.getByRole("radio", { name: "application:Page2.priorityLabels.secondary" }));
    for (let minutes = 16 * 60; minutes < 16 * 60 + 30; minutes += STEP) {
      await user.click(within(calendar).getByLabelText(cellName("open", Weekday.Tuesday, minutes)));
    }

    expect(within(calendar).getByLabelText(cellName("primary", Weekday.Tuesday, 14 * 60, 16 * 60))).not.toHaveAttribute(
      "data-invalid"
    );
    expect(
      within(calendar).getByLabelText(cellName("secondary", Weekday.Tuesday, 16 * 60, 16 * 60 + 30))
    ).not.toHaveAttribute("data-invalid");
  });

  test("touching runs of different priorities are drawn as one block, with ends only at its edges", async () => {
    const user = userEvent.setup();
    const view = customRender();
    const calendar = getGrid(view);
    const cellAt = (minutes: number) =>
      calendar.querySelector(`td[data-weekday="TUESDAY"][data-begin-minutes="${minutes}"]`);

    // 14:00-14:30 primary, then 14:30-15:00 secondary right after it.
    for (const minutes of [14 * 60, 14 * 60 + STEP]) {
      await user.click(within(calendar).getByLabelText(cellName("open", Weekday.Tuesday, minutes)));
    }
    await user.click(view.getByRole("radio", { name: "application:Page2.priorityLabels.secondary" }));
    for (const minutes of [14 * 60 + 2 * STEP, 14 * 60 + 3 * STEP]) {
      await user.click(within(calendar).getByLabelText(cellName("open", Weekday.Tuesday, minutes)));
    }

    // Each run still starts and ends where its priority changes.
    expect(cellAt(14 * 60 + STEP)).toHaveAttribute("data-run-end");
    expect(cellAt(14 * 60 + 2 * STEP)).toHaveAttribute("data-run-start");
    // But only the first and the last cell are the block's ends, so the seam between the runs isn't drawn as an end.
    expect(cellAt(14 * 60)).toHaveAttribute("data-block-start");
    expect(cellAt(14 * 60 + STEP)).not.toHaveAttribute("data-block-end");
    expect(cellAt(14 * 60 + 2 * STEP)).not.toHaveAttribute("data-block-start");
    expect(cellAt(14 * 60 + 3 * STEP)).toHaveAttribute("data-block-end");
  });

  test("hovering a too short run shows why in a tooltip, and Escape hides it", async () => {
    const user = userEvent.setup();
    const view = customRender({ application: applicationFilledUpTo({ page: "page2" }) });
    const calendar = getGrid(view);

    // A long enough run has no tooltip.
    await user.hover(within(calendar).getByLabelText(cellName("primary", Weekday.Wednesday, 8 * 60, 16 * 60)));
    expect(view.queryByTestId("weekly-pattern__run-error")).not.toBeInTheDocument();

    await user.click(view.getByRole("radio", { name: "application:Page2.priorityLabels.secondary" }));
    await user.click(within(calendar).getByLabelText(cellName("open", Weekday.Tuesday, 14 * 60)));
    await user.hover(
      within(calendar).getByLabelText(cellName("secondary", Weekday.Tuesday, 14 * 60, undefined, { tooShort: true }))
    );
    expect(view.getByTestId("weekly-pattern__run-error")).toHaveTextContent("application:TimeSelector.tooShort");

    await user.keyboard("{Escape}");
    expect(view.queryByTestId("weekly-pattern__run-error")).not.toBeInTheDocument();
  });

  test("a clicked too short run shows no tooltip once the pointer leaves, but keyboard focus does", async () => {
    const user = userEvent.setup();
    const view = customRender({ application: applicationFilledUpTo({ page: "page2" }) });
    const calendar = getGrid(view);

    // The click focuses the cell, as the grid keeps one cell focusable.
    await user.click(within(calendar).getByLabelText(cellName("open", Weekday.Tuesday, 14 * 60)));
    const run = within(calendar).getByLabelText(
      cellName("primary", Weekday.Tuesday, 14 * 60, undefined, { tooShort: true })
    );
    expect(run).toHaveFocus();
    expect(view.getByTestId("weekly-pattern__run-error")).toBeInTheDocument();

    // Leaving hides it (after a short delay), although the run still holds focus.
    await user.unhover(run);
    await waitFor(() => expect(view.queryByTestId("weekly-pattern__run-error")).not.toBeInTheDocument());

    // Moving onto the run from the keyboard shows it.
    await user.keyboard("{ArrowDown}{ArrowUp}");
    expect(
      within(calendar).getByLabelText(cellName("primary", Weekday.Tuesday, 14 * 60, undefined, { tooShort: true }))
    ).toHaveFocus();
    expect(view.getByTestId("weekly-pattern__run-error")).toBeInTheDocument();
  });

  test("an existing application section is shown as selected", () => {
    const view = customRender({ application: applicationFilledUpTo({ page: "page2" }) });
    const calendar = getGrid(view);

    expect(within(calendar).getByLabelText(cellName("primary", Weekday.Wednesday, 8 * 60, 16 * 60))).toHaveAttribute(
      "aria-selected",
      "true"
    );
    expect(within(calendar).getByLabelText(cellName("primary", Weekday.Wednesday, 15 * 60 + 45))).toBeInTheDocument();
    expect(within(calendar).getByLabelText(cellName("open", Weekday.Wednesday, 16 * 60))).toHaveAttribute(
      "aria-selected",
      "false"
    );
  });

  test("dragging over cells selects one range", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    const view = customRender({ onSubmit });
    const calendar = getGrid(view);

    await user.pointer([
      {
        keys: "[MouseLeft>]",
        target: within(calendar).getByLabelText(cellName("open", Weekday.Monday, 9 * 60)),
      },
      { target: within(calendar).getByLabelText(cellName("open", Weekday.Monday, 9 * 60 + 15)) },
      { target: within(calendar).getByLabelText(cellName("open", Weekday.Monday, 9 * 60 + 30)) },
      { target: within(calendar).getByLabelText(cellName("open", Weekday.Monday, 9 * 60 + 45)) },
      { keys: "[/MouseLeft]" },
    ]);
    await user.click(view.getByRole("button", { name: "submit" }));

    expect(onSubmit).toHaveBeenCalledWith(
      createMockSubmitValues([{ day: Weekday.Monday, start: 9 * 60, end: 10 * 60 }])
    );
  });

  test("shift and arrow keys select a range from the keyboard", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    const view = customRender({ onSubmit });
    const calendar = getGrid(view);

    within(calendar)
      .getByLabelText(cellName("open", Weekday.Monday, 9 * 60))
      .focus();
    await user.keyboard("{Shift>}{ArrowDown}{ArrowDown}{ArrowDown}{/Shift}");
    await user.click(view.getByRole("button", { name: "submit" }));

    expect(onSubmit).toHaveBeenCalledWith(
      createMockSubmitValues([{ day: Weekday.Monday, start: 9 * 60, end: 9 * 60 + 4 * STEP }])
    );
  });

  test("cells outside the opening hours cannot be selected", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    const openTimeList: TimeSelectorFragment[] = [
      {
        id: createNodeId("TimeSelector", 0),
        weekday: Weekday.Monday,
        isClosed: false,
        reservableTimes: [{ begin: "10:00:00", end: "12:00:00" }],
      },
      {
        id: createNodeId("TimeSelector", 1),
        weekday: Weekday.Tuesday,
        isClosed: false,
        reservableTimes: [{ begin: "08:00:00", end: "12:00:00" }],
      },
    ];
    const view = customRender({ onSubmit, reservationUnitOpeningHours: openTimeList });

    await user.click(within(getGrid(view)).getByLabelText(cellName("unavailable", Weekday.Monday, 9 * 60)));
    await user.click(view.getByRole("button", { name: "submit" }));

    expect(onSubmit).toHaveBeenCalledWith(createMockSubmitValues([]));
  });
});

describe("TimeSelector copy times", () => {
  test("copies the selection to every section without carrying primary keys over", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    const view = customRender({
      application: applicationFilledUpTo({ page: "page2", sectionCount: 2 }),
      onSubmit,
    });

    await user.click(view.getByRole("button", { name: "application:Page2.copyTimes" }));
    await user.click(view.getByRole("button", { name: "submit" }));

    expect(onSubmit).toHaveBeenCalledOnce();
    const submitted = onSubmit.mock.calls[0]?.[0] as ApplicationPage2FormValues;
    const copied = [
      { beginTime: "08:00", endTime: "16:00", dayOfTheWeek: Weekday.Wednesday, priority: Priority.Primary },
    ];
    expect(submitted.applicationSections).toHaveLength(2);
    for (const section of submitted.applicationSections) {
      expect(section.suitableTimeRanges).toEqual(copied);
    }
    expect(await view.findByTestId("application__page2--notification-success")).toHaveTextContent(
      "application:Page2.notification.copyCells"
    );
    expect(view.queryByTestId("application__page2--notification-alert")).not.toBeInTheDocument();
  });

  test("asks before replacing other sections' own times, and copies only when accepted", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    const view = customRender({
      application: applicationFilledUpTo({ page: "page2", sectionCount: 2 }),
      onSubmit,
    });
    // The first section gets a time the second one doesn't have.
    await user.click(within(getGrid(view)).getByLabelText(cellName("open", Weekday.Monday, 10 * 60)));

    await user.click(view.getByRole("button", { name: "application:Page2.copyTimes" }));
    const dialog = screen.getByRole("dialog");
    expect(dialog).toHaveTextContent('application:Page2.copyConfirm.text {"names":"foobar"}');
    await user.click(within(dialog).getByRole("button", { name: "common:cancel" }));
    await user.click(view.getByRole("button", { name: "submit" }));

    const kept = onSubmit.mock.calls[0]?.[0] as ApplicationPage2FormValues;
    expect(kept.applicationSections[1]?.suitableTimeRanges).toHaveLength(1);
    expect(view.queryByTestId("application__page2--notification-success")).not.toBeInTheDocument();

    await user.click(view.getByRole("button", { name: "application:Page2.copyTimes" }));
    await user.click(
      within(screen.getByRole("dialog")).getByRole("button", { name: "application:Page2.copyConfirm.accept" })
    );
    await user.click(view.getByRole("button", { name: "submit" }));

    const copied = onSubmit.mock.calls[1]?.[0] as ApplicationPage2FormValues;
    expect(copied.applicationSections[1]?.suitableTimeRanges).toEqual(
      copied.applicationSections[0]?.suitableTimeRanges
    );
    expect(await view.findByTestId("application__page2--notification-success")).toBeInTheDocument();
  });

  test("warns when the copied times are outside another section's opening hours", async () => {
    const user = userEvent.setup();
    const mondayOnly = OPEN_ALL_WEEK.filter(({ weekday }) => weekday === Weekday.Monday);
    const view = customRender({
      application: applicationFilledUpTo({ page: "page2", sectionCount: 2 }),
      allSectionsOpeningHours: [OPEN_ALL_WEEK, mondayOnly],
    });

    await user.click(view.getByRole("button", { name: "application:Page2.copyTimes" }));

    expect(await view.findByRole("alert")).toHaveTextContent(
      "application:Page2.notification.copyCellsOutsideOpeningHours"
    );
    expect(view.queryByTestId("application__page2--notification-success")).not.toBeInTheDocument();
  });
});

describe("TimeSelector times outside the opening hours", () => {
  test("are marked in the list", async () => {
    // The mock section has a time on Wednesday, 08:00-16:00, long enough but outside these hours.
    const mondayOnly = OPEN_ALL_WEEK.filter(({ weekday }) => weekday === Weekday.Monday);
    const view = customRender({
      application: applicationFilledUpTo({ page: "page2" }),
      reservationUnitOpeningHours: mondayOnly,
    });

    const item = within(await openFormTab(view)).getByRole("listitem");
    expect(item).toHaveTextContent(`${weekdayLabel(Weekday.Wednesday)}08:00–16:00`);
    expect(item).toHaveAttribute("data-invalid");
    expect(item).toHaveTextContent("application:TimeSelector.form.outsideOpeningHours");
  });

  test("are shown as invalid", () => {
    // The mock section has a time on Wednesday, 08:00-16:00.
    const mondayOnly = OPEN_ALL_WEEK.filter(({ weekday }) => weekday === Weekday.Monday);
    const view = customRender({
      application: applicationFilledUpTo({ page: "page2" }),
      reservationUnitOpeningHours: mondayOnly,
    });

    const cell = within(getGrid(view)).getByLabelText(new RegExp(`^${weekdayLabel(Weekday.Wednesday)}, 08:00–16:00`));
    expect(cell).toHaveAttribute("data-invalid");
    expect(cell).toHaveAccessibleName(expect.stringContaining("application:TimeSelector.outsideOpeningHours"));
  });
});

describe("TimeSelector error summary", () => {
  function findError(view: ReturnType<typeof render>) {
    return view.findByTestId("application__page2--error-summary");
  }

  test("gives a general reason for an error that has no known message", async () => {
    // An error of one time in the list, not of the whole list, has no message of its own.
    function WrapWithItemError() {
      const form = useForm<ApplicationPage2FormValues>({
        defaultValues: convertApplicationPage2(applicationFilledUpTo({ page: "page2" })),
        resolver: () =>
          Promise.resolve({
            values: {},
            errors: { applicationSections: [{ suitableTimeRanges: [{ dayOfTheWeek: { type: "invalid_value" } }] }] },
          }),
      });
      return (
        <FormProvider {...form}>
          <TimesErrorSummary
            allSectionsOpeningHours={[OPEN_ALL_WEEK]}
            onShowSection={vi.fn()}
            getSectionId={(i) => `s-${i}`}
          />
        </FormProvider>
      );
    }
    const view = render(<WrapWithItemError />);

    const error = await findError(view);
    expect(within(error).getByRole("link")).toHaveAccessibleName("foobar: errors:general_error");
  });

  test("is shown on load for the errors already in the saved times", async () => {
    // The mock's Wednesday 08:00-16:00 fits four reservations of 2 h, not the five applied for.
    const view = customRender({
      application: applicationFilledUpTo({ page: "page2", sectionCount: 2 }),
      shouldValidate: true,
      appliedReservationsPerWeek: 5,
    });

    const error = await findError(view);
    const sectionItemList = within(error).getAllByRole("listitem");
    expect(sectionItemList).toHaveLength(2);
    for (const item of sectionItemList) {
      expect(item).toHaveTextContent(
        'application:validation.calendar.At least as many suitable time ranges as applied reservations per week {"applied":5,"fitting":4}'
      );
    }
  });

  test("is not shown while every section is valid", async () => {
    const user = userEvent.setup();
    const view = customRender({ application: applicationFilledUpTo({ page: "page2" }), shouldValidate: true });
    await user.click(view.getByRole("button", { name: "validate" }));

    expect(view.queryByTestId("application__page2--error-summary")).not.toBeInTheDocument();
  });

  test("lists the errors of every invalid section, with a link to it", async () => {
    const user = userEvent.setup();
    const onShowSection = vi.fn();
    const view = customRender({
      application: applicationFilledUpTo({ page: "page2", sectionCount: 2 }),
      shouldValidate: true,
      appliedReservationsPerWeek: 5,
      onShowSection,
    });
    await user.click(view.getByRole("button", { name: "validate" }));

    const error = await findError(view);
    const sectionItemList = within(error).getAllByRole("listitem");
    expect(sectionItemList).toHaveLength(2);
    for (const [index, item] of sectionItemList.entries()) {
      expect(item).toHaveTextContent(
        'application:validation.calendar.At least as many suitable time ranges as applied reservations per week {"applied":5,"fitting":4}'
      );
      // The link names the section and the error: "{section name}: {error title}"
      const link = within(item).getByRole("link", { name: "foobar: application:validation.calendar.title" });
      expect(link).toHaveAttribute("href", `#timeSelector-${index}`);

      await user.click(link);
      expect(onShowSection).toHaveBeenLastCalledWith(index);
    }
  });

  test("tells how many reservations per week were applied for, and how many fit", async () => {
    const user = userEvent.setup();
    // The mock's Wednesday 08:00-16:00 fits four reservations of 2 h.
    const view = customRender({
      application: applicationFilledUpTo({ page: "page2" }),
      shouldValidate: true,
      appliedReservationsPerWeek: 5,
    });
    await user.click(view.getByRole("button", { name: "validate" }));

    const error = await findError(view);
    expect(error).toHaveTextContent(
      'application:validation.calendar.At least as many suitable time ranges as applied reservations per week {"applied":5,"fitting":4}'
    );
    expect(within(error).getAllByRole("list")).toHaveLength(1); // only the list of sections, no list of times
  });

  test("lists the too short times", async () => {
    const user = userEvent.setup();
    const view = customRender({ application: applicationFilledUpTo({ page: "page2" }), shouldValidate: true });
    await user.click(within(getGrid(view)).getByLabelText(cellName("open", Weekday.Tuesday, 14 * 60)));

    const list = within(await findError(view)).getByRole("list", {
      name: "application:validation.calendar.tooShortTimes",
    });
    expect(
      within(list)
        .getAllByRole("listitem")
        .map((li) => li.textContent)
    ).toEqual(["common:weekdayLongEnum.TUESDAY 14:00–14:15, application:TimeSelector.legend.primary"]);
  });

  test("lists the times outside the opening hours", async () => {
    const user = userEvent.setup();
    const mondayOnly = OPEN_ALL_WEEK.filter(({ weekday }) => weekday === Weekday.Monday);
    const view = customRender({
      application: applicationFilledUpTo({ page: "page2" }),
      shouldValidate: true,
      reservationUnitOpeningHours: mondayOnly,
    });
    await user.click(view.getByRole("button", { name: "validate" }));

    const list = within(await findError(view)).getByRole("list", {
      name: "application:validation.calendar.outsideOpeningHoursTimes",
    });
    expect(
      within(list)
        .getAllByRole("listitem")
        .map((li) => li.textContent)
    ).toEqual(["common:weekdayLongEnum.WEDNESDAY 08:00–16:00, application:TimeSelector.legend.primary"]);
  });
});

describe("TimeSelector calendar select", () => {
  test("last time slot should be converted from 24:00 to 0:00", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    const view = customRender({ application: applicationFilledUpTo({ page: "page1" }), onSubmit });
    const select = within(getGrid(view)).getByLabelText(cellName("open", Weekday.Tuesday, 24 * 60 - STEP));
    await user.click(select);
    const button = view.getByRole("button", { name: "submit" });
    await user.click(button);
    expect(onSubmit).toHaveBeenCalledOnce();
    const values = createMockSubmitValues([{ day: Weekday.Tuesday, start: 24 * 60 - STEP, end: 24 * 60 }]);
    expect(onSubmit).toHaveBeenCalledWith(values);
  });
});

describe("TimeSelector priority select", () => {
  function priorityRadio(view: ReturnType<typeof render>, priority: "primary" | "secondary") {
    return view.getByRole("radio", { name: `application:Page2.priorityLabels.${priority}` });
  }

  test("should preselect primary time", () => {
    const view = customRender({ application: applicationFilledUpTo({ page: "page2" }) });
    expect(priorityRadio(view, "primary")).toBeChecked();
    expect(priorityRadio(view, "secondary")).not.toBeChecked();
  });
  test("priority select can be changed", async () => {
    const user = userEvent.setup();
    const view = customRender({ application: applicationFilledUpTo({ page: "page2" }) });
    await user.click(priorityRadio(view, "secondary"));
    expect(priorityRadio(view, "secondary")).toBeChecked();
    expect(priorityRadio(view, "primary")).not.toBeChecked();
  });

  test("selected time slots take the chosen priority", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    const view = customRender({ onSubmit });
    await user.click(priorityRadio(view, "secondary"));

    await user.click(within(getGrid(view)).getByLabelText(cellName("open", Weekday.Friday, 12 * 60)));
    await user.click(view.getByRole("button", { name: "submit" }));

    expect(onSubmit).toHaveBeenCalledWith({
      ...createMockSubmitValues([
        { day: Weekday.Friday, start: 12 * 60, end: 12 * 60 + STEP, priority: Priority.Secondary },
      ]),
      applicationSections: [
        expect.objectContaining({
          priority: Priority.Secondary,
          suitableTimeRanges: [expect.objectContaining({ priority: Priority.Secondary })],
        }),
      ],
    });
  });
});

const FORM_DAY = "application:TimeSelector.form.day";
const FORM_FROM = "application:TimeSelector.form.from";
const FORM_TO = "application:TimeSelector.form.to";

/** Picks a time in the time selector form, leaving out the fields not given. */
async function pickTime(
  form: HTMLElement,
  { day, from, to }: { day?: Weekday; from?: number; to?: number }
): Promise<void> {
  if (day != null) {
    await selectOption(within(form), FORM_DAY, weekdayLabel(day));
  }
  if (from != null) {
    await selectOption(within(form), FORM_FROM, hhmm(from));
  }
  if (to != null) {
    await selectOption(within(form), FORM_TO, hhmm(to));
  }
}

/** The options a select in the time selector form offers, by their labels. */
function getOptionLabels(form: HTMLElement, label: string): Promise<string[]> {
  return getSelectOptionLabels(within(form), label);
}

/** The label of the option a select in the time selector form shows as picked. */
function getPickedLabel(form: HTMLElement, label: string): string {
  return within(form).getByLabelText(label, { selector: "button" }).textContent ?? "";
}

describe("TimeSelector form alternative", () => {
  test("has a skip link from the calendar that opens the form tab and moves the focus to its first field", async () => {
    const user = userEvent.setup();
    const view = customRender({ application: applicationFilledUpTo({ page: "page2" }) });
    expect(view.queryByTestId("time-selector__form-0")).not.toBeInTheDocument();
    const link = view.getByRole("link", { name: "application:TimeSelector.skipToForm" });
    expect(link).toHaveAttribute("href", "#time-selector__form-0");

    await user.click(link);

    expect(view.getByRole("tab", { name: "application:TimeSelector.formLabel" })).toHaveAttribute(
      "aria-selected",
      "true"
    );
    const form = within(view.getByRole("tabpanel")).getByTestId("time-selector__form-0");
    expect(within(form).getByLabelText(FORM_DAY, { selector: "button" })).toHaveFocus();
  });

  test("moves the focus to the day field also when it is disabled, because no weekday is open", async () => {
    const user = userEvent.setup();
    const view = customRender({
      application: applicationFilledUpTo({ page: "page2" }),
      reservationUnitOpeningHours: [],
    });

    await user.click(view.getByRole("link", { name: "application:TimeSelector.skipToForm" }));

    const dayField = within(view.getByTestId("time-selector__form-0")).getByLabelText(FORM_DAY, { selector: "button" });
    expect(dayField).toHaveAttribute("aria-disabled", "true");
    expect(dayField).toHaveFocus();
  });

  test("names the priority and the problem of each listed time in text, not only in colour", async () => {
    const user = userEvent.setup();
    const view = customRender({ application: applicationFilledUpTo({ page: "page2" }) });
    // The mock has a long enough primary time on Wednesday. Add a too short secondary one on Friday.
    await user.click(view.getByRole("radio", { name: "application:Page2.priorityLabels.secondary" }));
    await user.click(within(getGrid(view)).getByLabelText(cellName("open", Weekday.Friday, 12 * 60)));

    const form = await openFormTab(view);
    const itemList = within(form).getAllByRole("listitem");
    const item = (day: Weekday) => itemList.find((li) => li.textContent?.includes(weekdayLabel(day))) ?? null;
    expect(item(Weekday.Wednesday)).toHaveTextContent("application:TimeSelector.form.priority.primary");
    expect(item(Weekday.Wednesday)).not.toHaveTextContent("application:TimeSelector.form.tooShort");
    expect(item(Weekday.Friday)).toHaveTextContent("application:TimeSelector.form.priority.secondary");
    expect(item(Weekday.Friday)).toHaveTextContent("application:TimeSelector.form.tooShort");

    // The remove button is reached out of the list context, so it names the priority too.
    expect(
      within(form).getByRole("button", {
        name: new RegExp(`removeTime.*${weekdayLabel(Weekday.Friday)}.*form\\.priority\\.secondary`),
      })
    ).toBeInTheDocument();
  });

  test("gives screen readers the long weekday name when the list shows the short one", async () => {
    const user = userEvent.setup();
    const view = customRender({ application: applicationFilledUpTo({ page: "page2" }) });
    // With the mock's Wednesday time, these make six times, so the list shows short weekday names.
    const addedDayList = [Weekday.Monday, Weekday.Tuesday, Weekday.Thursday, Weekday.Friday, Weekday.Saturday];
    for (const day of addedDayList) {
      await user.click(within(getGrid(view)).getByLabelText(cellName("open", day, 12 * 60)));
    }

    const form = await openFormTab(view);
    expect(within(form).getAllByRole("listitem")).toHaveLength(6);
    for (const day of addedDayList) {
      const shortName = within(form).getByText(`common:weekdayShortEnum.${day}`);
      expect(shortName).toHaveAttribute("aria-hidden", "true");
      const item = shortName.closest("li");
      expect(item).not.toBeNull();
      expect(
        within(item as HTMLElement).getByText(new RegExp(`^${weekdayLabel(day)} 12:00–12:15, `))
      ).not.toHaveAttribute("aria-hidden");
    }
  });

  test("a time can be added with the form and shows in the calendar", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    const view = customRender({ onSubmit });
    const form = await openFormTab(view);

    await pickTime(form, { day: Weekday.Thursday, from: 10 * 60, to: 12 * 60 });
    await user.click(within(form).getByRole("button", { name: "application:TimeSelector.form.add" }));

    expect(within(form).getByRole("status")).toHaveTextContent("application:TimeSelector.announcements.painted");
    expect(
      within(await openCalendarTab(view)).getByLabelText(cellName("primary", Weekday.Thursday, 10 * 60, 12 * 60))
    ).toHaveAttribute("aria-selected", "true");

    await user.click(view.getByRole("button", { name: "submit" }));
    expect(onSubmit).toHaveBeenCalledWith(
      createMockSubmitValues([{ day: Weekday.Thursday, start: 10 * 60, end: 12 * 60 }])
    );
  });

  test("a time can be removed with the form", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    const view = customRender({ application: applicationFilledUpTo({ page: "page2" }), onSubmit });
    const form = await openFormTab(view);

    await user.click(within(form).getByRole("button", { name: /application:TimeSelector\.form\.removeTime/ }));
    expect(within(form).getByText("application:TimeSelector.form.empty")).toBeInTheDocument();

    await user.click(view.getByRole("button", { name: "submit" }));
    expect(onSubmit).toHaveBeenCalledWith(createMockSubmitValues([]));
  });

  // Tuesday opens 10:00-12:00 and Thursday 14:00-15:00, every other day is closed.
  const twoDayList: TimeSelectorFragment[] = [
    {
      id: createNodeId("TimeSelector", 0),
      weekday: Weekday.Tuesday,
      isClosed: false,
      reservableTimes: [{ begin: "10:00:00", end: "12:00:00" }],
    },
    {
      id: createNodeId("TimeSelector", 1),
      weekday: Weekday.Thursday,
      isClosed: false,
      reservableTimes: [{ begin: "14:00:00", end: "15:00:00" }],
    },
  ];
  const quarters = (from: number, to: number) =>
    Array.from({ length: (to - from) / STEP + 1 }, (_, i) => hhmm(from + i * STEP));

  test("lists every day, but only the open days can be picked", async () => {
    const view = customRender({ reservationUnitOpeningHours: twoDayList, sectionOpeningHours: twoDayList });

    const options = await getSelectOptions(within(await openFormTab(view)), FORM_DAY);
    expect(options).toEqual(
      WEEKDAYS_SORTED.map((day) => ({
        label: weekdayLabel(day),
        disabled: day !== Weekday.Tuesday && day !== Weekday.Thursday,
      }))
    );
  });

  test("offers only the open start times of the day, and the end times the start reaches", async () => {
    const view = customRender({ reservationUnitOpeningHours: twoDayList, sectionOpeningHours: twoDayList });
    const form = await openFormTab(view);

    expect(await getOptionLabels(form, FORM_FROM)).toEqual(quarters(10 * 60, 11 * 60 + 45));
    await pickTime(form, { from: 11 * 60 });
    expect(await getOptionLabels(form, FORM_TO)).toEqual(quarters(11 * 60 + 15, 12 * 60));
  });

  test("starts on the first open time, an hour long", async () => {
    const view = customRender({ reservationUnitOpeningHours: twoDayList, sectionOpeningHours: twoDayList });
    const form = await openFormTab(view);

    expect(getPickedLabel(form, FORM_DAY)).toContain(weekdayLabel(Weekday.Tuesday));
    expect(getPickedLabel(form, FORM_FROM)).toContain("10:00");
    expect(getPickedLabel(form, FORM_TO)).toContain("11:00");
  });

  test("moves the times onto the opening hours of a newly picked day", async () => {
    const view = customRender({ reservationUnitOpeningHours: twoDayList, sectionOpeningHours: twoDayList });
    const form = await openFormTab(view);

    await pickTime(form, { day: Weekday.Thursday });

    expect(getPickedLabel(form, FORM_FROM)).toContain("14:00");
    expect(getPickedLabel(form, FORM_TO)).toContain("15:00");
    expect(await getOptionLabels(form, FORM_FROM)).toEqual(quarters(14 * 60, 14 * 60 + 45));
  });

  test("keeps an end time that the new start time still reaches", async () => {
    const view = customRender({ reservationUnitOpeningHours: twoDayList, sectionOpeningHours: twoDayList });
    const form = await openFormTab(view);

    await pickTime(form, { to: 12 * 60 });
    await pickTime(form, { from: 11 * 60 });

    expect(getPickedLabel(form, FORM_TO)).toContain("12:00");
  });
});

describe("TimeSelector with several reservation units", () => {
  // The shown unit opens Tuesday 10:00-12:00, and another unit in the section opens Tuesday 12:00-14:00.
  const tuesday = (index: number, begin: string, end: string): TimeSelectorFragment => ({
    id: createNodeId("TimeSelector", index),
    weekday: Weekday.Tuesday,
    isClosed: false,
    reservableTimes: [{ begin, end }],
  });
  const shownUnit = [tuesday(0, "10:00:00", "12:00:00")];
  const sectionUnitList = [...shownUnit, tuesday(1, "12:00:00", "14:00:00")];

  test("a time only another unit opens is closed, and a time no unit opens is unavailable", () => {
    const view = customRender({ reservationUnitOpeningHours: shownUnit, sectionOpeningHours: sectionUnitList });
    const calendar = getGrid(view);

    expect(within(calendar).getByLabelText(cellName("open", Weekday.Tuesday, 11 * 60))).not.toHaveAttribute(
      "aria-disabled"
    );
    expect(within(calendar).getByLabelText(cellName("closed", Weekday.Tuesday, 12 * 60))).not.toHaveAttribute(
      "aria-disabled"
    );
    expect(within(calendar).getByLabelText(cellName("unavailable", Weekday.Tuesday, 14 * 60))).toHaveAttribute(
      "aria-disabled",
      "true"
    );
  });

  test("a time only another unit opens can be painted", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    const view = customRender({
      onSubmit,
      reservationUnitOpeningHours: shownUnit,
      sectionOpeningHours: sectionUnitList,
    });

    await user.click(within(getGrid(view)).getByLabelText(cellName("closed", Weekday.Tuesday, 12 * 60)));
    await user.click(view.getByRole("button", { name: "submit" }));

    expect(onSubmit).toHaveBeenCalledWith(
      createMockSubmitValues([{ day: Weekday.Tuesday, start: 12 * 60, end: 12 * 60 + STEP }])
    );
  });

  test("a time no unit opens cannot be painted", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    const view = customRender({
      onSubmit,
      reservationUnitOpeningHours: shownUnit,
      sectionOpeningHours: sectionUnitList,
    });

    await user.click(within(getGrid(view)).getByLabelText(cellName("unavailable", Weekday.Tuesday, 14 * 60)));
    await user.click(view.getByRole("button", { name: "submit" }));

    expect(onSubmit).toHaveBeenCalledWith(createMockSubmitValues([]));
  });

  test("the form offers and adds times only another unit opens, but not ones no unit opens", async () => {
    const user = userEvent.setup();
    const view = customRender({ reservationUnitOpeningHours: shownUnit, sectionOpeningHours: sectionUnitList });
    const form = await openFormTab(view);

    await pickTime(form, { from: 13 * 60 });
    expect((await getOptionLabels(form, FORM_TO)).at(-1)).toBe("14:00");

    await pickTime(form, { from: 12 * 60, to: 13 * 60 });
    await user.click(within(form).getByRole("button", { name: "application:TimeSelector.form.add" }));
    expect(
      within(await openCalendarTab(view)).getByLabelText(
        cellName("primary", Weekday.Tuesday, 12 * 60, 13 * 60, { tooShort: true })
      )
    ).toBeInTheDocument();
  });

  test("a too short time is marked in the list too", async () => {
    const user = userEvent.setup();
    const view = customRender({ application: applicationFilledUpTo({ page: "page2" }) });
    await user.click(within(getGrid(view)).getByLabelText(cellName("open", Weekday.Tuesday, 14 * 60)));

    const itemList = within(await openFormTab(view)).getAllByRole("listitem");
    // An item shows both the short and the long weekday name, so look for the long one anywhere in it.
    const item = (day: Weekday) => itemList.find((li) => li.textContent?.includes(weekdayLabel(day))) ?? null;
    expect(item(Weekday.Tuesday)).toHaveTextContent("14:00–14:15");
    expect(item(Weekday.Tuesday)).toHaveAttribute("data-invalid");
    expect(item(Weekday.Tuesday)).toHaveTextContent("application:TimeSelector.form.tooShort");
    // Wednesday's 8 h primary time is long enough.
    expect(item(Weekday.Wednesday)).not.toHaveAttribute("data-invalid");
    expect(item(Weekday.Wednesday)).not.toHaveTextContent("application:TimeSelector.form.tooShort");
  });

  test("the legend explains closed and unavailable times apart", () => {
    const view = customRender({ reservationUnitOpeningHours: shownUnit, sectionOpeningHours: sectionUnitList });
    const legend = view.getByTestId("weekly-pattern__legend");

    expect(within(legend).getByText("application:TimeSelector.legend.closed")).toBeInTheDocument();
    expect(within(legend).getByText("application:TimeSelector.legend.unavailable")).toBeInTheDocument();
  });
});

describe("TimeSelector form focus", () => {
  test.each([
    [FORM_DAY, weekdayLabel(Weekday.Tuesday)],
    [FORM_FROM, hhmm(9 * 60)],
    [FORM_TO, hhmm(11 * 60)],
  ])("keeps the focus on the %s select after a pick", async (label, option) => {
    const view = customRender({ application: applicationFilledUpTo({ page: "page2" }) });
    const form = await openFormTab(view);
    await selectOption(within(form), label, option);
    expect(within(form).getByLabelText(label, { selector: "button" })).toHaveFocus();
  });
});
