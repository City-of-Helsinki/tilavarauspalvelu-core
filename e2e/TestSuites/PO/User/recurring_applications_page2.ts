import type { Locator } from "@playwright/test";
import { expect, step } from "../../../lib/runtime";
import { PageObject } from "../../page-object";
import {
  CALENDAR_STEP_MINUTES,
  clockOf,
  clockTimes,
  errorSummaryTimes,
  listedTimeName,
  minutesOf,
  selectedTimesAsShown,
} from "../../recurring-times";
import {
  RECURRING_BOOKING_CALENDAR_FI,
  RECURRING_BOOKING_ERROR_SUMMARY,
  RECURRING_BOOKING_FORM_ADD,
  RECURRING_BOOKING_FORM_ADDED,
  RECURRING_BOOKING_FORM_DAY,
  RECURRING_BOOKING_FORM_FROM,
  RECURRING_BOOKING_FORM_TAB,
  RECURRING_BOOKING_FORM_TO,
  RECURRING_BOOKING_FREE_CELL,
  RECURRING_BOOKING_NAME,
  RECURRING_BOOKING_NO_SELECTED_TIMES,
  RECURRING_BOOKING_REMOVE_TIME,
  RECURRING_BOOKING_SELECTED_TIMES,
  RECURRING_BOOKING_TYPE_OF_BOOKING_REQUEST_GROUP,
  RECURRING_BOOKING_UNAVAILABLE_CELL,
  RECURRING_BOOKING_UNIT_SELECT,
  RECURRING_BOOKING_WEEKDAYS,
} from "../../Resources/texts_FI";

/** The start of the calendar cell that ends at `time`, e.g. "20:45" for "21:00" */
function cellStartBefore(time: string): string {
  return clockOf(minutesOf(time) - CALENDAR_STEP_MINUTES);
}

/** The end of the calendar cell that starts at `time`, e.g. "19:15" for "19:00" */
function cellEndAfter(time: string): string {
  return clockOf(minutesOf(time) + CALENDAR_STEP_MINUTES);
}

/** Expected texts for a check's message, so that a passing check shows them in the report too */
function listed(texts: ReadonlyArray<string>): string {
  return texts.length > 0 ? texts.join("; ") : "none";
}

/** How long a finger rests on a calendar cell before a drag paints instead of scrolling (the app's LONG_PRESS_MS) */
const LONG_PRESS_MS = 350;

/** The middle of an element on the screen, where a finger touches it */
async function centerOf(element: Locator): Promise<{ x: number; y: number }> {
  const box = await element.boundingBox();
  if (box == null) {
    throw new Error("The element to touch is not on the screen");
  }
  return { x: box.x + box.width / 2, y: box.y + box.height / 2 };
}

/** The touches of a touch event for dispatchEvent: one finger at the point, or none once the finger lifts */
function fingerAt({ x, y }: { x: number; y: number }, lifted = false) {
  const touch = [{ identifier: 0, clientX: x, clientY: y }];
  return { touches: lifted ? [] : touch, targetTouches: lifted ? [] : touch, changedTouches: touch };
}

/**
 * Page 2 of the seasonal application: the type of the time requests, then two tabs, one with the calendar where the
 * times are painted and one with the form that adds times and lists the selected times, and the error summary under
 * the sections. Only the open tab's panel is on the page, so each keyword opens the tab it needs.
 */
export class RecurringApplicationsPage2 extends PageObject {
  /** The application's calendar, where the times are painted */
  private get calendar() {
    return this.page.getByRole("grid", { name: RECURRING_BOOKING_CALENDAR_FI });
  }

  /**
   * The calendar cell that starts at `time`. A cell is named by its weekday, its time and its state, e.g.
   * "Torstai, 19:00–19:15, Varattavissa tässä tilassa". The first cell of a time names the whole time instead.
   */
  private cellAt(weekday: string, time: string) {
    return this.calendar.getByRole("gridcell", { name: new RegExp(`^${weekday}, ${time}–`) });
  }

