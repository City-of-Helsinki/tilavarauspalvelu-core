import { expect, step } from "../../../lib/runtime";
import { PageObject } from "../../page-object";
import { ADMIN_EDITOR_NEW_HEADING, ADMIN_UNIT_CREATE_RESERVATION_UNIT } from "../../Resources/texts_FI";

/** The admin UI's units (Toimipisteet): the list with its search, and a unit's page. */
export class AdminUnits extends PageObject {
  @step("admin_units.Admin Searches Unit And Opens It")
  async adminSearchesUnitAndOpensIt(unit_name: string) {
    // The search form takes the search of the URL when the page opens, which would empty a search typed before. The
    // list loads after that.
    await expect(this.page.locator("td").getByRole("link").first(), "The list of units shows").toBeVisible();
    await this.page.locator("#search").fill(unit_name);
    // The search reads the typed text from the input
    await expect(this.page.locator("#search")).toHaveValue(unit_name);
    await this.page.getByTestId("searchButton").click();
    // The search goes to the URL, and the list shows the units that it finds
    await this.page.waitForURL((url) => url.searchParams.get("search") === unit_name);
    await this.page.locator("td").getByRole("link", { name: unit_name, exact: true }).click();
    // The unit's page opens. Its content is waited for by the keywords that use it.
    await this.page.waitForURL((url) => /\/units\/\d+\/?$/.test(url.pathname));
  }

  /** Opens the editor of a new reservation unit from the unit's page, and checks that the editor is for this unit */
  @step("admin_units.Admin Clicks Create New Reservation Unit")
  async adminClicksCreateNewReservationUnit(unit_name: string) {
    // The button is disabled until the unit's spaces have loaded, and the click waits for it
    await this.page.getByRole("button", { name: ADMIN_UNIT_CREATE_RESERVATION_UNIT, exact: true }).click();
    await this.page.waitForURL((url) => url.pathname.endsWith("/reservation-units/new"));
    await expect(this.page.locator("h1"), "The editor of a new reservation unit opens").toHaveText(
      ADMIN_EDITOR_NEW_HEADING,
      { useInnerText: true }
    );
    // The editor shows the unit's name under the heading when the unit has loaded
    await expect(
      this.page.getByText(unit_name, { exact: true }).first(),
      `The new reservation unit is in ${unit_name}`
    ).toBeVisible();
  }
}
