import { cutName } from "../../../lib/locators";
import { expect, step } from "../../../lib/runtime";
import { PageObject } from "../../page-object";
import {
  ADMIN_ALLOCATION_ALL_SHOWN,
  ADMIN_ROUND_ALLOCATE,
  ADMIN_ROUND_APPLICATION_COUNT,
  ADMIN_ROUND_CREATION_FAILED,
  ADMIN_ROUND_DATE_NOT_AVAILABLE,
  ADMIN_ROUND_END_HANDLING,
  ADMIN_ROUND_END_HANDLING_ACCEPT,
  ADMIN_ROUND_END_HANDLING_DIALOG,
  ADMIN_ROUND_MADE_RESERVATIONS_TAB,
  ADMIN_ROUND_REJECTED_DATES_TAB,
  ADMIN_ROUND_SECTION_COUNT,
  ADMIN_ROUND_SEND_RESULTS,
  ADMIN_ROUND_STATUS_RESULTS_SENT,
  ADMIN_ROUND_VIEW,
  ADMIN_ROUNDS_PREVIOUS,
} from "../../Resources/texts_FI";
import type { SeasonalReservation } from "../../seasonal-reservation";

const pad2 = (value: number) => String(value).padStart(2, "0");

/** The list of seasonal application rounds and a round's page, where the admin ends the handling and sends results. */
export class AdminApplicationRounds extends PageObject {
  /** The round's card on the list of rounds. The rounds are loaded after the list opens, so the checks wait for it. */
  private roundCard(round_name: string) {
    return this.page
      .locator(".card--default")
      .filter({ has: this.page.getByRole("heading", { name: round_name, exact: true }) });
  }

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

  /** Checks the count on the round's card, e.g. "8 hakemusta". It has the applications that the admin can't see too. */
  @step("admin_application_rounds.Admin Checks The Count Of Applications On The Card")
  async adminChecksTheCountOfApplicationsOnTheCard(round_name: string, count: number) {
    const text = `${count} ${ADMIN_ROUND_APPLICATION_COUNT}`;
    await expect(
      this.roundCard(round_name).getByText(text, { exact: true }),
      `The round's card shows ${text}`
    ).toBeVisible();
  }

  @step("admin_application_rounds.Admin Opens The Application Round")
  async adminOpensTheApplicationRound(round_name: string, status: string) {
    const card = this.roundCard(round_name);
    await expect(card.getByTestId("card__tags"), `The round's card shows the status ${status}`).toContainText(status);
    await card.getByRole("link", { name: ADMIN_ROUND_VIEW }).click();
    await this.page.waitForURL((url) => /\/application-rounds\/\d+$/.test(url.pathname));
    await expect(this.roundHeading(round_name), "The round's page opens").toBeVisible();
  }

  /**
   * Opens a round whose results are sent. The list of rounds has such rounds in the table of its section "Edelliset
   * hakukierrokset", which is closed at first. The round's page shows the status "Lähetetty".
   */
  @step("admin_application_rounds.Admin Opens The Round From The Previous Rounds")
  async adminOpensTheRoundFromThePreviousRounds(round_name: string) {
    await this.page.getByRole("button", { name: ADMIN_ROUNDS_PREVIOUS, exact: true }).click();
    // The table writes at most 50 characters of a round's name
    await this.page
      .getByRole("region", { name: ADMIN_ROUNDS_PREVIOUS, exact: true })
      .getByRole("link", { name: round_name, exact: true })
      .click();
    await this.page.waitForURL((url) => /\/application-rounds\/\d+$/.test(url.pathname));
    await expect(
      this.roundTitle(round_name),
      `The round's page shows the status ${ADMIN_ROUND_STATUS_RESULTS_SENT}`
    ).toContainText(ADMIN_ROUND_STATUS_RESULTS_SENT);
  }

