import { graphqlErrorsIn } from "../../../lib/responses";
import { expect, log, step } from "../../../lib/runtime";
import { PageObject } from "../../page-object";
import {
  ADMIN_EDITOR_ACCESS_TYPE,
  ADMIN_EDITOR_ADD_ACCESS_TYPE,
  ADMIN_EDITOR_CLOSE_SECTION,
  ADMIN_EDITOR_DRAFT,
  ADMIN_EDITOR_FORM,
  ADMIN_EDITOR_KIND,
  ADMIN_EDITOR_MAX_DURATION,
  ADMIN_EDITOR_MIN_DURATION,
  ADMIN_EDITOR_OPEN_SECTION,
  ADMIN_EDITOR_OPENING_HOURS_LINK,
  ADMIN_EDITOR_PRICING_TYPE,
  ADMIN_EDITOR_PUBLISH,
  ADMIN_EDITOR_PUBLISHED,
  ADMIN_EDITOR_RESERVABLE_FROM,
  ADMIN_EDITOR_SAVE_DRAFT,
  ADMIN_EDITOR_SECTION_DESCRIPTION,
  ADMIN_EDITOR_SECTION_OPENING_HOURS,
  ADMIN_EDITOR_SECTION_PRICING,
  ADMIN_EDITOR_SECTION_SETTINGS,
  ADMIN_EDITOR_SPACES,
  ADMIN_EDITOR_START_INTERVAL,
  ADMIN_EDITOR_TYPE,
  ADMIN_TOAST_RESERVATION_UNIT_CREATED_END,
  ADMIN_TOAST_RESERVATION_UNIT_CREATED_START,
  ADMIN_TOAST_RESERVATION_UNIT_HAUKI_FAILED,
  ADMIN_TOAST_RESERVATION_UNIT_UPDATED,
} from "../../Resources/texts_FI";
import { BROWSER_TIMEOUT_GLOBAL, TEXT_CHECK_TIMEOUT, URL_OPENING_HOURS_API } from "../../Resources/variables";

/**
 * The admin UI's reservation unit editor: the form of a reservation unit, in sections, its save buttons, and the link
 * to the opening hours service. Only the basic information's section is open when the editor of a new reservation
 * unit opens.
 */
export class AdminReservationUnitEditor extends PageObject {
  /**
   * Opens a section by its toggle button, unless it's open. A section with errors in its fields is open already.
   */
  private async openSection(heading: string) {
    const close_button = this.page.getByRole("button", {
      name: `${ADMIN_EDITOR_CLOSE_SECTION} "${heading}"`,
      exact: true,
    });
    if (!(await close_button.isVisible())) {
      await this.page.getByRole("button", { name: `${ADMIN_EDITOR_OPEN_SECTION} "${heading}"`, exact: true }).click();
    }
    await expect(close_button, `The section ${heading} is open`).toBeVisible();
  }

  /**
   * Picks an option of a select, and checks that the select shows it. HDS names the select's button by the label and a
   * period, then by the pick. The button of a select with a search field is a plain button, the others a combobox.
   */
  private async pick(label: string, option: string, role: "button" | "combobox" = "combobox") {
    const main_button = this.page.getByRole(role, { name: `${label}.` });
    // A select is disabled until its options have loaded. The check waits as long as a click would.
    await expect(main_button, `${label} has its options`).toBeEnabled({ timeout: BROWSER_TIMEOUT_GLOBAL });
    await this.pages.customKeywords.openSelectList(main_button);
    await this.page.getByRole("option", { name: option, exact: true }).click();
    // The list stays open after a pick in a multiselect, after a pick within 200 ms of opening, and after a click on
    // the option that is already picked
    await this.pages.customKeywords.closeSelectListIfOpen(main_button);
    await expect(main_button, `${label} shows ${option}`).toContainText(option);
  }

  /**
   * Picks a radio button by its label. HDS gives a radio group a name only when the group has no tooltip, so the radio
   * is found by its own name. The circle of a radio's label is drawn over its input, so a click on the input would hit
   * the label.
   */
  private async pickRadio(group_label: string, option: string) {
    const radio = this.page.getByRole("radio", { name: option, exact: true });
    // The radio and its label are in a container of their own
    await radio.locator("..").getByText(option, { exact: true }).click();
    await expect(radio, `${group_label} is ${option}`).toBeChecked();
  }

  /** Writes a number in a number field, e.g. 2 */
  private async fillNumber(field: string, value: string) {
    const input = this.page.locator(`#${field}`);
    await input.fill(value);
    await expect(input, `${field} is ${value}`).toHaveValue(value);
  }

  /** Writes a description in its rich text editor (Quill), which is in the field's container */
  private async fillDescription(field: string, text: string) {
    const editor = this.page.locator(`#${field}-container .ql-editor`);
    await editor.fill(text);
    await expect(editor, `${field} has the text`).toHaveText(text);
  }

