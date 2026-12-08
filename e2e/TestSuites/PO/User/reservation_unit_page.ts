import { pricePattern } from "../../../lib/locators";
import { expect, step } from "../../../lib/runtime";
import { PageObject } from "../../page-object";
import { TEXT_CHECK_TIMEOUT } from "../../Resources/variables";

/**
 * A reservation unit's page on the customer site: its name, its unit (toimipiste), its description, its reservation
 * settings and its price.
 */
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

  /** Checks the reservation settings: the durations in the header, and the sentences of "Varauksen tiedot" in order */
  @step("reservation_unit_page.Check The Reservation Settings")
  async checkTheReservationSettings(header_duration: string, reservation_info: string[]) {
    await expect(
      this.page.getByText(header_duration, { exact: true }),
      `The header shows ${header_duration}`
    ).toBeVisible();
    await expect(
      this.page.getByTestId("reservation-unit__reservation-info").locator("p"),
      "Varauksen tiedot shows the settings"
    ).toContainText(reservation_info);
  }

  /**
   * Checks the price in the header, e.g. "Maksuton". The header has the price of today, also when the page is open on a
   * later day.
   */
  @step("reservation_unit_page.Check The Price In The Header")
  async checkThePriceInTheHeader(price: string) {
    // The header is the block of the reservation unit's name. The price of a selected time can also be "Maksuton".
    const header = this.page.locator("h1").locator("..");
    await expect(header.getByText(pricePattern(price)), `The header's price is ${price}`).toBeVisible({
      timeout: TEXT_CHECK_TIMEOUT,
    });
  }
}
