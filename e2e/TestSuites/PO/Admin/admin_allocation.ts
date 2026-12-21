import { expect, step } from "../../../lib/runtime";
import { PageObject } from "../../page-object";
import {
  ADMIN_ALLOCATION_ACCEPT_2_HOURS,
  ADMIN_ALLOCATION_ALLOCATED,
  ADMIN_ALLOCATION_BEGINS,
  ADMIN_ALLOCATION_ENDS,
  ADMIN_ALLOCATION_WEEKDAY,
  ADMIN_TOAST_ALLOCATING_END,
  ADMIN_TOAST_ALLOCATING_START,
} from "../../Resources/texts_FI";

/** A seasonal application round's allocation view, where the admin gives the applications' sections their times. */
export class AdminAllocation extends PageObject {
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
   * Gives the selected 2-hour time, e.g. Tiistai 10:00–12:00, to the section whose card asks for it, and checks that
   * the calendar shows the time as allocated. The section's name is a heading only on its card under the form. The
   * first calendar cell of a time names the whole time, e.g. "Tiistai, 10:00–12:00, Jaettu vuoro".
   */
  @step("admin_allocation.Admin Allocates The Time To The Section")
  async adminAllocatesTheTimeToTheSection(section_name: string, weekday: string, begins: string, ends: string) {
    await expect(
      this.page.getByRole("heading", { name: section_name, exact: true }),
      `${section_name} asks for the time`
    ).toBeVisible();
    await this.page.getByRole("button", { name: ADMIN_ALLOCATION_ACCEPT_2_HOURS, exact: true }).click();
    await this.pages.popups.checkAndCloseTheToast(
      `${ADMIN_TOAST_ALLOCATING_START} "${section_name}" ${ADMIN_TOAST_ALLOCATING_END}`
    );
    // After an allocation the app clears the selected time, which closes the cards
    await expect(
      this.page.getByRole("gridcell", {
        name: `${weekday}, ${begins}–${ends}, ${ADMIN_ALLOCATION_ALLOCATED}`,
        exact: true,
      }),
      "The calendar shows the time as allocated"
    ).toBeVisible();
  }
}