  /** The form in its tab. It also holds the list of the selected times. */
  private get form() {
    return this.page.getByTestId("time-selector__form-0");
  }

  /** A select of the form. HDS names its button by the label and a period, then by the pick. */
  private formSelect(label: string) {
    return this.form.getByRole("combobox", { name: `${label}.` });
  }

  /** The summary under the sections that tells why page 2 can't be continued */
  private get errorSummary() {
    return this.page.getByTestId("application__page2--error-summary");
  }

  /** The error summary's link to the section, named by the section's name on page 1 and the error's title */
  private errorLink(error_title: string) {
    return this.errorSummary.getByRole("link", { name: `${RECURRING_BOOKING_NAME}: ${error_title}`, exact: true });
  }

  /** The Continue button. Page 3's has the same id. */
  private get continueButton() {
    return this.page.locator("#button__application--next");
  }

  /**
   * Opens a tab, unless it's open. Only the open tab's panel is on the page. Both tabs show the same times, and the
   * form resets to its first picks each time its tab opens.
   *
   * On a phone the tab row is wider than the screen, and HDS moves the row to show the tab that gets the focus. A mouse
   * click focuses the tab when the button goes down, so the release can land beside the moved tab, and the click is
   * lost. A tap presses and releases in one go, like a finger, so a phone taps the tab.
   */
  private async showTab(name: string) {
    const tab = this.page.getByRole("tab", { name, exact: true });
    if ((await tab.getAttribute("aria-selected")) !== "true") {
      if (this.isMobile) {
        await tab.tap();
      } else {
        await tab.click();
      }
    }
    await expect(tab, `The tab "${name}" is open`).toHaveAttribute("aria-selected", "true");
  }

  /**
   * Drags from the cell that starts at `from` to the cell that ends at `to`, on one weekday: with the mouse, or on a
   * phone with a finger
   */
  private async drag(weekday: string, from: string, to: string) {
    if (this.isMobile) {
      await this.touchDrag(weekday, from, to);
    } else {
      await this.cellAt(weekday, from).dragTo(this.cellAt(weekday, cellStartBefore(to)));
    }
  }

  /**
   * A finger rests on the first cell for the long press, which starts painting unless the cell is closed, then moves to
   * the last cell and lifts. The calendar finds the cell under the finger by its place on the screen, so the drag
   * starts with the first cell in the middle of the screen, away from the edges where painting scrolls the page.
   */
  private async touchDrag(weekday: string, from: string, to: string) {
    const first = this.cellAt(weekday, from);
    await first.evaluate((cell) => cell.scrollIntoView({ block: "center", inline: "center", behavior: "instant" }));
    const start = await centerOf(first);
    const end = await centerOf(this.cellAt(weekday, cellStartBefore(to)));
    const paints = (await first.getAttribute("aria-disabled")) !== "true";
    await first.dispatchEvent("touchstart", fingerAt(start));
    await this.page.waitForTimeout(LONG_PRESS_MS);
    if (paints) {
      await expect(this.calendar, "The long press starts painting").toHaveAttribute("data-touch-painting", "");
    }
    await first.dispatchEvent("touchmove", fingerAt(end));
    await first.dispatchEvent("touchend", fingerAt(end, true));
  }

  /** Checks the first and the last cell from `from` to `to`: no time on them, and the state */
  private async expectCellsToBe(weekday: string, from: string, to: string, state: string) {
    const last = cellStartBefore(to);
    await expect(this.cellAt(weekday, from), `${weekday} ${from} is ${state}`).toHaveAccessibleName(
      `${weekday}, ${from}–${cellEndAfter(from)}, ${state}`
    );
    await expect(this.cellAt(weekday, last), `${weekday} ${last} is ${state}`).toHaveAccessibleName(
      `${weekday}, ${last}–${to}, ${state}`
    );
  }

