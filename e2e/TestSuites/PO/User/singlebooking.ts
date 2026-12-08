import type { Locator } from "@playwright/test";
import { pricePattern, reachesState } from "../../../lib/locators";
import { expect, step, log } from "../../../lib/runtime";
import { PageObject } from "../../page-object";
import { SEARCH_NO_RESULTS } from "../../Resources/texts_FI";

/** The single booking search page. */
export class Singlebooking extends PageObject {
  /** The result cards. While a search loads, they are the previous search's. */
  private get results() {
    return this.page.getByTestId("list-with-pagination__list--container");
  }

  /**
   * Writes a date in a date field, e.g. 9.12.2026, or empties the field. The field gives a typed date to the form when
   * it loses the focus.
   */
  private async fillDate(field: Locator, date: string) {
    await field.clear();
    await field.pressSequentially(date);
    await field.press("Tab");
    await expect(field, `The date field has ${date === "" ? "no date" : date}`).toHaveValue(date);
  }

  @step("singlebooking.Search Units By Name")
  async searchUnitsByName(search_text: string) {
    await this.page.locator("input#search").fill(search_text);
    // The search reads the typed text from the input
    await expect(this.page.locator("input#search")).toHaveValue(search_text);
    // Click  button[type="submit"]
    await this.page.getByTestId("searchButton").click();
    // Check if actual results are found
    await this.page.getByTestId("list-with-pagination__list--container").waitFor({ state: "visible" });
  }

  @step("singlebooking.Click Searched Unit")
  async clickSearchedUnit(searched_text: string) {
    // expect waits until the search results are the searched unit only
    await expect(this.page.getByTestId("list-with-pagination__list--container").locator("h2")).toHaveText([
      searched_text,
    ]);
    await this.page.locator("h2").locator(`text="${searched_text}"`).click();
  }

  /**
   * Searches by the name, the dates and "Näytä vain vapaana olevat tilat". The dates are like 9.12.2026, and an empty
   * end date searches from the start date on. The search writes its filters in the URL, so the keyword waits for them
   * there.
   */
  @step("singlebooking.Search Units By Name And Dates")
  async searchUnitsByNameAndDates(search_text: string, start_date: string, end_date: string, only_free: boolean) {
    await this.page.locator("input#search").fill(search_text);
    await expect(this.page.locator("input#search")).toHaveValue(search_text);
    await this.fillDate(this.page.getByTestId("search-form__filter--fields--startDate"), start_date);
    await this.fillDate(this.page.getByTestId("search-form__filter--fields--endDate"), end_date);
    await this.page.locator("#showOnlyReservable").setChecked(only_free);
    await this.page.getByTestId("searchButton").click();
    // A function is checked at each navigation. The URL has no empty date.
    await expect(this.page, "The search has the name, the dates and the free units filter").toHaveURL(
      (url) =>
        url.searchParams.get("textSearch") === search_text &&
        url.searchParams.get("startDate") === start_date &&
        (url.searchParams.get("endDate") ?? "") === end_date &&
        url.searchParams.get("showOnlyReservable") === String(only_free)
    );
  }

  /**
   * Checks that the search found only the unit, and its card: the unit (toimipiste), the infos in their order (e.g. the
   * type, the price, the persons and the access type) and the tag. The tag is the first free time, e.g.
   * "10.12.2026 09:00", or "Suljettu" when the unit is closed on all the searched days.
   */
  @step("singlebooking.Check The Search Result")
  async checkTheSearchResult(name: string, location: string, infos: string[], tag: string) {
    await expect(this.results.locator("h2"), `The search found only ${name}`).toHaveText([name]);
    await expect(this.results.getByTestId("card__content"), `The card's unit is ${location}`).toHaveText(location);
    // The card's texts are paragraphs: the unit, then the infos. An info is its paragraph's whole text, and pricePattern
    // leaves out a price's spaces, dash styles and ",00" decimals.
    await expect(this.results.locator("p"), `The card shows ${infos.join(", ")}`).toContainText(
      infos.map((info) => pricePattern(info))
    );
    await expect(this.results.getByTestId("card__tags"), `The card's tag is ${tag}`).toHaveText(tag);
  }

  @step("singlebooking.Check The Search Has No Results")
  async checkTheSearchHasNoResults() {
    await expect(this.page.getByTestId("list-with-pagination__hit-count"), "The search found nothing").toHaveText(
      SEARCH_NO_RESULTS
    );
    await expect(this.results.locator("h2"), "The search shows no cards").toHaveCount(0);
  }

  /** Opens the advanced search if the search field isn't visible. */
  @step("singlebooking.Click Advanced Search If Search Not Visible")
  async clickAdvancedSearchIfSearchNotVisible() {
    const search_visible = await reachesState(this.page.locator("#search"), "visible", 5000);

    if (!search_visible) {
      await log("Search input is not visible. Clicking advanced search");
      // Tää ei klikkaa oikeasti
      await this.page.getByTestId("show-all__toggle-button").click();
      await expect(this.page.locator("#search")).toBeVisible({ timeout: 5000 });
    } else {
      await log("Search input is visible. No further action required.", { level: "DEBUG" });
    }
  }
}