  @step("admin_application_rounds.Admin Opens The Allocation Of The Round")
  async adminOpensTheAllocationOfTheRound() {
    // The link shows while the round is in allocation and has applications
    await this.page.getByRole("link", { name: ADMIN_ROUND_ALLOCATE, exact: true }).click();
    // The view loses a tab click until it has opened its first unit: the unit is in the URL, and the count of the
    // sections shows. The count alone is not enough, because the round's page has one with the same words.
    await this.page.waitForURL(
      (url) => /\/application-rounds\/\d+\/allocation$/.test(url.pathname) && url.searchParams.has("unit")
    );
    await expect(this.page.getByText(ADMIN_ALLOCATION_ALL_SHOWN), "The allocation view opens").toBeVisible();
  }

  @step("admin_application_rounds.Admin Opens The Tab")
  async adminOpensTheTab(tab: string) {
    await this.page.getByRole("tab", { name: tab, exact: true }).click();
  }

  /**
   * Checks the whole list of the open tab: the names in a column of its table, which cuts them to `name_length`, and
   * the count above the table. HDS gives a table's cell the test id "<the column's key>-<the row>".
   */
  private async checkTheList(column: string, names: ReadonlyArray<string>, name_length: number, count_label: string) {
    const list = this.page.getByRole("tabpanel");
    await expect(list.getByTestId(new RegExp(`^${column}-\\d+$`)), `The list has only ${names.join(", ")}`).toHaveText(
      names.map((name) => cutName(name, name_length))
    );
    const count = `${names.length} ${count_label}`;
    await expect(list.getByText(count, { exact: true }), `The count is ${count}`).toBeVisible();
  }

  /** Checks the tab "Hakemukset", which is open when the round's page opens: only these applicants' applications */
  @step("admin_application_rounds.Admin Checks The Applications")
  async adminChecksTheApplications(applicants: ReadonlyArray<string>) {
    await this.checkTheList("applicant", applicants, 20, ADMIN_ROUND_APPLICATION_COUNT);
  }

  /** Checks the tab "Haetut vuorot": only these sections */
  @step("admin_application_rounds.Admin Checks The Applied Sections")
  async adminChecksTheAppliedSections(section_names: ReadonlyArray<string>) {
    await this.checkTheList("nameFi", section_names, 30, ADMIN_ROUND_SECTION_COUNT);
  }

  /** The section's row in the open tab, "Haetut vuorot" or "Jaetut vuorot" */
  private sectionRow(section_name: string) {
    return this.page.getByRole("row").filter({ hasText: section_name });
  }

  /** Checks the section's status in the tab "Haetut vuorot" */
  @step("admin_application_rounds.Admin Checks The Status Of The Applied Section")
  async adminChecksTheStatusOfTheAppliedSection(section_name: string, status: string) {
    await expect(
      this.sectionRow(section_name).getByTestId(/^status-\d+$/),
      `The status of ${section_name} is ${status}`
    ).toHaveText(status);
  }

  /**
   * Opens the application of the section from its applicant's link in the tab "Haetut vuorot". The application opens in
   * a new browser tab.
   */
  @step("admin_application_rounds.Admin Opens The Application Of The Applied Section")
  async adminOpensTheApplicationOfTheAppliedSection(section_name: string) {
    const [application_page] = await Promise.all([
      this.page.waitForEvent("popup"),
      this.sectionRow(section_name).getByRole("link").click(),
    ]);
    await this.session.switchTo(application_page);
    await this.page.waitForURL((url) => /\/applications\/\d+$/.test(url.pathname));
  }

  /** Checks the tab "Jaetut vuorot": only the allocated times of these sections */
  @step("admin_application_rounds.Admin Checks The Allocated Times")
  async adminChecksTheAllocatedTimes(section_names: ReadonlyArray<string>) {
    await this.checkTheList("application_event_name_fi", section_names, 23, ADMIN_ROUND_SECTION_COUNT);
  }

  /** Checks the time of the section in the tab "Jaetut vuorot", e.g. "Pe 10:00–12:00" */
  @step("admin_application_rounds.Admin Checks The Allocated Time Of The Section")
  async adminChecksTheAllocatedTimeOfTheSection(section_name: string, allocated_time: string) {
    await expect(
      this.sectionRow(section_name).getByTestId(/^allocated_time_of_week-\d+$/),
      `The allocated time of ${section_name} is ${allocated_time}`
    ).toHaveText(allocated_time);
  }