  /** Picks an option of a form select, and checks that the select shows it */
  private async pickInTheForm(label: string, option: string) {
    const main_button = this.formSelect(label);
    await this.pages.customKeywords.openSelectList(main_button);
    // A click on the option that is picked already does nothing
    await this.form.getByRole("option", { name: option, exact: true }).click();
    // An option picked within 200 ms of opening leaves the HDS Select list open
    await this.pages.customKeywords.closeSelectListIfOpen(main_button);
    await expect(main_button, `${label} shows ${option}`).toContainText(option);
  }

  /** Opens a form select, checks that it offers exactly these options in this order, none disabled, and closes it */
  private async expectFormOptions(label: string, options: string[], description: string) {
    const main_button = this.formSelect(label);
    await this.pages.customKeywords.openSelectList(main_button);
    // An HDS Select has its options on the page only while its list is open
    await expect(this.form.getByRole("option"), `${label} offers ${description}`).toHaveText(options);
    await expect(this.form.getByRole("option", { disabled: true }), `${label} has no disabled options`).toHaveCount(0);
    await this.pages.customKeywords.closeSelectListIfOpen(main_button);
  }

  @step("recurring_applications_page2.User Selects Type Of The Booking Request")
  async userSelectsTypeOfTheBookingRequest(type_of_booking_request_txt: string) {
    // The radio buttons above the tabs set the type of the painted and added times. The circle of a radio's label is
    // drawn over its input, so a click on the input would hit the label.
    const types = this.page.getByRole("group", { name: RECURRING_BOOKING_TYPE_OF_BOOKING_REQUEST_GROUP, exact: true });
    await types.getByText(type_of_booking_request_txt, { exact: true }).click();
    await expect(
      types.getByRole("radio", { name: type_of_booking_request_txt, exact: true }),
      "The type of the times is selected"
    ).toBeChecked();
  }

  @step("recurring_applications_page2.User Clicks Available Seasonal Booking Times For")
  async userClicksAvailableSeasonalBookingTimesFor(name_of_the_unit: string) {
    await this.showTab(RECURRING_BOOKING_CALENDAR_FI);
    // HDS names the button by the label and a period, then by the pick
    const main_button = this.page.getByRole("combobox", { name: `${RECURRING_BOOKING_UNIT_SELECT}.` });
    // A click right after page 2 opens can leave the list closed, so the click repeats until the list is open
    await this.pages.customKeywords.openSelectList(main_button);
    await this.page.getByRole("option", { name: name_of_the_unit, exact: true }).click();
    await this.pages.customKeywords.closeSelectListIfOpen(main_button);
    // The button shows the picked unit, whose opening hours the calendar shows
    await expect(main_button, "The calendar shows the unit's times").toContainText(name_of_the_unit);
  }

  /** Paints the times of one weekday, from `from` to `to`, in the calendar with the type selected before. */
  @step("recurring_applications_page2.User Selects The Times For Recurring Application")
  async userSelectsTheTimesForRecurringApplication(weekday: string, from: string, to: string) {
    await this.showTab(RECURRING_BOOKING_CALENDAR_FI);
    await this.drag(weekday, from, to);
    // The first cell of a painted run is named after the whole run
    await expect(this.cellAt(weekday, from), `The calendar has ${weekday} ${from}–${to} painted`).toHaveAccessibleName(
      new RegExp(`^${weekday}, ${from}–${to}, `)
    );
  }

  /**
   * Drags over the times of one weekday, and leaves the checks to the caller. The cell the drag starts on decides what
   * the whole drag does: from a free cell it paints the selected type, from a time of the selected type it erases, and
   * from a time of the other type it paints the selected type over. A drag that starts on a closed cell does nothing,
   * and closed cells are never painted.
   */
  @step("recurring_applications_page2.User Drags Over The Times")
  async userDragsOverTheTimes(weekday: string, from: string, to: string) {
    await this.showTab(RECURRING_BOOKING_CALENDAR_FI);
    await this.drag(weekday, from, to);
  }

