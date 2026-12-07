import type { Locator } from "@playwright/test";
import { expect, step } from "../../../lib/runtime";
import { PageObject } from "../../page-object";
import {
  COOKIETEXT,
  OPENING_HOURS_CLOSED_WHOLE_DAY,
  OPENING_HOURS_END,
  OPENING_HOURS_EXCEPTION_SAVED,
  OPENING_HOURS_HOURS,
  OPENING_HOURS_MINUTES,
  OPENING_HOURS_SAVED,
  OPENING_HOURS_START,
  OPENING_HOURS_TYPE,
  OPENING_HOURS_WEEKDAYS,
} from "../../Resources/texts_FI";
import { BROWSER_TIMEOUT_GLOBAL } from "../../Resources/variables";

/**
 * The opening hours service (Aukiolosovellus, Hauki), where the admin sets a reservation unit's opening hours. The link
 * of the reservation unit editor opens it in a new tab and signs the admin in.
 */
export class AdminOpeningHours extends PageObject {
  /** Fills a time field, which has a field of its own for the hours and for the minutes. The time is like 09:00. */
  private async fillTime(fields: Locator, label: string, time: string) {
    const [hours = "", minutes = ""] = time.split(":");
    const time_field = fields.getByRole("group", { name: label });
    const hours_field = time_field.getByLabel(OPENING_HOURS_HOURS, { exact: true });
    const minutes_field = time_field.getByLabel(OPENING_HOURS_MINUTES, { exact: true });
    await hours_field.fill(hours);
    await minutes_field.fill(minutes);
    await expect(hours_field, `${label} has the hours of ${time}`).toHaveValue(hours);
    await expect(minutes_field, `${label} has the minutes of ${time}`).toHaveValue(minutes);
  }

  /**
   * Adds an opening period that begins today and is valid until further notice. A new period has the weekdays (ma–pe)
   * in one group, and the weekend (la–su) in another group that is closed. The keyword sets the type and the times of
   * the weekdays, and the weekend stays closed.
   */
  @step("admin_opening_hours.Admin Adds Opening Hours For Weekdays")
  async adminAddsOpeningHoursForWeekdays(opening_hours_type: string, opens: string, closes: string) {
    const add_button = this.page.getByTestId("add-new-opening-period-button");
    // The button shows when the service has loaded the reservation unit
    await expect(add_button, "The opening hours service shows the reservation unit").toBeVisible({
      timeout: BROWSER_TIMEOUT_GLOBAL,
    });
    // The cookie banner covers the buttons at the bottom of the form
    await this.pages.popups.userAcceptsCookiesIfDialogIsVisible(COOKIETEXT);
    await add_button.click();

    const weekdays = this.page.getByRole("group", { name: OPENING_HOURS_WEEKDAYS, exact: true });
    // HDS names the select's button by its label and the option that it shows
    const type_select = weekdays.getByRole("combobox", { name: OPENING_HOURS_TYPE });
    await this.pages.customKeywords.openSelectList(type_select);
    await this.page.getByRole("option", { name: opening_hours_type, exact: true }).click();
    // The list stays open after a pick within 200 ms of opening
    await this.pages.customKeywords.closeSelectListIfOpen(type_select);
    await expect(type_select, `The type of the weekdays' opening hours is ${opening_hours_type}`).toContainText(
      opening_hours_type
    );
    await this.fillTime(weekdays, OPENING_HOURS_START, opens);
    await this.fillTime(weekdays, OPENING_HOURS_END, closes);

    await this.page.getByTestId("submit-opening-hours-button").click();
    await expect(this.page.getByTestId("opening-period-form-success"), "The opening hours are saved").toContainText(
      OPENING_HOURS_SAVED
    );
  }

  /**
   * Adds an exception day that is closed for the whole day, e.g. 9.12.2026. A new exception day is today and closed,
   * and its end date follows a later start date.
   */
  @step("admin_opening_hours.Admin Adds Closed Exception Day")
  async adminAddsClosedExceptionDay(date: string) {
    await this.page.getByTestId("add-new-exception-opening-period-button").click();
    const start_date = this.page.getByTestId("exception-start-date");
    await start_date.clear();
    await start_date.pressSequentially(date);
    // The date input gives a typed date to the form when it loses the focus
    await start_date.press("Tab");
    await expect(start_date, `The exception day begins on ${date}`).toHaveValue(date);
    await expect(this.page.getByTestId("exception-end-date"), `The exception day ends on ${date}`).toHaveValue(date);
    // The radio says "koko päivän" only when the end date isn't after the start date
    await expect(
      this.page.getByRole("radio", { name: OPENING_HOURS_CLOSED_WHOLE_DAY, exact: true }),
      "The exception day is closed for the whole day"
    ).toBeChecked();

    await this.page.getByTestId("submit-opening-hours-button").click();
    // The toast of the weekdays' opening hours has the same test id, and it can still be shown
    await expect(
      this.page.getByTestId("opening-period-form-success").filter({ hasText: OPENING_HOURS_EXCEPTION_SAVED }),
      "The exception day is saved"
    ).toBeVisible();
  }
}
