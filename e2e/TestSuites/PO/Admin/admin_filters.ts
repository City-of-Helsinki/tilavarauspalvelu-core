import { expect, step } from "../../../lib/runtime";
import { PageObject } from "../../page-object";
import { ADMIN_FILTERS_CLEAR } from "../../Resources/texts_FI";
import { BROWSER_TIMEOUT_GLOBAL } from "../../Resources/variables";

/**
 * The filters of a seasonal application round's page and of its allocation view. A search writes the picked filters to
 * the URL, and each time the URL changes, the page fills the filters again from it. A filter picked before that is
 * lost, so check the filtered list before the next pick.
 */
export class AdminFilters extends PageObject {
  /** Clicks an option of a filter, which picks or unpicks it, and returns the filter's button, which shows the picks */
  private async clickTheOption(filter: string, option: string) {
    // HDS names a select's button by the label and a period, then by the picks
    const main_button = this.page.getByRole("combobox", { name: `${filter}.` });
    // A select is disabled until its options have loaded. The check waits as long as a click would.
    await expect(main_button, `${filter} has its options`).toBeEnabled({ timeout: BROWSER_TIMEOUT_GLOBAL });
    await this.pages.customKeywords.openSelectList(main_button);
    // An HDS Select has its options on the page only while its list is open
    await this.page.getByRole("option", { name: option, exact: true }).click();
    // The list stays open after a pick, because the user can pick several options
    await this.pages.customKeywords.closeSelectListIfOpen(main_button);
    return main_button;
  }

  /** Picks an option of a filter, and checks that the filter shows it. The list changes only with the search. */
  @step("admin_filters.Admin Picks The Filter")
  async adminPicksTheFilter(filter: string, option: string) {
    const main_button = await this.clickTheOption(filter, option);
    await expect(main_button, `${filter} shows ${option}`).toContainText(option);
  }

  /** Unpicks a picked option of a filter, and checks that the filter doesn't show it */
  @step("admin_filters.Admin Unpicks The Filter")
  async adminUnpicksTheFilter(filter: string, option: string) {
    const main_button = await this.clickTheOption(filter, option);
    await expect(main_button, `${filter} doesn't show ${option}`).not.toContainText(option);
  }

  @step("admin_filters.Admin Clicks Search")
  async adminClicksSearch() {
    await this.page.getByTestId("searchButton").click();
  }

  /** Searches with the start of a word, e.g. of a section's or an applicant's name */
  @step("admin_filters.Admin Searches With The Text")
  async adminSearchesWithTheText(text: string) {
    await this.page.locator("#search").fill(text);
    // The search reads the typed text from the input
    await expect(this.page.locator("#search")).toHaveValue(text);
    await this.adminClicksSearch();
  }

  /** Clears all the filters with the button beside their tags, which shows while the list is filtered */
  @step("admin_filters.Admin Clears The Filters")
  async adminClearsTheFilters() {
    await this.page.getByRole("button", { name: ADMIN_FILTERS_CLEAR, exact: true }).click();
  }
}