  /** Paints with the keyboard: focuses the first cell, then presses Shift+↓ once for each cell after it */
  @step("recurring_applications_page2.User Selects The Times With The Keyboard")
  async userSelectsTheTimesWithTheKeyboard(weekday: string, from: string, to: string) {
    await this.showTab(RECURRING_BOOKING_CALENDAR_FI);
    await this.cellAt(weekday, from).focus();
    // Shift stays down: releasing it ends the sweep, and a sweep that starts on a painted cell erases
    await this.page.keyboard.down("Shift");
    try {
      for (let cell = minutesOf(from) + CALENDAR_STEP_MINUTES; cell < minutesOf(to); cell += CALENDAR_STEP_MINUTES) {
        await this.page.keyboard.press("ArrowDown");
      }
    } finally {
      await this.page.keyboard.up("Shift");
    }
  }

  /** Space on a cell paints it if it's free, or erases it if it has a time of the selected type */
  @step("recurring_applications_page2.User Toggles The Time With The Keyboard")
  async userTogglesTheTimeWithTheKeyboard(weekday: string, time: string) {
    await this.showTab(RECURRING_BOOKING_CALENDAR_FI);
    await this.cellAt(weekday, time).focus();
    await this.page.keyboard.press("Space");
  }

  /** A tap on a cell paints it if it's free, or erases it if it has a time of the selected type */
  @step("recurring_applications_page2.User Toggles The Time With A Tap")
  async userTogglesTheTimeWithATap(weekday: string, time: string) {
    await this.showTab(RECURRING_BOOKING_CALENDAR_FI);
    await this.cellAt(weekday, time).tap();
  }

  /** Adds a time of the selected type with the form, and leaves the checks of the added time to the caller */
  @step("recurring_applications_page2.User Adds The Times With The Form")
  async userAddsTheTimesWithTheForm(weekday: string, from: string, to: string) {
    await this.showTab(RECURRING_BOOKING_FORM_TAB);
    // Picking a day or a start can move the later picks onto open times, so the picks go in order: day, start, end
    await this.pickInTheForm(RECURRING_BOOKING_FORM_DAY, weekday);
    await this.pickInTheForm(RECURRING_BOOKING_FORM_FROM, from);
    await this.pickInTheForm(RECURRING_BOOKING_FORM_TO, to);
    await this.form.getByRole("button", { name: RECURRING_BOOKING_FORM_ADD, exact: true }).click();
  }

  /** Checks the day, the start and the end that the form's selects show */
  @step("recurring_applications_page2.User Checks The Form Picks")
  async userChecksTheFormPicks(weekday: string, from: string, to: string) {
    await this.showTab(RECURRING_BOOKING_FORM_TAB);
    for (const [label, pick] of [
      [RECURRING_BOOKING_FORM_DAY, weekday],
      [RECURRING_BOOKING_FORM_FROM, from],
      [RECURRING_BOOKING_FORM_TO, to],
    ] as const) {
      await expect(this.formSelect(label), `${label} shows ${pick}`).toContainText(pick);
    }
  }

  /** Checks that the form offers every day. A day that no unit of the application opens would be disabled. */
  @step("recurring_applications_page2.User Checks The Form Days")
  async userChecksTheFormDays() {
    await this.showTab(RECURRING_BOOKING_FORM_TAB);
    const days = RECURRING_BOOKING_WEEKDAYS.map(([, day]) => day);
    await this.expectFormOptions(RECURRING_BOOKING_FORM_DAY, days, listed(days));
  }

  /** Picks the day, and checks the starts the form offers: every 15 minutes from `first` to `last` */
  @step("recurring_applications_page2.User Checks The Form Start Times")
  async userChecksTheFormStartTimes(weekday: string, first: string, last: string) {
    await this.showTab(RECURRING_BOOKING_FORM_TAB);
    await this.pickInTheForm(RECURRING_BOOKING_FORM_DAY, weekday);
    await this.expectFormOptions(
      RECURRING_BOOKING_FORM_FROM,
      clockTimes(first, last),
      `${first}–${last}, every 15 minutes`
    );
  }

