/**
 * A customer's application page, opened from "Omat hakemukset". When the round's results are sent, its first tab lists
 * the approved reservations: a block for each section, with the section's count of reservations, weekly time and unit
 * next to its heading, and when the block is open, the tables of the section's series and of their reservations. The
 * other tab shows the application.
 */
import type { Locator } from "@playwright/test";
import { expect, step } from "../../../lib/runtime";
import { PageObject } from "../../page-object";
import {
  APPLICATION_CANCEL_RESERVATION,
  APPLICATION_DATE,
  APPLICATION_RESERVATION_CANCELLED,
  APPLICATION_RESERVATION_COUNT,
  APPLICATION_RESERVATION_MOVED,
  APPLICATION_RESERVATION_REJECTED,
  APPLICATION_RESERVATIONS_TAB,
  APPLICATION_STATUS_HANDLED,
  APPLICATION_TAB,
  APPLICATION_TIME,
  APPLICATION_VIEW,
  RECURRING_BOOKING_WEEKDAYS,
} from "../../Resources/texts_FI";
import { HANDLED_ROUND_UNIT, UNIT_LOCATION } from "../../Resources/variables";
import type { HandledRoundSection } from "../../Resources/variables";
import type { SeasonalReservation } from "../../seasonal-reservation";

/** The status label of a reservation in the table of the reservations. A reservation as the round made it has none. */
const STATUS_LABELS = {
  reserved: "",
  rejected: APPLICATION_RESERVATION_REJECTED,
  denied: APPLICATION_RESERVATION_REJECTED,
  cancelled: APPLICATION_RESERVATION_CANCELLED,
  moved: APPLICATION_RESERVATION_MOVED,
} as const;

export class ApplicationView extends PageObject {
  /** The section's heading. The list of its count of reservations, weekly time and unit is next to it. */
  private sectionHeading(section_name: string) {
    return this.page.getByRole("heading", { level: 2, name: section_name, exact: true });
  }

  /** The section's block: its heading, the list next to it, and the section's tables while the block is open */
  private section(section_name: string) {
    return this.sectionHeading(section_name).locator("..").locator("..");
  }

  /** The rows of a table, without its header row */
  private rows(table: Locator) {
    return table.getByRole("row").filter({ has: this.page.getByRole("cell") });
  }

  /** The table of the section's reservations, the one with a date column. The table of the series has none. */
  private reservationsTable(section_name: string) {
    return this.section(section_name)
      .getByRole("table")
      .filter({ has: this.page.getByRole("columnheader", { name: APPLICATION_DATE, exact: true }) });
  }

  private seriesTable(section_name: string) {
    return this.section(section_name)
      .getByRole("table")
      .filter({ hasNot: this.page.getByRole("columnheader", { name: APPLICATION_DATE, exact: true }) });
  }

  /**
   * Opens the application from "Omat hakemukset": the card with the round's name and the organisation, whose status is
   * "Käsitelty" when the round's results are sent. The application's page opens on the approved reservations.
   */
  @step("application_view.User Opens The Application")
  async userOpensTheApplication(round_name: string, organisation: string) {
    const card = this.page
      .locator(".card--default")
      .filter({ has: this.page.getByRole("heading", { name: round_name, exact: true }) })
      .filter({ hasText: organisation });
    await expect(
      card.getByTestId("card__tags"),
      `The application's status is ${APPLICATION_STATUS_HANDLED}`
    ).toContainText(APPLICATION_STATUS_HANDLED);
    await card.getByRole("link", { name: APPLICATION_VIEW, exact: true }).click();
    await this.page.waitForURL((url) => /\/applications\/\d+\/view$/.test(url.pathname));
    await expect(
      this.page.getByRole("heading", { level: 1, name: round_name, exact: true }),
      "The application's page opens"
    ).toBeVisible();
    await expect(
      this.page.getByRole("tab", { name: APPLICATION_RESERVATIONS_TAB, exact: true }),
      "The page shows the approved reservations"
    ).toHaveAttribute("aria-selected", "true");
  }