  /** Checks that the tab "Jaetut vuorot" has no time of the section. The count above the list shows after the load. */
  @step("admin_application_rounds.Admin Checks That The Section Has No Allocated Time")
  async adminChecksThatTheSectionHasNoAllocatedTime(section_name: string) {
    const count = new RegExp(`^\\d+ ${ADMIN_ROUND_SECTION_COUNT}$`);
    await expect(this.page.getByRole("tabpanel").getByText(count), "The allocated times have loaded").toBeVisible();
    await expect(this.sectionRow(section_name), `${section_name} has no allocated time`).toBeHidden();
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

  /** The link of the section's weekly time in the tab of the made reservations */
  private madeReservationsLink(section_name: string, time_of_week: string) {
    return this.page
      .getByRole("row")
      .filter({ hasText: section_name })
      .getByRole("link", { name: time_of_week, exact: true });
  }

  /**
   * Checks the made reservations' tab of the round: the section's row has its weekly time, e.g. "Ti 10:00–12:00",
   * which links to the first reservation of the section's series.
   */
  @step("admin_application_rounds.Admin Checks The Made Reservations Of The Section")
  async adminChecksTheMadeReservationsOfTheSection(section_name: string, time_of_week: string) {
    await this.page.getByRole("tab", { name: ADMIN_ROUND_MADE_RESERVATIONS_TAB, exact: true }).click();
    await expect(
      this.madeReservationsLink(section_name, time_of_week),
      `The section's time ${time_of_week} links to its reservations`
    ).toBeVisible();
  }

  /** Opens the section's series from the made reservations' tab: the page of the series' first reservation */
  @step("admin_application_rounds.Admin Opens The Series Of The Section")
  async adminOpensTheSeriesOfTheSection(section_name: string, time_of_week: string) {
    await this.adminChecksTheMadeReservationsOfTheSection(section_name, time_of_week);
    await this.madeReservationsLink(section_name, time_of_week).click();
    await this.page.waitForURL((url) => /\/reservations\/\d+$/.test(url.pathname));
  }

  /**
   * The link of a rejected date's time, e.g. "1.2.2027 08:00–10:00", in the tab of the rejected dates. It opens the
   * first reservation of the date's series.
   */
  private rejectedDateLink(rejected: SeasonalReservation) {
    const [begins, ends] = rejected.hours;
    return this.page
      .getByRole("tabpanel")
      .getByRole("link", { name: `${rejected.date} ${pad2(begins)}:00–${pad2(ends)}:00`, exact: true });
  }

  /**
   * Checks the tab of the dates that the round couldn't reserve, which a handled round has: the section's date is the
   * round's only one, with its time and the reason "Ei saatavilla", because another reservation had the time.
   */
  @step("admin_application_rounds.Admin Checks The Rejected Date Of The Round")
  async adminChecksTheRejectedDateOfTheRound(section_name: string, rejected: SeasonalReservation) {
    await this.page.getByRole("tab", { name: ADMIN_ROUND_REJECTED_DATES_TAB, exact: true }).click();
    const rows = this.page
      .getByRole("tabpanel")
      .getByRole("row")
      .filter({ has: this.page.getByRole("cell") });
    await expect(rows, "The round has one rejected date").toHaveCount(1);
    await expect(rows, `The date is of the section ${section_name}`).toContainText(section_name);
    await expect(
      this.rejectedDateLink(rejected),
      `The date is ${rejected.date} in test data created today`
    ).toBeVisible();
    await expect(rows, "The date wasn't available").toContainText(ADMIN_ROUND_DATE_NOT_AVAILABLE);
  }

  /** Opens the series of the rejected date from the link of its time, which opens in a new tab */
  @step("admin_application_rounds.Admin Opens The Series Of The Rejected Date")
  async adminOpensTheSeriesOfTheRejectedDate(rejected: SeasonalReservation) {
    const [reservation_page] = await Promise.all([
      this.page.waitForEvent("popup"),
      this.rejectedDateLink(rejected).click(),
    ]);
    await this.session.switchTo(reservation_page);
    await this.page.waitForURL((url) => /\/reservations\/\d+$/.test(url.pathname));
  }
}