  /** Picks the day and the start, and checks the ends the form offers: every 15 minutes from `first` to `last` */
  @step("recurring_applications_page2.User Checks The Form End Times")
  async userChecksTheFormEndTimes(weekday: string, from: string, first: string, last: string) {
    await this.showTab(RECURRING_BOOKING_FORM_TAB);
    await this.pickInTheForm(RECURRING_BOOKING_FORM_DAY, weekday);
    await this.pickInTheForm(RECURRING_BOOKING_FORM_FROM, from);
    await this.expectFormOptions(
      RECURRING_BOOKING_FORM_TO,
      clockTimes(first, last),
      `${first}–${last}, every 15 minutes`
    );
  }

  /**
   * Checks the form's status message for screen readers, e.g. "Lisätty: Keskiviikko 10:00–12:00" for the last added
   * time. The message is lost when the form's tab closes, so this keyword doesn't open the tab.
   */
  @step("recurring_applications_page2.User Checks The Form Announces The Added Time")
  async userChecksTheFormAnnouncesTheAddedTime(weekday: string, from: string, to: string) {
    const text = `${RECURRING_BOOKING_FORM_ADDED}: ${weekday} ${from}–${to}`;
    await expect(this.form.getByRole("status"), `The form says: ${text}`).toHaveText(text);
  }

  /** Removes a time, written as in `recurring-times.ts`, with its × button in the list of the selected times */
  @step("recurring_applications_page2.User Removes The Selected Time")
  async userRemovesTheSelectedTime(time: string) {
    await this.showTab(RECURRING_BOOKING_FORM_TAB);
    await this.form
      .getByRole("button", { name: `${RECURRING_BOOKING_REMOVE_TIME} ${listedTimeName(time)}`, exact: true })
      .click();
  }

  /**
   * Checks that the calendar has one time from `from` to `to` of the type, with exactly this message on it, or with no
   * message when none is given
   */
  @step("recurring_applications_page2.User Checks The Painted Times")
  async userChecksThePaintedTimes(weekday: string, from: string, to: string, type: string, message = "") {
    await this.showTab(RECURRING_BOOKING_CALENDAR_FI);
    // The first cell of a time names the whole time. A message, like a too short time's, follows the type.
    const name = `${weekday}, ${from}–${to}, ${type}${message ? `, ${message}` : ""}`;
    await expect(this.cellAt(weekday, from), `The calendar has ${name}`).toHaveAccessibleName(name);
  }

  /** Checks that the first and the last cell from `from` to `to` are free */
  @step("recurring_applications_page2.User Checks The Times Are Free")
  async userChecksTheTimesAreFree(weekday: string, from: string, to: string) {
    await this.showTab(RECURRING_BOOKING_CALENDAR_FI);
    await this.expectCellsToBe(weekday, from, to, RECURRING_BOOKING_FREE_CELL);
  }

  /** Checks that the first and the last cell from `from` to `to` are closed in every unit of the application */
  @step("recurring_applications_page2.User Checks The Times Are Closed")
  async userChecksTheTimesAreClosed(weekday: string, from: string, to: string) {
    await this.showTab(RECURRING_BOOKING_CALENDAR_FI);
    await this.expectCellsToBe(weekday, from, to, RECURRING_BOOKING_UNAVAILABLE_CELL);
    // Disabled for assistive technology too, as the grey shows on screen
    for (const time of [from, cellStartBefore(to)]) {
      await expect(this.cellAt(weekday, time), `${weekday} ${time} is disabled`).toHaveAttribute(
        "aria-disabled",
        "true"
      );
    }
  }

