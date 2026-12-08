import { pricePattern, reachesState } from "../../../lib/locators";
import { step, expect, log } from "../../../lib/runtime";
import { PageObject } from "../../page-object";

/** The calendar for choosing a booking's time: on a unit's page, and for a booking's new time. */
export class ReservationCalendar extends PageObject {
  /**
   * Checks that the calendar has no free times on the closed day and has some on the open day, e.g. 9.12.2026 and
   * 10.12.2026. The calendar shows the week of the quick reservation's date. A time that can't be booked has the class
   * rbc-timeslot-inactive.
   */
  @step("reservation_calendar.Check The Day Is Closed In The Calendar")
  async checkTheDayIsClosedInTheCalendar(closed_day: string, open_day: string) {
    const free_times = (date: string) => {
      const [day = 0, month = 0, year = 0] = date.split(".").map(Number);
      // The first column has the hours, then come the days from Monday. getDay() is 0 on Sunday.
      const column = ((new Date(year, month - 1, day).getDay() + 6) % 7) + 2;
      return this.page.locator(`.rbc-time-column:nth-child(${column}) .rbc-time-slot:not(.rbc-timeslot-inactive)`);
    };
    // A free time on the open day shows that the calendar has the week's times
    await expect(free_times(open_day).first(), `The calendar has free times on ${open_day}`).toBeVisible();
    await expect(free_times(closed_day), `The calendar has no free times on ${closed_day}`).toHaveCount(0);
  }

  @step("reservation_calendar.Select Duration Calendar")
  async selectDurationCalendar(duration: string) {
    // Click  [data-testid="reservation__input--duration"] >> id=duration-toggle-button
    await this.page
      .getByTestId("calendar-controls__duration")
      .locator("#calendar-controls__duration-main-button")
      .click();
    await this.page.getByRole("option", { name: duration, exact: true }).click();
    // An option picked within 200 ms of opening leaves the HDS Select list open
    await this.pages.customKeywords.closeSelectListIfOpen("#calendar-controls__duration-main-button");
  }

  @step("reservation_calendar.Click And Store Free Reservation Time")
  async clickAndStoreFreeReservationTime() {
    await this.page.locator("#calendar-controls__time-main-button").click();
    // The list is open when its options are shown
    await expect(this.page.locator("#calendar-controls__time-option-0"), "The time selection list opens").toBeVisible({
      timeout: 5000,
    });

    // Check if enough time slots are available for the current day
    const time_slot_exists = await reachesState(this.page.locator("#calendar-controls__time-option-2"), "attached");
    if (!time_slot_exists) {
      const available_slots = await this.page.locator('[id^="calendar-controls__time-option-"]').count();
      throw new Error(
        `Not enough available time slots for the current day. Expected at least 3 slots, but found ${available_slots}. Try selecting a different date or time range.`
      );
    }

    const calendar_control_time_of_third_free_slot = await this.page
      .locator("#calendar-controls__time-option-2")
      .innerText();
    this.state.calendarControlTimeOfFreeSlot = calendar_control_time_of_third_free_slot;
    // Clicking the current time would unselect it and keep the continue button disabled
    const selected_time = this.page
      .locator("#calendar-controls__time-main-button")
      .getByText(this.state.calendarControlTimeOfFreeSlot, { exact: true });
    const is_current_time = await selected_time.count();
    if (is_current_time > 0) {
      await log(`${this.state.calendarControlTimeOfFreeSlot} is the current time, changing to a different time`);
      await this.changingTimeAgain();
    } else {
      await log(`Attempting to select time: ${this.state.calendarControlTimeOfFreeSlot}`);
      await this.page.locator("#calendar-controls__time-option-2").click();
    }
    await this.page
      .locator("#calendar-controls__time-main-button")
      .getByText(this.state.calendarControlTimeOfFreeSlot, { exact: true })
      .first()
      .waitFor({ state: "visible", timeout: 5000 });
    await this.pages.customKeywords.closeSelectListIfOpen("#calendar-controls__time-main-button");
  }

  @step("reservation_calendar.Changing Time Again")
  async changingTimeAgain() {
    // Check if the 4th time slot is available
    const time_slot_exists = await reachesState(this.page.locator("#calendar-controls__time-option-3"), "attached");
    if (!time_slot_exists) {
      const available_slots = await this.page.locator('[id^="calendar-controls__time-option-"]').count();
      throw new Error(
        `Not enough available time slots to change time. Expected at least 4 slots, but found ${available_slots}. Try selecting a different date or time range.`
      );
    }

    const calendar_control_time_of_fourth_free_slot = await this.page
      .locator("#calendar-controls__time-option-3")
      .innerText();
    this.state.calendarControlTimeOfFreeSlot = calendar_control_time_of_fourth_free_slot;
    await log(`Selecting alternative time: ${this.state.calendarControlTimeOfFreeSlot}`);
    await this.page.locator("#calendar-controls__time-option-3").click();
  }

  @step("reservation_calendar.Get Current Date From Datepicker")
  async getCurrentDateFromDatepicker() {
    // ${value}=  Browser.Get Attribute  id=reservationDialog.date  value
    const value = await this.page.locator("#controlled-date-input__date").inputValue();
    await log(`The value of the quick reservation date is: ${value}`);
    return value;
  }

  @step("reservation_calendar.Click Continue Button")
  async clickContinueButton() {
    await this.page.getByTestId("reservation__button--continue").click();
    // Continuing opens the terms step of the edit
    await this.page
      .locator('[for="cancellation-and-payment-terms-terms-accepted"]')
      .waitFor({ state: "visible", timeout: 15_000 });
  }

  @step("reservation_calendar.User Click Reservation Calendar Toggle Button")
  async userClickReservationCalendarToggleButton() {
    // The next click waits until the calendar's animation has ended
    await this.page.getByTestId("calendar-controls__toggle-button").click();
  }

  /**
   * Checks the price of the selected time in the controls under the calendar, e.g. "Hinta: 20,00 €". The open controls
   * show the price.
   */
  @step("reservation_calendar.Check The Price In The Calendar Controls")
  async checkThePriceInTheCalendarControls(price_with_text: string) {
    // pricePattern leaves out spaces, dash styles and ",00" decimals
    await expect(
      this.page.getByTestId("calendar-controls__price"),
      `The price under the calendar is ${price_with_text}`
    ).toHaveText(pricePattern(price_with_text), { useInnerText: true });
  }
}
