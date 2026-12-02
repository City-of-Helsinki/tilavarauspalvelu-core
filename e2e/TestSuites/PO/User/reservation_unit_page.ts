import { expect, step } from "../../../lib/runtime";
import { PageObject } from "../../page-object";
import { TEXT_CHECK_TIMEOUT } from "../../Resources/variables";

/** A reservation unit's page on the customer site: its name, its unit (toimipiste) and its description. */
export class ReservationUnitPage extends PageObject {
  @step("reservation_unit_page.Check The Reservation Unit Info")
  async checkTheReservationUnitInfo(name: string, location: string, description: string) {
    await expect(this.page.locator("h1"), "The page's heading is the reservation unit's name").toHaveText(name, {
      useInnerText: true,
      timeout: TEXT_CHECK_TIMEOUT,
    });
    // The name of the unit (toimipiste) is the heading under the reservation unit's name
    await expect(
      this.page.getByRole("heading", { level: 2, name: location, exact: true }),
      `The reservation unit is in ${location}`
    ).toBeVisible();
    await expect(
      this.page.getByTestId("reservation-unit__description"),
      "The page shows the description"
    ).toContainText(description);
  }
}