  /**
   * Checks that the list of the selected times shows exactly these times, written as in `recurring-times.ts`, e.g.
   * "To 19:00–21:00 E", and marks the too short ones invalid, and that the calendar has as many painted cells as the
   * times cover. With no times, the list says so and the calendar has no painted cells. It opens both tabs, so it also
   * checks that a tab change keeps the times.
   */
  @step("recurring_applications_page2.User Checks The Selected Times")
  async userChecksTheSelectedTimes(...times: string[]) {
    const shown = selectedTimesAsShown(times);
    await this.showTab(RECURRING_BOOKING_FORM_TAB);
    // An item shows its weekday, shortened in a long list, and its time. Its hidden text names the whole time, its type
    // and its problem for screen readers. The item also holds the × button.
    const list = this.form.getByRole("list", { name: RECURRING_BOOKING_SELECTED_TIMES, exact: true });
    await expect(list.locator("li > span:not([aria-hidden])"), `The list has: ${listed(shown.list)}`).toHaveText(
      shown.list
    );
    await expect(
      list.locator("li[data-invalid] > span:not([aria-hidden])"),
      `The list marks as invalid: ${listed(shown.invalid)}`
    ).toHaveText(shown.invalid);
    if (times.length === 0) {
      await expect(
        this.form.getByText(RECURRING_BOOKING_NO_SELECTED_TIMES, { exact: true }),
        "The list says no times are selected"
      ).toBeVisible();
    }
    await this.showTab(RECURRING_BOOKING_CALENDAR_FI);
    // A cell with a time on it is selected, so the count covers every cell, not only the first and the last
    await expect(
      this.calendar.getByRole("gridcell", { selected: true }),
      `The calendar has ${shown.cells} painted cells, those of the selected times`
    ).toHaveCount(shown.cells);
  }

  /**
   * Checks that page 2 can't be continued: Continue is disabled, and the error summary has the section's error with
   * this title and text. An error about some times also lists exactly these times under the text, written as in
   * `recurring-times.ts`.
   */
  @step("recurring_applications_page2.User Checks Continue Is Disabled")
  async userChecksContinueIsDisabled(error_title: string, error_text: string, ...flagged_times: string[]) {
    await expect(this.continueButton, "Continue is disabled").toBeDisabled();
    await expect(this.errorSummary, `The error summary says: ${RECURRING_BOOKING_ERROR_SUMMARY}`).toContainText(
      RECURRING_BOOKING_ERROR_SUMMARY
    );
    await expect(this.errorLink(error_title), `The error summary links: ${error_title}`).toBeVisible();
    await expect(this.errorSummary, `The error summary says: ${error_text}`).toContainText(error_text);
    // Only an error about some times has a list of them, named by the text. Without one, a check would always pass.
    if (flagged_times.length > 0) {
      const flagged = errorSummaryTimes(flagged_times);
      await expect(
        this.errorSummary.getByRole("list", { name: error_text, exact: true }).getByRole("listitem"),
        `The error summary lists: ${listed(flagged)}`
      ).toHaveText(flagged);
    }
  }

  /** Follows the section's link in the error summary, which opens the section and moves the focus to its heading */
  @step("recurring_applications_page2.User Follows The Error Summary Link")
  async userFollowsTheErrorSummaryLink(error_title: string) {
    await this.errorLink(error_title).click();
    const heading = this.page.getByRole("button", { name: RECURRING_BOOKING_NAME, exact: true });
    await expect(heading, `The section's heading "${RECURRING_BOOKING_NAME}" has the focus`).toBeFocused();
    // The page scrolls smoothly up to the heading. A drag that starts while it scrolls could miss its cells.
    await expect(heading, `The section's heading "${RECURRING_BOOKING_NAME}" is in view`).toBeInViewport({ ratio: 1 });
  }

  /** Checks that page 2 can be continued: Continue is enabled, and there's no error summary */
  @step("recurring_applications_page2.User Checks Continue Is Enabled")
  async userChecksContinueIsEnabled() {
    await expect(this.continueButton, "Continue is enabled").toBeEnabled();
    await expect(this.errorSummary, "There is no error summary").toBeHidden();
  }

  @step("recurring_applications_page2.User Clicks Continue Button")
  async userClicksContinueButton() {
    // This is the same in page 3
    await this.pages.customKeywords.clickAndWaitForPage(this.continueButton);
  }
}