  /** Fills the basic information: the type of the bookings, the names in Finnish, English and Swedish, and the space */
  @step("admin_reservation_unit_editor.Admin Fills Basic Information")
  async adminFillsBasicInformation(kind: string, name: string, space: string) {
    await this.pickRadio(ADMIN_EDITOR_KIND, kind);
    // The English and Swedish names are the Finnish name with the language's code
    await this.page.locator("#nameFi").fill(name);
    await this.page.locator("#nameEn").fill(`${name} EN`);
    await this.page.locator("#nameSv").fill(`${name} SV`);
    // The spaces' select has a search field
    await this.pick(ADMIN_EDITOR_SPACES, space, "button");
  }

  /** Picks the type of the reservation unit, and writes the description in Finnish, English and Swedish */
  @step("admin_reservation_unit_editor.Admin Fills Type And Descriptions")
  async adminFillsTypeAndDescriptions(unit_type: string, description: string) {
    await this.openSection(ADMIN_EDITOR_SECTION_DESCRIPTION);
    // The types' select has a search field
    await this.pick(ADMIN_EDITOR_TYPE, unit_type, "button");
    // The English and Swedish descriptions are the Finnish one with the language's code
    await this.fillDescription("descriptionFi", description);
    await this.fillDescription("descriptionEn", `${description} EN`);
    await this.fillDescription("descriptionSv", `${description} SV`);
  }

  @step("admin_reservation_unit_editor.Admin Fills Reservation Settings")
  async adminFillsReservationSettings(
    min_duration: string,
    max_duration: string,
    reservable_from: string,
    reservation_form: string
  ) {
    await this.openSection(ADMIN_EDITOR_SECTION_SETTINGS);
    await this.pick(ADMIN_EDITOR_MIN_DURATION, min_duration);
    await this.pick(ADMIN_EDITOR_MAX_DURATION, max_duration);
    await this.pick(ADMIN_EDITOR_RESERVABLE_FROM, reservable_from);
    await this.pick(ADMIN_EDITOR_FORM, reservation_form);
  }

  /**
   * Changes the reservation settings that the customer sees: the durations, how often a booking can start, how far
   * ahead a booking can be made, the days before the start when booking ends, and the bookings a customer can have at
   * the same time
   */
  @step("admin_reservation_unit_editor.Admin Changes Reservation Settings")
  async adminChangesReservationSettings(
    min_duration: string,
    max_duration: string,
    start_interval: string,
    reservable_from: string,
    days_before: string,
    max_reservations: string
  ) {
    await this.openSection(ADMIN_EDITOR_SECTION_SETTINGS);
    await this.pick(ADMIN_EDITOR_MIN_DURATION, min_duration);
    await this.pick(ADMIN_EDITOR_MAX_DURATION, max_duration);
    await this.pick(ADMIN_EDITOR_START_INTERVAL, start_interval);
    await this.pick(ADMIN_EDITOR_RESERVABLE_FROM, reservable_from);
    // "Varattavissa viimeistään (vrk ennen)" and "Varauksia enintään per käyttäjä"
    await this.fillNumber("reservationsMinDaysBefore", days_before);
    await this.fillNumber("maxReservationsPerUser", max_reservations);
  }

  /** Sets the reservation unit free or paid (Maksuton, Maksullinen) */
  @step("admin_reservation_unit_editor.Admin Sets The Price")
  async adminSetsThePrice(pricing_type: string) {
    await this.openSection(ADMIN_EDITOR_SECTION_PRICING);
    await this.pickRadio(ADMIN_EDITOR_PRICING_TYPE, pricing_type);
  }

  /** Adds an access type that begins on the date, e.g. 2.12.2026 */
  @step("admin_reservation_unit_editor.Admin Adds Access Type")
  async adminAddsAccessType(access_type: string, begin_date: string) {
    await this.openSection(ADMIN_EDITOR_ACCESS_TYPE);
    await this.page.getByRole("button", { name: ADMIN_EDITOR_ADD_ACCESS_TYPE, exact: true }).click();
    // A new reservation unit has no access types, so the added one is the only one and the first
    await this.pick(ADMIN_EDITOR_ACCESS_TYPE, access_type);
    const begin_date_input = this.page.locator('[id="controlled-date-input__accessTypes.0.beginDate"]');
    await begin_date_input.clear();
    await begin_date_input.pressSequentially(begin_date);
    // The date input gives a typed date to the form when it loses the focus
    await begin_date_input.press("Tab");
    await expect(begin_date_input, `The access type begins on ${begin_date}`).toHaveValue(begin_date);
  }

