import { expect, step } from "../../../lib/runtime";
import { PageObject } from "../../page-object";
import {
  ADMIN_APPLICATION_REJECT,
  ADMIN_APPLICATION_REJECT_SECTION,
  ADMIN_APPLICATION_REJECT_UNIT,
  ADMIN_APPLICATION_RETURN,
  ADMIN_APPLICATION_RETURN_SECTION,
  ADMIN_APPLICATION_RETURN_UNIT,
  ADMIN_APPLICATION_UNIT_REJECTED,
} from "../../Resources/texts_FI";
import type { SectionToReject } from "../../Resources/variables";

/** The test id of the button that rejects one reservation unit of a section, or returns a rejected one */
const REJECT_BUTTON = /^reject-btn-\d+$/;

/**
 * The page of a seasonal application, which the lists of its round link to. It shows the application's status and its
 * sections, each with the reservation units that it asks for. While the round is in allocation, the admin can reject
 * the whole application, one section or one reservation unit of a section, and return them to handling. The page loads
 * the application again after each change, so its status and its sections change together.
 */
export class AdminApplication extends PageObject {
  /**
   * The section's block: its heading, which has the ids of the application and the section before the name, e.g.
   * "123-456 Maanantain vuoro 1", and under the heading the section's details
   */
  private section(section_name: string) {
    return this.page.getByRole("heading", { level: 2, name: section_name }).locator("..").locator("..");
  }

  /** The rows of the section's reservation units. The calendar of the section's times has rows too, without buttons. */
  private reservationUnitRows(section_name: string) {
    return this.section(section_name)
      .getByRole("row")
      .filter({ has: this.page.getByTestId(REJECT_BUTTON) });
  }

  /** Checks the status label beside the applicant's name, at the top of the page */
  @step("admin_application.Admin Checks The Status Of The Application")
  async adminChecksTheStatusOfTheApplication(applicant: string, status: string) {
    await expect(
      this.page.getByRole("heading", { level: 1, name: applicant, exact: true }).locator(".."),
      `The application's status is ${status}`
    ).toContainText(status);
  }

  /** Checks that all the section's reservation units have the label "Hylätty" and a button that returns them */
  @step("admin_application.Admin Checks That The Section Is Rejected")
  async adminChecksThatTheSectionIsRejected(section: SectionToReject) {
    await this.checkTheReservationUnits(section, ADMIN_APPLICATION_RETURN_UNIT, section.units.length);
  }

  /** Checks that all the section's reservation units have a button that rejects them, and none the label "Hylätty" */
  @step("admin_application.Admin Checks That The Section Is Not Rejected")
  async adminChecksThatTheSectionIsNotRejected(section: SectionToReject) {
    await this.checkTheReservationUnits(section, ADMIN_APPLICATION_REJECT_UNIT, 0);
  }

  /**
   * Checks the buttons of the section's reservation units, then the units, in order of preference, and the count of
   * rejected ones. The buttons are first because a click changes them: the rest is then read from the changed page.
   */
  private async checkTheReservationUnits({ name, units }: SectionToReject, button: string, rejected_count: number) {
    const rows = this.reservationUnitRows(name);
    await expect(rows.getByTestId(REJECT_BUTTON), `The buttons of ${name}'s units are "${button}"`).toHaveText(
      units.map(() => button)
    );
    await expect(rows, `${name} asks for ${units.join(", ")}`).toContainText(units);
    await expect(
      rows.filter({ hasText: ADMIN_APPLICATION_UNIT_REJECTED }),
      `${rejected_count} of ${name}'s units have the label "${ADMIN_APPLICATION_UNIT_REJECTED}"`
    ).toHaveCount(rejected_count);
  }

  /** Rejects all the section's reservation units with the button "Hylkää kaikki" */
  @step("admin_application.Admin Rejects The Section")
  async adminRejectsTheSection(section_name: string) {
    await this.section(section_name)
      .getByRole("button", { name: ADMIN_APPLICATION_REJECT_SECTION, exact: true })
      .click();
  }

  /** Returns a rejected section to handling with the button "Palauta kaikki" */
  @step("admin_application.Admin Returns The Section To Handling")
  async adminReturnsTheSectionToHandling(section_name: string) {
    await this.section(section_name)
      .getByRole("button", { name: ADMIN_APPLICATION_RETURN_SECTION, exact: true })
      .click();
  }

  /** Rejects all the application's sections with the button "Hylkää koko hakemus" */
  @step("admin_application.Admin Rejects The Whole Application")
  async adminRejectsTheWholeApplication() {
    await this.page.getByRole("button", { name: ADMIN_APPLICATION_REJECT, exact: true }).click();
  }

  /** Returns a rejected application to handling with the button "Palauta koko hakemus" */
  @step("admin_application.Admin Returns The Whole Application To Handling")
  async adminReturnsTheWholeApplicationToHandling() {
    await this.page.getByRole("button", { name: ADMIN_APPLICATION_RETURN, exact: true }).click();
  }
}
