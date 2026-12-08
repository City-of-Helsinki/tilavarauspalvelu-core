import { graphqlErrorsIn } from "../../../lib/responses";
import { expect, log, step } from "../../../lib/runtime";
import { PageObject } from "../../page-object";
import {
  ADMIN_EDITOR_ACCESS_TYPE,
  ADMIN_EDITOR_ADD_ACCESS_TYPE,
  ADMIN_EDITOR_CHANGE_PRICING,
  ADMIN_EDITOR_CLOSE_SECTION,
  ADMIN_EDITOR_DRAFT,
  ADMIN_EDITOR_FORM,
  ADMIN_EDITOR_HAS_MATERIAL_FEE,
  ADMIN_EDITOR_KIND,
  ADMIN_EDITOR_MATERIAL_FEE_EN,
  ADMIN_EDITOR_MATERIAL_FEE_FI,
  ADMIN_EDITOR_MATERIAL_FEE_SV,
  ADMIN_EDITOR_MAX_DURATION,
  ADMIN_EDITOR_MIN_DURATION,
  ADMIN_EDITOR_NEW_PRICING,
  ADMIN_EDITOR_OPEN_SECTION,
  ADMIN_EDITOR_OPENING_HOURS_LINK,
  ADMIN_EDITOR_PAYMENT_TYPE,
  ADMIN_EDITOR_PRICE,
  ADMIN_EDITOR_PRICE_BEGINS,
  ADMIN_EDITOR_PRICE_UNIT,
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
  ADMIN_EDITOR_TAX_LEVEL,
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
  /** The new price's fields in the pricing section */
  private get newPricing() {
    return this.page.getByRole("group", { name: ADMIN_EDITOR_NEW_PRICING, exact: true });
  }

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
   * period, then by the pick. The button of a select with a search field is a plain button, the others a combobox. A
   * select that shows the option already is left as it is: a click on the picked option unselects it in a multiselect,
   * and leaves a single select's list open.
   */
  private async pick(label: string, option: string, role: "button" | "combobox" = "combobox") {
    const main_button = this.page.getByRole(role, { name: `${label}.` });
    // A select is disabled until its options have loaded. The check waits as long as a click would.
    await expect(main_button, `${label} has its options`).toBeEnabled({ timeout: BROWSER_TIMEOUT_GLOBAL });
    // The button shows the picked option in an element of its own
    if ((await main_button.getByText(option, { exact: true }).count()) === 0) {
      await this.pages.customKeywords.openSelectList(main_button);
      await this.page.getByRole("option", { name: option, exact: true }).click();
      // The list stays open after a pick in a multiselect, and after a pick within 200 ms of opening
      await this.pages.customKeywords.closeSelectListIfOpen(main_button);
    }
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

  /**
   * Writes the new price's material fee details in their rich text editor (Quill). The id of the editor's container is
   * the field's label, the price's place in the form and "-container".
   */
  private async fillMaterialFeeDetails(label: string, text: string) {
    const editor = this.newPricing.locator(`[id^="${label}"][id$="-container"] .ql-editor`);
    await editor.fill(text);
    await expect(editor, `${label} has the text`).toHaveText(text);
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

  /**
   * Sets the new price of the reservation unit whose price is saved: the date the price begins, e.g. 9.12.2026, the
   * pricing type of a paid price (Maksullinen), the price with tax in euros, e.g. 20, the price's unit and the tax level.
   * A free price has no price field. Also picks the payment type, which is the reservation unit's. The price in effect
   * lasts until the day before. The editor has one new price at a time, so a saved new price is changed.
   */
  @step("admin_reservation_unit_editor.Admin Sets The Future Price")
  async adminSetsTheFuturePrice(
    begins: string,
    pricing_type: string,
    price: string,
    price_unit: string,
    tax_level: string,
    payment_type: string
  ) {
    await this.openSection(ADMIN_EDITOR_SECTION_PRICING);
    // The price in effect can't change, so the section shows it as text. The checkbox shows the fields of the new price,
    // which start as a copy of the price in effect. A saved new price has the checkbox checked and its fields show it.
    // The page has no other price fields, so the radio and the selects are found on the page.
    await this.page.getByRole("checkbox", { name: ADMIN_EDITOR_CHANGE_PRICING, exact: true }).check();
    const new_pricing = this.newPricing;
    await expect(new_pricing, "The fields of the new price show").toBeVisible();
    await this.pickRadio(ADMIN_EDITOR_PRICING_TYPE, pricing_type);

    // The earliest day of a new price is tomorrow
    const begins_input = new_pricing.getByRole("textbox", { name: ADMIN_EDITOR_PRICE_BEGINS });
    await begins_input.clear();
    await begins_input.pressSequentially(begins);
    // The date input gives a typed date to the form when it loses the focus
    await begins_input.press("Tab");
    await expect(begins_input, `The new price begins on ${begins}`).toHaveValue(begins);

    // The price's field and the selects show when the price is paid
    const price_input = new_pricing.getByRole("spinbutton", { name: ADMIN_EDITOR_PRICE });
    await price_input.fill(price);
    await expect(price_input, `The new price is ${price} €`).toHaveValue(price);
    await this.pick(ADMIN_EDITOR_PRICE_UNIT, price_unit);
    await this.pick(ADMIN_EDITOR_TAX_LEVEL, tax_level);
    await this.pick(ADMIN_EDITOR_PAYMENT_TYPE, payment_type);
  }

  /**
   * Checks the saved new price of the reservation unit in the editor: the date it begins, e.g. 9.12.2026, its pricing
   * type, its price with tax in euros, e.g. 20, its unit and its tax level. The editor loads the reservation unit again
   * after each save, so the fields show the saved price.
   */
  @step("admin_reservation_unit_editor.Admin Checks The Saved Future Price")
  async adminChecksTheSavedFuturePrice(
    begins: string,
    pricing_type: string,
    price: string,
    price_unit: string,
    tax_level: string
  ) {
    await this.openSection(ADMIN_EDITOR_SECTION_PRICING);
    // The checkbox is checked when the reservation unit has a saved new price
    await expect(
      this.page.getByRole("checkbox", { name: ADMIN_EDITOR_CHANGE_PRICING, exact: true }),
      `${ADMIN_EDITOR_CHANGE_PRICING} is checked`
    ).toBeChecked();
    const new_pricing = this.newPricing;
    await expect(
      new_pricing.getByRole("radio", { name: pricing_type, exact: true }),
      `The saved new price is ${pricing_type}`
    ).toBeChecked();
    await expect(
      new_pricing.getByRole("textbox", { name: ADMIN_EDITOR_PRICE_BEGINS }),
      `The saved new price begins on ${begins}`
    ).toHaveValue(begins);
    await expect(
      new_pricing.getByRole("spinbutton", { name: ADMIN_EDITOR_PRICE }),
      `The saved new price is ${price} €`
    ).toHaveValue(price);
    await expect(
      new_pricing.getByRole("combobox", { name: `${ADMIN_EDITOR_PRICE_UNIT}.` }),
      `${ADMIN_EDITOR_PRICE_UNIT} shows ${price_unit}`
    ).toContainText(price_unit);
    await expect(
      new_pricing.getByRole("combobox", { name: `${ADMIN_EDITOR_TAX_LEVEL}.` }),
      `${ADMIN_EDITOR_TAX_LEVEL} shows ${tax_level}`
    ).toContainText(tax_level);
  }

  /**
   * Adds a material fee to the new price, with the fee's details, e.g. "Materiaalit 10 € / varaus". The details are
   * written in Finnish, Swedish and English.
   */
  @step("admin_reservation_unit_editor.Admin Adds A Material Fee To The Future Price")
  async adminAddsAMaterialFeeToTheFuturePrice(details: string) {
    await this.openSection(ADMIN_EDITOR_SECTION_PRICING);
    // The checkbox shows the fields of the details, which a paid price needs in all three languages
    await this.newPricing.getByRole("checkbox", { name: ADMIN_EDITOR_HAS_MATERIAL_FEE, exact: true }).check();
    // The Swedish and English details are the Finnish ones with the language's code
    await this.fillMaterialFeeDetails(ADMIN_EDITOR_MATERIAL_FEE_FI, details);
    await this.fillMaterialFeeDetails(ADMIN_EDITOR_MATERIAL_FEE_SV, `${details} SV`);
    await this.fillMaterialFeeDetails(ADMIN_EDITOR_MATERIAL_FEE_EN, `${details} EN`);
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
