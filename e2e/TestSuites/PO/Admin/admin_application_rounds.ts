import { expect, step } from "../../../lib/runtime";
import { PageObject } from "../../page-object";
import {
  ADMIN_ROUND_ALLOCATE,
  ADMIN_ROUND_CREATION_FAILED,
  ADMIN_ROUND_END_HANDLING,
  ADMIN_ROUND_END_HANDLING_ACCEPT,
  ADMIN_ROUND_END_HANDLING_DIALOG,
  ADMIN_ROUND_MADE_RESERVATIONS_TAB,
  ADMIN_ROUND_SEND_RESULTS,
  ADMIN_ROUND_STATUS_RESULTS_SENT,
  ADMIN_ROUND_VIEW,
} from "../../Resources/texts_FI";

/** The list of seasonal application rounds and a round's page, where the admin ends the handling and sends results. */
export class AdminApplicationRounds extends PageObject {
  /** The round's heading on its page */
  private roundHeading(round_name: string) {
    return this.page.getByRole("heading", { level: 1, name: round_name, exact: true });
  }

  /**
   * The block of the round's heading and its status label, at the top of the round's page. The tabs under it list
   * the applications with status labels of their own, so the block is the first one with the heading and no tabs.
   */
  private roundTitle(round_name: string) {
    return this.page
      .locator("div")
      .filter({ has: this.roundHeading(round_name) })
      .filter({ hasNot: this.page.getByRole("tablist") })
      .first();
  }

  @step("admin_application_rounds.Admin Opens The Application Round")
  async adminOpensTheApplicationRound(round_name: string, status: string) {
    // The rounds are loaded after the list opens, so the checks wait for the round's card
    const card = this.page
      .locator(".card--default")
      .filter({ has: this.page.getByRole("heading", { name: round_name, exact: true }) });
    await expect(card.getByTestId("card__tags"), `The round's card shows the status ${status}`).toContainText(status);
    await card.getByRole("link", { name: ADMIN_ROUND_VIEW }).click();
    await this.page.waitForURL((url) => /\/application-rounds\/\d+$/.test(url.pathname));
    await expect(this.roundHeading(round_name), "The round's page opens").toBeVisible();
  }

  @step("admin_application_rounds.Admin Opens The Allocation Of The Round")
  async adminOpensTheAllocationOfTheRound() {
    // The link shows while the round is in allocation and has applications
    await this.page.getByRole("link", { name: ADMIN_ROUND_ALLOCATE, exact: true }).click();
    await this.page.waitForURL((url) => /\/application-rounds\/\d+\/allocation$/.test(url.pathname));
  }

  /**
   * Ends the round's handling, which makes the reservations of its allocated times. The button shows when no
   * application of the round is left in allocation. The page asks for the round's state every 10 s until the
   * reservations are made, and then the button sends the results.
   */
  @step("admin_application_rounds.Admin Ends The Handling Of The Round")
  async adminEndsTheHandlingOfTheRound() {
    await this.page.getByRole("button", { name: ADMIN_ROUND_END_HANDLING, exact: true }).click();
    await this.page
      .getByRole("dialog", { name: ADMIN_ROUND_END_HANDLING_DIALOG })
      .getByRole("button", { name: ADMIN_ROUND_END_HANDLING_ACCEPT, exact: true })
      .click();

    const send_results = this.page.getByRole("button", { name: ADMIN_ROUND_SEND_RESULTS, exact: true });
    const creation_failed = this.page.getByRole("button", { name: ADMIN_ROUND_CREATION_FAILED, exact: true });
    await expect(send_results.or(creation_failed), "The making of the reservations ends").toBeVisible({
      timeout: 60_000,
    });
    await expect(creation_failed, "The reservations are made").toBeHidden();
    await expect(send_results, "The results can be sent").toBeEnabled();
  }

  /** Sends the results to the applicants, and checks that the round's status changes and the send button goes */
  @step("admin_application_rounds.Admin Sends The Results Of The Round")
  async adminSendsTheResultsOfTheRound(round_name: string) {
    const send_results = this.page.getByRole("button", { name: ADMIN_ROUND_SEND_RESULTS, exact: true });
    await send_results.click();
    await this.page
      .getByRole("dialog", { name: ADMIN_ROUND_SEND_RESULTS })
      .getByRole("button", { name: ADMIN_ROUND_SEND_RESULTS, exact: true })
      .click();
    await expect(this.roundTitle(round_name), "The round's status changes").toContainText(
      ADMIN_ROUND_STATUS_RESULTS_SENT
    );
    await expect(send_results, "The results can't be sent again").toBeHidden();
  }

  /**
   * Checks the made reservations' tab of the round: the section's row has its weekly time, e.g. "Ti 10:00–12:00",
   * which links to the first reservation of the section's series.
   */
  @step("admin_application_rounds.Admin Checks The Made Reservations Of The Section")
  async adminChecksTheMadeReservationsOfTheSection(section_name: string, time_of_week: string) {
    await this.page.getByRole("tab", { name: ADMIN_ROUND_MADE_RESERVATIONS_TAB, exact: true }).click();
    const row = this.page.getByRole("row").filter({ hasText: section_name });
    await expect(
      row.getByRole("link", { name: time_of_week, exact: true }),
      `The section's time ${time_of_week} links to its reservations`
    ).toBeVisible();
  }
}