  /**
   * Saves the new reservation unit as a draft, and returns its pk from the URL of the page that opens after the save,
   * e.g. 18511. The save also adds the reservation unit to the opening hours service (Hauki).
   */
  @step("admin_reservation_unit_editor.Admin Saves The Reservation Unit As Draft")
  async adminSavesTheReservationUnitAsDraft(name: string) {
    await this.page.getByRole("button", { name: ADMIN_EDITOR_SAVE_DRAFT, exact: true }).click();
    const toasts = this.page.locator(".Toastify__toast");
    const created = toasts.filter({
      hasText: `${ADMIN_TOAST_RESERVATION_UNIT_CREATED_START} ${name} ${ADMIN_TOAST_RESERVATION_UNIT_CREATED_END}`,
    });
    const hauki_failed = toasts.filter({ hasText: ADMIN_TOAST_RESERVATION_UNIT_HAUKI_FAILED });
    await expect(created.or(hauki_failed).first(), "The reservation unit is saved").toBeVisible({
      timeout: BROWSER_TIMEOUT_GLOBAL,
    });
    // A reservation unit that the opening hours service doesn't have gets no link to the service
    expect(await hauki_failed.isVisible(), "The opening hours service (Hauki) has the reservation unit").toBe(false);

    await this.page.waitForURL((url) => /\/reservation-units\/\d+$/.test(url.pathname));
    const pk = /\/reservation-units\/(\d+)$/.exec(new URL(this.page.url()).pathname)?.[1] ?? "";
    await log(`The reservation unit's pk: ${pk}`);
    // The heading is the name when the saved reservation unit has loaded
    await expect(this.page.locator("h1"), "The page's heading is the reservation unit's name").toHaveText(name, {
      useInnerText: true,
      timeout: TEXT_CHECK_TIMEOUT,
    });
    await expect(
      this.page.getByText(ADMIN_EDITOR_DRAFT, { exact: true }),
      "The reservation unit is a draft"
    ).toBeVisible();
    return pk;
  }

  /**
   * Opens the opening hours service (Aukiolosovellus) by the link in the section "Aukioloajat". The service opens in a
   * new tab, which becomes the current page.
   */
  @step("admin_reservation_unit_editor.Admin Opens The Opening Hours Service")
  async adminOpensTheOpeningHoursService() {
    await this.openSection(ADMIN_EDITOR_SECTION_OPENING_HOURS);
    const context = this.page.context();
    // The service's API is on a host of its own, and its CORS check doesn't allow the extra request header of the
    // test's browser (devices.ts). Playwright answers the CORS checks of routed requests itself.
    await context.route(`${URL_OPENING_HOURS_API}/**`, (route) => route.continue());
    const new_tab = context.waitForEvent("page");
    await this.page.getByRole("link", { name: ADMIN_EDITOR_OPENING_HOURS_LINK }).click();
    await this.session.switchTo(await new_tab);
  }

  /**
   * Publishes the saved reservation unit, or the changes of a published one. The save also fetches the reservation
   * unit's opening hours from the opening hours service (Hauki).
   */
  @step("admin_reservation_unit_editor.Admin Publishes The Reservation Unit")
  async adminPublishesTheReservationUnit() {
    // The toast of an earlier save can still be shown, so the save's own response tells how the save went
    const [response] = await Promise.all([
      this.page.waitForResponse(
        (candidate) =>
          candidate.url().includes("/graphql") &&
          (candidate.request().postData() ?? "").includes("UpdateReservationUnit"),
        { timeout: BROWSER_TIMEOUT_GLOBAL }
      ),
      this.page.getByRole("button", { name: ADMIN_EDITOR_PUBLISH, exact: true }).click(),
    ]);
    expect(response.ok(), `The save succeeds (HTTP ${response.status()})`).toBe(true);
    expect(await graphqlErrorsIn(response, 20_000), "The save has no errors").toBe(false);
    // The reservation unit is saved also when the opening hours service (Hauki) isn't updated
    const result = (await response.json()) as { data?: { updateReservationUnit?: { haukiExportFailed?: boolean } } };
    const hauki_failed = result.data?.updateReservationUnit?.haukiExportFailed === true;
    const toast_text = hauki_failed ? ADMIN_TOAST_RESERVATION_UNIT_HAUKI_FAILED : ADMIN_TOAST_RESERVATION_UNIT_UPDATED;
    await expect(
      this.page.locator(".Toastify__toast").filter({ hasText: toast_text }).first(),
      "The reservation unit is saved"
    ).toBeVisible({ timeout: BROWSER_TIMEOUT_GLOBAL });
    if (hauki_failed) {
      await log("The reservation unit is saved, but the opening hours service (Hauki) isn't updated", {
        level: "WARN",
      });
    }
    await expect(
      this.page.getByText(ADMIN_EDITOR_PUBLISHED, { exact: true }),
      "The reservation unit is published"
    ).toBeVisible();
  }
}
