import { graphqlErrorsIn } from "../../../lib/responses";
import { expect, step } from "../../../lib/runtime";
import { PageObject } from "../../page-object";
import { BROWSER_TIMEOUT_GLOBAL } from "../../Resources/variables";

/** The booking form's continue and cancel buttons. */
export class ReservationLownav extends PageObject {
  @step("reservation_lownav.Click Submit Button Continue")
  async clickSubmitButtonContinue() {
    // The click waits until the button is enabled
    await this.pages.customKeywords.clickAndWaitForPage(this.page.getByTestId("reservation__button--continue"));
  }

  /**
   * Cancels the booking on the booking form, before its details are sent: the booking is deleted, and the unit's page
   * opens. The page opens also when the delete fails, so the delete's own response tells how it went.
   */
  @step("reservation_lownav.Click Cancel Button And Check The Booking Is Deleted")
  async clickCancelButtonAndCheckTheBookingIsDeleted() {
    const [response] = await Promise.all([
      this.page.waitForResponse(
        (candidate) =>
          candidate.url().includes("/graphql") && (candidate.request().postData() ?? "").includes("DeleteReservation"),
        { timeout: BROWSER_TIMEOUT_GLOBAL }
      ),
      this.page.getByTestId("reservation__button--cancel").click(),
    ]);
    expect(response.ok(), `The delete succeeds (HTTP ${response.status()})`).toBe(true);
    expect(await graphqlErrorsIn(response, 20_000), "The delete has no errors").toBe(false);
    // graphqlErrorsIn returns false also for a body that it can't read, so the delete's result is checked too
    const result = (await response.json()) as { data?: { deleteTentativeReservation?: { deleted?: boolean } } };
    expect(result.data?.deleteTentativeReservation?.deleted, "The booking is deleted").toBe(true);
    await expect(this.page.locator("#quick-reservation"), "The unit's page opens").toBeVisible({
      timeout: BROWSER_TIMEOUT_GLOBAL,
    });
  }
}