  /**
   * Checks the list next to the section's heading: the count of its reservations, its weekly time and its unit, e.g.
   * "3 varausta", "Ma 8–10" and "Maksuton KAUSIVARAUS yksikkö (AUTOMAATIOTESTI ÄLÄ POISTA), Harakka, piilokoju". A date
   * that the round couldn't reserve isn't a reservation, so the count leaves it out.
   */
  @step("application_view.User Checks The Section")
  async userChecksTheSection(section: HandledRoundSection, reservation_count: number) {
    const [short_weekday] = RECURRING_BOOKING_WEEKDAYS[section.weekday];
    await expect(
      this.sectionHeading(section.name).locator("..").getByRole("listitem"),
      "The section's count of reservations, weekly time and unit"
    ).toHaveText(
      [
        `${reservation_count} ${APPLICATION_RESERVATION_COUNT}`,
        `${short_weekday} ${section.begins}–${section.ends}`,
        `${HANDLED_ROUND_UNIT}, ${UNIT_LOCATION}`,
      ],
      { useInnerText: true }
    );
  }

  /** Checks the section's series in the table "Kausivaraukset": its unit, weekday and time, e.g. Maanantai 8–10 */
  @step("application_view.User Checks The Series Of The Section")
  async userChecksTheSeriesOfTheSection(section: HandledRoundSection) {
    const [, weekday] = RECURRING_BOOKING_WEEKDAYS[section.weekday];
    const series = this.rows(this.seriesTable(section.name));
    await expect(series, "The section has one series").toHaveCount(1);
    await expect(series.getByRole("link", { name: HANDLED_ROUND_UNIT }), "The series' unit").toBeVisible();
    await expect(series.getByRole("cell", { name: weekday, exact: true }), "The series' weekday").toBeVisible();
    // On a desktop, the time's cell has the weekday for phones hidden in it
    await expect(series.getByLabel(APPLICATION_TIME, { exact: true }), "The series' time").toHaveText(
      `${section.begins}–${section.ends}`,
      { useInnerText: true }
    );
  }

  /**
   * Checks the section's reservations in the table "Varaukset", in date order: each one's date, time and status, and
   * whether it can be cancelled. A date that the round couldn't reserve and a denied reservation are "Hylätty", a
   * cancelled one "Peruttu", and one at other hours than the section's "Muokattu". The customer can cancel the
   * reservations that are on.
   */
  @step("application_view.User Checks The Reservations Of The Section")
  async userChecksTheReservationsOfTheSection(section_name: string, reservations: ReadonlyArray<SeasonalReservation>) {
    const rows = this.rows(this.reservationsTable(section_name));
    await expect(rows, "The section's reservations").toHaveCount(reservations.length);
    for (const [index, reservation] of reservations.entries()) {
      // oxlint-disable-next-line no-await-in-loop -- the rows in date order
      await this.checkTheReservationRow(rows.nth(index), reservation);
    }
  }

  private async checkTheReservationRow(row: Locator, reservation: SeasonalReservation) {
    const [begins, ends] = reservation.hours;
    // On a desktop, the date's and the time's cells have the weekday for phones hidden in them
    await expect(
      row.getByLabel(APPLICATION_DATE, { exact: true }),
      "The reservation's date in test data created today"
    ).toHaveText(reservation.date, { useInnerText: true });
    await expect(row.getByLabel(APPLICATION_TIME, { exact: true }), `The time of ${reservation.date}`).toHaveText(
      `${begins}:00–${ends}:00`,
      { useInnerText: true }
    );
    // The cell is empty when the reservation has no status
    await expect(row.getByTestId(/^status-\d+$/), `The status of ${reservation.date}`).toHaveText(
      STATUS_LABELS[reservation.status]
    );
    const cancel = row.getByRole("button", { name: APPLICATION_CANCEL_RESERVATION, exact: true });
    if (reservation.status === "reserved" || reservation.status === "moved") {
      await expect(cancel, `${reservation.date} can be cancelled`).toBeEnabled();
    } else {
      await expect(cancel, `${reservation.date} can't be cancelled`).toBeDisabled();
    }
  }

  /** Opens the tab of the application, which shows the organisation and the section that it applied for */
  @step("application_view.User Checks The Application")
  async userChecksTheApplication(organisation: string, section_name: string) {
    await this.page.getByRole("tab", { name: APPLICATION_TAB, exact: true }).click();
    const application = this.page.getByRole("tabpanel");
    await expect(application.getByText(organisation, { exact: true }), "The application's organisation").toBeVisible();
    // The section's heading has the section's status after its name
    await expect(
      application.getByRole("heading", { level: 2, name: section_name }),
      "The application's section"
    ).toBeVisible();
  }
}
