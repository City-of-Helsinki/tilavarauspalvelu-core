import { cutName } from "../../../lib/locators";
import { expect, step } from "../../../lib/runtime";
import { PageObject } from "../../page-object";
import {
  ADMIN_ALLOCATION_ACCEPT_2_HOURS,
  ADMIN_ALLOCATION_ALLOCATED,
  ADMIN_ALLOCATION_BEGINS,
  ADMIN_ALLOCATION_CLEAR_FILTERS,
  ADMIN_ALLOCATION_ENDS,
  ADMIN_ALLOCATION_WEEKDAY,
  ADMIN_FILTERS_SHOW_MORE,
  ADMIN_TOAST_ALLOCATING_END,
  ADMIN_TOAST_ALLOCATING_START,
} from "../../Resources/texts_FI";

/** A seasonal application round's allocation view, where the admin gives the applications' sections their times. */
export class AdminAllocation extends PageObject {
  /** The tab of a reservation unit. The tabs cut the units' names to 35 characters. */
  private reservationUnitTab(reservation_unit: string) {
    return this.page.getByRole("tab", { name: cutName(reservation_unit, 35), exact: true });
  }

  /** The card under the form of a section that asks for the selected time. Only the cards have headings with its name. */
  private cardHeading(section_name: string) {
    return this.page.getByRole("heading", { name: section_name, exact: true });
  }

  /** The button that gives the selected 2-hour time to the section whose card asks for it */
  private get allocateButton() {
    return this.page.getByRole("button", { name: ADMIN_ALLOCATION_ACCEPT_2_HOURS, exact: true });
  }

  /**
   * Opens the tab of a reservation unit. The view opens on the first one that the admin handles. The calendar shows the
   * old unit's times until the new unit's have loaded, so check the sections first: their count shows after the load.
   */
  @step("admin_allocation.Admin Opens The Reservation Unit")
  async adminOpensTheReservationUnit(reservation_unit: string) {
    await this.reservationUnitTab(reservation_unit).click();
  }

  /**
   * Checks the sections that can be picked in the reservation unit whose tab is open, by the labels of their radio
   * buttons, and the count above them, e.g. "Kaikki 5 tulosta näytetty", or "2 / 5" when filters leave some out. The
   * count includes the rejected sections, which can't be picked.
   */
  @step("admin_allocation.Admin Checks The Sections Of The Reservation Unit")
  async adminChecksTheSectionsOfTheReservationUnit(
    reservation_unit: string,
    section_names: ReadonlyArray<string>,
    count: string
  ) {
    await expect(this.reservationUnitTab(reservation_unit), `The tab of ${reservation_unit} is open`).toHaveAttribute(
      "aria-selected",
      "true"
    );
    await expect(this.page.getByText(count, { exact: true }), `The count is ${count}`).toBeVisible();
    await expect(
      this.page.locator('input[id^="applicationSection-"]:enabled + label').filter({ visible: true }),
      `Only ${section_names.join(", ")} can be picked`
    ).toHaveText(section_names);
  }

  /** Shows the filters after the first four */
  @step("admin_allocation.Admin Shows More Filters")
  async adminShowsMoreFilters() {
    await this.page.getByRole("button", { name: ADMIN_FILTERS_SHOW_MORE, exact: true }).click();
  }

  /** Clears the filters with the button beside the count, which shows while filters leave sections out */
  @step("admin_allocation.Admin Clears The Filters Of The Sections")
  async adminClearsTheFiltersOfTheSections() {
    await this.page.getByRole("button", { name: ADMIN_ALLOCATION_CLEAR_FILTERS, exact: true }).click();
  }

  /** A select of the form beside the calendar. HDS names its button by the label and a period, then by the pick. */
  private formSelect(label: string) {
    return this.page.getByRole("combobox", { name: `${label}.` });
  }

  /** Picks an option of a form select, and checks that the select shows it */
  private async pickInTheForm(label: string, option: string) {
    const main_button = this.formSelect(label);
    await this.pages.customKeywords.openSelectList(main_button);
    // An HDS Select has its options on the page only while its list is open
    await this.page.getByRole("option", { name: option, exact: true }).click();
    // An option picked within 200 ms of opening leaves the HDS Select list open
    await this.pages.customKeywords.closeSelectListIfOpen(main_button);
    await expect(main_button, `${label} shows ${option}`).toContainText(option);
  }

  /**
   * Selects a time with the form beside the calendar, e.g. Tiistai 10:00–12:00. The weekday starts the selection, so
   * it is picked first. The cards of the sections that ask for the time show under the form.
   */
  @step("admin_allocation.Admin Selects The Time")
  async adminSelectsTheTime(weekday: string, begins: string, ends: string) {
    await this.pickInTheForm(ADMIN_ALLOCATION_WEEKDAY, weekday);
    await this.pickInTheForm(ADMIN_ALLOCATION_BEGINS, begins);
    await this.pickInTheForm(ADMIN_ALLOCATION_ENDS, ends);
  }

  /**
   * Checks what the calendar tells about a time, e.g. that it is allocated. The first calendar cell of a time names the
   * whole time, e.g. "Tiistai, 10:00–12:00, Jaettu vuoro".
   */
  @step("admin_allocation.Admin Checks The Time In The Calendar")
  async adminChecksTheTimeInTheCalendar(weekday: string, begins: string, ends: string, state: string) {
    await expect(
      this.page.getByRole("gridcell", { name: `${weekday}, ${begins}–${ends}, ${state}`, exact: true }),
      `The calendar shows the time as ${state}`
    ).toBeVisible();
  }

  /** Checks that the section asks for the selected 2-hour time and can get it, without giving it */
  @step("admin_allocation.Admin Checks That The Section Can Get The Time")
  async adminChecksThatTheSectionCanGetTheTime(section_name: string) {
    await expect(this.cardHeading(section_name), `${section_name} asks for the time`).toBeVisible();
    await expect(this.allocateButton, "The time can be allocated").toBeEnabled();
  }

  /**
   * Checks that the section asks for the selected 2-hour time but can't get it. The card doesn't tell the reason: the
   * calendar does (Admin Checks The Time In The Calendar).
   */
  @step("admin_allocation.Admin Checks That The Section Cannot Get The Time")
  async adminChecksThatTheSectionCannotGetTheTime(section_name: string) {
    await expect(this.cardHeading(section_name), `${section_name} asks for the time`).toBeVisible();
    await expect(this.allocateButton, "The time can't be allocated").toBeDisabled();
  }

  /**
   * Gives the selected 2-hour time, e.g. Tiistai 10:00–12:00, to the section whose card asks for it, and checks that
   * the calendar shows the time as allocated
   */
  @step("admin_allocation.Admin Allocates The Time To The Section")
  async adminAllocatesTheTimeToTheSection(section_name: string, weekday: string, begins: string, ends: string) {
    await expect(this.cardHeading(section_name), `${section_name} asks for the time`).toBeVisible();
    await this.allocateButton.click();
    await this.pages.popups.checkAndCloseTheToast(
      `${ADMIN_TOAST_ALLOCATING_START} "${section_name}" ${ADMIN_TOAST_ALLOCATING_END}`
    );
    // After an allocation the app clears the selected time, which closes the cards
    await this.adminChecksTheTimeInTheCalendar(weekday, begins, ends, ADMIN_ALLOCATION_ALLOCATED);
  }
}
