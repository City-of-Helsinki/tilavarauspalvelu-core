import type { Locator } from "@playwright/test";
import { pricePattern } from "../../../lib/locators";
import { expect, step, log } from "../../../lib/runtime";
import { PageObject } from "../../page-object";
import { BASIC_ADMIN_MALE } from "../../Resources/serial_users";
import {
  ADMIN_BEHALF_FIRSTNAME_FI,
  ADMIN_BEHALF_PHONE_FI,
  ADMIN_REASON_REJECTED,
  ADMIN_RESERVEE_TYPE_COMPANY,
  ADMIN_ROUND_DATE_NOT_AVAILABLE,
  ADMIN_SERIES_ADD_DATE,
  ADMIN_SERIES_CHANGE_TIME,
  ADMIN_SERIES_CHANGE_TIME_ACCEPT,
  ADMIN_SERIES_DATE_CANCELLED,
  ADMIN_SERIES_DATE_DENIED,
  ADMIN_SERIES_DENY_DATE,
  ADMIN_TOAST_NEW_TIME_SAVED,
  ADMIN_TOAST_REJECTED,
  ADMIN_TOAST_SERIES_CHANGED_START,
  CALENDAR_CHANGE_TIME_FI,
  JUSTIFICATION_FOR_SUBVENTION,
  PREFIX_RESERVATIONS_BY_ADMIN_BEHALF_FI,
} from "../../Resources/texts_FI";
import { HANDLED_ROUND_UNIT, TEXT_CHECK_TIMEOUT } from "../../Resources/variables";
import type { HandledRoundSection } from "../../Resources/variables";
import type { SeasonalReservation } from "../../seasonal-reservation";

const pad2 = (value: number) => String(value).padStart(2, "0");

/** A date of a seasonal series as its list writes it, e.g. "ma 25.1.2027, 08:00-10:00". The page shows it capitalised. */
const seriesDateText = ({ day, date, hours: [begins, ends] }: SeasonalReservation) => {
  const weekday = day.toLocaleDateString("fi-FI", { weekday: "short" });
  return `${weekday} ${date}, ${pad2(begins)}:00-${pad2(ends)}:00`;
};

/**
 * The status label of a date in the list of a seasonal series' dates. A reservation as the round made it and a moved
 * one have none.
 */
const SERIES_DATE_LABELS = {
  reserved: "",
  rejected: ADMIN_ROUND_DATE_NOT_AVAILABLE,
  denied: ADMIN_SERIES_DATE_DENIED,
  cancelled: ADMIN_SERIES_DATE_CANCELLED,
  moved: "",
} as const;

/** An element whose whole text is one of the status labels of the series' dates */
const ANY_SERIES_DATE_LABEL = new RegExp(
  `^(${[ADMIN_ROUND_DATE_NOT_AVAILABLE, ADMIN_SERIES_DATE_DENIED, ADMIN_SERIES_DATE_CANCELLED].join("|")})$`
);

/** The admin's reservation pages: the search of the requested list, a reservation, its dialogs and its series. */
export class AdminReservations extends PageObject {
  /** The reservation's info dialog */
  private get infoDialog() {
    return this.page.locator("#info-dialog");
  }

  /** The reservation's state, under its title */
  private get reservationState() {
    return this.page.getByTestId("reservation_title_section__reservation_state");
  }

  /** The start time's hours */
  private get startHoursInput() {
    return this.page.locator('[id="TimeInput.startTime-hours"]');
  }

  /** The start time's minutes */
  private get startMinutesInput() {
    return this.page.locator('[id="TimeInput.startTime-minutes"]');
  }

  /** The end time's hours */
  private get endHoursInput() {
    return this.page.locator('[id="TimeInput.endTime-hours"]');
  }

  /** The end time's minutes */
  private get endMinutesInput() {
    return this.page.locator('[id="TimeInput.endTime-minutes"]');
  }

  /** This keyword types the reservation number and there should be only one match in the list */
  @step("admin_reservations.Admin Searches Reservation With Id Number And Clicks It From Name")
  async adminSearchesReservationWithIdNumberAndClicksItFromName(booking_number: string, user_fullname: string) {
    await expect(this.page.locator("#search"), "The page has the reservation search").toBeVisible();
    await this.page.locator("#search").fill(booking_number);
    await this.page.locator('[type="submit"]').click();
    // The check waits until the search results show the reservation
    await expect(this.page.getByTestId("pk-0"), `The search shows reservation ${booking_number} first`).toHaveText(
      booking_number,
      { useInnerText: true, timeout: TEXT_CHECK_TIMEOUT }
    );
    await this.page.getByTestId("reservee_name-0").getByRole("link", { name: user_fullname, exact: true }).click();
    // The reservation's page opens
    await this.page.waitForURL((url) => url.pathname.endsWith(`/reservations/${booking_number}`), {
      timeout: 15_000,
    });
  }

  @step("admin_reservations.Admin Searches Reservation With Id Number And Checks The Status")
  async adminSearchesReservationWithIdNumberAndChecksTheStatus(booking_number: string, reservation_status: string) {
    await expect(this.page.locator("#search"), "The page has the reservation search").toBeVisible();
    await this.page.locator('[type="submit"]').click();
    // The check waits until the search results show the reservation
    await expect(this.page.getByTestId("pk-0"), `The search shows reservation ${booking_number} first`).toHaveText(
      booking_number,
      { useInnerText: true, timeout: TEXT_CHECK_TIMEOUT }
    );
    await expect(this.page.getByTestId("state-0"), `The search shows the state ${reservation_status}`).toHaveText(
      reservation_status,
      { useInnerText: true, timeout: TEXT_CHECK_TIMEOUT }
    );
  }

  @step("admin_reservations.Admin Checks Reservation H1")
  async adminChecksReservationH1(h1_reservationnumber_firstname_lastname: string) {
    await expect(this.reservationState).toBeVisible();
    await expect(this.page.locator("h1")).toHaveText(h1_reservationnumber_firstname_lastname, {
      useInnerText: true,
      timeout: TEXT_CHECK_TIMEOUT,
    });
  }

  @step("admin_reservations.Admin Checks Reservation Title Tagline")
  async adminChecksReservationTitleTagline(reservation_tagline: string) {
    // reservation_tagline comes from data_modification.Formats Tagline For Admin Side
    await expect(this.page.getByTestId("reservation_title_section__tagline")).toHaveText(reservation_tagline, {
      useInnerText: true,
      timeout: TEXT_CHECK_TIMEOUT,
    });
  }

  @step("admin_reservations.Admin Checks Reservation Info Dialog Time Tagline")
  async adminChecksReservationInfoDialogTimeTagline(reservation_tagline: string) {
    // DEVNOTE: Not in use for now
    // The time boxes of the edit time dialog are paragraphs with the time in bold
    await expect(
      this.infoDialog.locator("p > b").getByText(reservation_tagline, { exact: true }).first()
    ).toBeVisible();
  }

  @step("admin_reservations.Admin Checks Reservation User Info")
  async adminChecksReservationUserInfo() {
    // text="…" matches an element with a text node of exactly this text, also when the element has other text too
    await this.page.locator(".label").locator('text="Tilan käyttäjän tiedot"').first().click();
    await expect(
      this.page.getByTestId("reservation__info--Sukunimi"),
      `The reserver's last name is ${this.state.adminBehalfLastnameFi}`
    ).toHaveText(this.state.adminBehalfLastnameFi, { useInnerText: true, timeout: TEXT_CHECK_TIMEOUT });
    await expect(
      this.page.getByTestId("reservation__info--Etunimi"),
      `The reserver's first name is ${ADMIN_BEHALF_FIRSTNAME_FI}`
    ).toHaveText(ADMIN_BEHALF_FIRSTNAME_FI, { useInnerText: true, timeout: TEXT_CHECK_TIMEOUT });
  }

  @step("admin_reservations.Admin Checks Reservation Maker Info")
  async adminChecksReservationMakerInfo() {
    // text="…" matches an element with a text node of exactly this text, also when the element has other text too
    await this.page.locator(".label").locator('text="Varauksen tekijä"').first().click();
    await expect(
      this.page.getByTestId("reservation__info--Varauksen tekijä"),
      `The reservation was made by ${BASIC_ADMIN_MALE.fullName}`
    ).toHaveText(BASIC_ADMIN_MALE.fullName, { useInnerText: true, timeout: TEXT_CHECK_TIMEOUT });
    await expect(
      this.page.getByTestId("reservation__info--Sähköposti"),
      `The reservation maker's email is ${BASIC_ADMIN_MALE.email}`
    ).toHaveText(BASIC_ADMIN_MALE.email, { useInnerText: true, timeout: TEXT_CHECK_TIMEOUT });
  }

  /** Opens "Tilan käyttäjän tiedot" and checks the booker company's type, name, business ID and home city */
  @step("admin_reservations.Admin Checks Reservation Company Info")
  async adminChecksReservationCompanyInfo(company_name: string, business_id: string, home_city: string) {
    await this.page.locator("#reservation__reservation-user-heading").click();
    await expect(
      this.page.getByTestId("reservation__info--Asiakastyyppi"),
      `The customer type is ${ADMIN_RESERVEE_TYPE_COMPANY}`
    ).toHaveText(ADMIN_RESERVEE_TYPE_COMPANY, { useInnerText: true, timeout: TEXT_CHECK_TIMEOUT });
    await expect(
      this.page.getByTestId("reservation__info--Yrityksen nimi"),
      `The company's name is ${company_name}`
    ).toHaveText(company_name, { useInnerText: true, timeout: TEXT_CHECK_TIMEOUT });
    await expect(
      this.page.getByTestId("reservation__info--Y-tunnus"),
      `The company's business ID is ${business_id}`
    ).toHaveText(business_id, { useInnerText: true, timeout: TEXT_CHECK_TIMEOUT });
    await expect(
      this.page.getByTestId("reservation__info--Kotipaikka"),
      `The company's home city is ${home_city}`
    ).toHaveText(home_city, { useInnerText: true, timeout: TEXT_CHECK_TIMEOUT });
  }

  /** Opens "Hintatiedot" and checks the reservation's price and payment status */
  @step("admin_reservations.Admin Checks Reservation Payment Info")
  async adminChecksReservationPaymentInfo(price: string, payment_status: string) {
    await this.page.locator("#reservation__pricing-details-heading").click();
    // pricePattern leaves out spaces, dash styles and ",00" decimals
    await expect(this.page.getByTestId("reservation__info--Hinta"), `The price is ${price}`).toHaveText(
      pricePattern(price),
      { useInnerText: true, timeout: TEXT_CHECK_TIMEOUT }
    );
    await expect(
      this.page.getByTestId("reservation__info--Maksutila"),
      `The payment status is ${payment_status}`
    ).toHaveText(payment_status, { useInnerText: true, timeout: TEXT_CHECK_TIMEOUT });
  }

  @step("admin_reservations.Admin Checks Reservation Info After Handling")
  async adminChecksReservationInfoAfterHandling(
    singlebooking_price: string,
    singlebooking_status: string,
    purpose_of_the_booking: string,
    singlebooking_description: string,
    singlebooking_number_of_participants: string,
    singlebooking_age_group: string | null,
    reason_of_rejection: string | null
  ) {
    // Check price if provided
    if (singlebooking_price !== "None") {
      // pricePattern leaves out spaces, dash styles and ",00" decimals
      await expect(
        this.page.getByTestId("reservation__summary--Hinta"),
        `The price is ${singlebooking_price}`
      ).toHaveText(pricePattern(singlebooking_price), { useInnerText: true, timeout: TEXT_CHECK_TIMEOUT });
    }

    // Check status if provided
    if (singlebooking_status !== "None") {
      await expect(this.reservationState, `The reservation's state is ${singlebooking_status}`).toHaveText(
        singlebooking_status,
        { useInnerText: true, timeout: TEXT_CHECK_TIMEOUT }
      );
    }

    // Check purpose if provided
    if (purpose_of_the_booking !== "None") {
      await expect(
        this.page.getByTestId("reservation__summary--Käyttötarkoitus"),
        `The purpose of use is ${purpose_of_the_booking}`
      ).toHaveText(purpose_of_the_booking, { useInnerText: true, timeout: TEXT_CHECK_TIMEOUT });
    }

    // Check description if provided
    if (singlebooking_description !== "None") {
      await expect(
        this.page.getByTestId("reservation__summary--Kuvaus"),
        `The description is ${singlebooking_description}`
      ).toHaveText(singlebooking_description, { useInnerText: true, timeout: TEXT_CHECK_TIMEOUT });
    }

    // Check number of participants if provided
    if (singlebooking_number_of_participants !== "None") {
      await expect(
        this.page.getByTestId("reservation__summary--Osallistujamäärä"),
        `The number of participants is ${singlebooking_number_of_participants}`
      ).toHaveText(singlebooking_number_of_participants, { useInnerText: true, timeout: TEXT_CHECK_TIMEOUT });
    }

    // Check age group if provided
    if (singlebooking_age_group != null) {
      await expect(
        this.page.getByTestId("reservation__summary--Ikäryhmä"),
        `The age group is ${singlebooking_age_group}`
      ).toHaveText(singlebooking_age_group, { useInnerText: true, timeout: TEXT_CHECK_TIMEOUT });
    }

    // Check reason of rejection if provided
    if (reason_of_rejection != null) {
      await expect(
        this.page.getByTestId("reservation__summary--Hylkäyksen syy"),
        `The reason for rejection is ${reason_of_rejection}`
      ).toHaveText(reason_of_rejection, { useInnerText: true, timeout: TEXT_CHECK_TIMEOUT });
    }
  }

  @step("admin_reservations.Admin Checks Reservation Info Before Handling")
  async adminChecksReservationInfoBeforeHandling(
    singlebooking_price: string,
    singlebooking_status: string,
    purpose_of_the_booking: string,
    singlebooking_description: string,
    singlebooking_number_of_participants: string,
    singlebooking_age_group: string | null
  ) {
    // Check price if provided
    if (singlebooking_price !== "None") {
      // pricePattern leaves out spaces, dash styles and ",00" decimals
      await expect(
        this.page.getByTestId("reservation__summary--Hinta"),
        `The price is ${singlebooking_price}`
      ).toHaveText(pricePattern(singlebooking_price), { useInnerText: true, timeout: TEXT_CHECK_TIMEOUT });
    }

    // Check status if provided
    if (singlebooking_status !== "None") {
      await expect(this.reservationState, `The reservation's state is ${singlebooking_status}`).toHaveText(
        singlebooking_status,
        { useInnerText: true, timeout: TEXT_CHECK_TIMEOUT }
      );
    }

    // Check purpose if provided
    if (purpose_of_the_booking !== "None") {
      await expect(
        this.page.getByTestId("reservation__summary--Käyttötarkoitus"),
        `The purpose of use is ${purpose_of_the_booking}`
      ).toHaveText(purpose_of_the_booking, { useInnerText: true, timeout: TEXT_CHECK_TIMEOUT });
    }

    // Check description if provided
    if (singlebooking_description !== "None") {
      await expect(
        this.page.getByTestId("reservation__summary--Kuvaus"),
        `The description is ${singlebooking_description}`
      ).toHaveText(singlebooking_description, { useInnerText: true, timeout: TEXT_CHECK_TIMEOUT });
    }

    // Check number of participants if provided
    if (singlebooking_number_of_participants !== "None") {
      await expect(
        this.page.getByTestId("reservation__summary--Osallistujamäärä"),
        `The number of participants is ${singlebooking_number_of_participants}`
      ).toHaveText(singlebooking_number_of_participants, { useInnerText: true, timeout: TEXT_CHECK_TIMEOUT });
    }

    // Check age group if provided
    if (singlebooking_age_group != null) {
      await expect(
        this.page.getByTestId("reservation__summary--Ikäryhmä"),
        `The age group is ${singlebooking_age_group}`
      ).toHaveText(singlebooking_age_group, { useInnerText: true, timeout: TEXT_CHECK_TIMEOUT });
    }
  }

  @step("admin_reservations.Admin Checks Reservation Status")
  async adminChecksReservationStatus(status: string) {
    // The check waits until the page shows the status
    await expect(this.reservationState).toHaveText(status, {
      useInnerText: true,
      timeout: TEXT_CHECK_TIMEOUT,
    });
  }

  @step("admin_reservations.Admin Saves Reservation Number")
  async adminSavesReservationNumber() {
    // Opens the reservation details section
    await this.page.locator("#reservation__reservation-details-heading").click();
    await expect(this.page.getByTestId("reservation__info--Varaustunnus")).toBeVisible();
    // Gets the reservation number
    const reservation_number = await this.page.getByTestId("reservation__info--Varaustunnus").innerText();
    this.state.reservationNumberAdminside = reservation_number;
  }

  @step("admin_reservations.Admin Clicks Button In Reservation Page")
  async adminClicksButtonInReservationPage(button_data_id: string | Locator) {
    await this.locate(button_data_id).click();
  }

  @step("admin_reservations.Admin Open Access Code Modal")
  async adminOpenAccessCodeModal() {
    await this.page.locator("#reservation__access-type").click();
  }

  @step("admin_reservations.Admin Changes Access Code")
  async adminChangesAccessCode() {
    await this.page.getByTestId("AccessCodeChangeRepairButton--open-dialog").click();
  }

  // Dialog window
  @step("admin_reservations.Admin Selects Reason For Rejection")
  async adminSelectsReasonForRejection(reason_of_rejection: string) {
    await this.page.locator("#denyReason-main-button").click();
    await this.page.locator("#denyReason-list").getByRole("option", { name: reason_of_rejection, exact: true }).click();
    // An option picked within 200 ms of opening leaves the HDS Select list open
    await this.pages.customKeywords.closeSelectListIfOpen("#denyReason-main-button");
  }

  @step("admin_reservations.Admin Checks Reason For Subvention In Dialog")
  async adminChecksReasonForSubventionInDialog() {
    // The approval dialog shows the reason in a paragraph of its own
    await expect(
      this.infoDialog.getByText(JUSTIFICATION_FOR_SUBVENTION, { exact: true }),
      "The approval dialog shows the reason for the subvention"
    ).toBeVisible();
  }

  @step("admin_reservations.Admin Clicks Set Reservation To Free")
  async adminClicksSetReservationToFree() {
    await this.page.locator("#clearPrice").click();
    await expect(this.page.locator("#approvalPrice")).toHaveValue("0");
  }

  @step("admin_reservations.Admin Fills Reservation Details Behalf")
  async adminFillsReservationDetailsBehalf() {
    // A random letter and number as the last name
    const ADMIN_BEHALF_LASTNAME = await this.pages.dataModification.generateRandomLetterAndNumber();
    this.state.adminBehalfLastnameFi = ADMIN_BEHALF_LASTNAME;

    // The text of the reservation's calendar event, saved in state (no check reads it yet)
    const Calendar_event_content_name = await this.pages.dataModification.formatsCalendarEventContent(
      ADMIN_BEHALF_FIRSTNAME_FI,
      this.state.adminBehalfLastnameFi,
      PREFIX_RESERVATIONS_BY_ADMIN_BEHALF_FI
    );
    this.state.calendarEventName = Calendar_event_content_name;

    await this.page.locator('[name="reserveeFirstName"]').fill(ADMIN_BEHALF_FIRSTNAME_FI);
    await this.page.locator('[name="reserveeLastName"]').fill(this.state.adminBehalfLastnameFi);
    await this.page.locator('[name="reserveeEmail"]').fill(BASIC_ADMIN_MALE.email);
    await this.page.locator('[name="reserveePhone"]').fill(ADMIN_BEHALF_PHONE_FI);
  }

  /** Enters the start and end hours, with 00 as the minutes, and the date, then picks the type of reservation. */
  @step("admin_reservations.Admin Enters Reservation Time And Type Of Reservation")
  async adminEntersReservationTimeAndTypeOfReservation(
    type_of_reservation: string,
    startTime_hours: string,
    endTime_hours: string,
    date: string
  ) {
    // Click  ${type_of_reservation}
    // Type Text  id=ReservationDialog.startTime-hours  ${startTime-hours}
    await this.startHoursInput.clear();
    await this.startHoursInput.pressSequentially(startTime_hours);
    // Type Text  id=ReservationDialog.startTime-minutes  00
    await this.startMinutesInput.clear();
    await this.startMinutesInput.pressSequentially("00");
    // Type Text  id=ReservationDialog.endTime-hours  ${endTime-hours}
    await this.endHoursInput.clear();
    await this.endHoursInput.pressSequentially(endTime_hours);
    // Type Text  id=ReservationDialog.endTime-minutes  00
    await this.endMinutesInput.clear();
    await this.endMinutesInput.pressSequentially("00");
    await this.page.locator("#controlled-date-input__date").clear();
    await this.page.locator("#controlled-date-input__date").pressSequentially(date);

    await this.page.locator(type_of_reservation).click();
  }

  @step("admin_reservations.Admin Clicks Confirm Access Code Button")
  async adminClicksConfirmAccessCodeButton() {
    await this.page.getByTestId("AccessCodeChangeRepairButton__ConfirmationDialog--accept").click();
  }

  @step("admin_reservations.Admin Closes Dialog Modal")
  async adminClosesDialogModal() {
    await this.infoDialog.getByTestId("CreateReservationModal__cancel-reservation").click();
    // waiting for the dialog to close
    await expect(this.infoDialog).toBeHidden();
  }

  /** Fails if the reservation modal stays open after submit/cancel. */
  @step("admin_reservations.Admin Verifies Reservation Modal Is Closed")
  async adminVerifiesReservationModalIsClosed() {
    // Saving the reservation closes the modal, so this waits for the save too
    await expect(this.infoDialog, "The reservation dialog closes").toBeHidden({ timeout: 15_000 });
  }

  // Reservation calendar
  /**
   * Opens the reservation's calendar and changes the time to a new random date and hours (the minutes are 00), which
   * it saves in state (modified…SubventedReservation).
   */
  @step("admin_reservations.Admin Opens Calendar And Changes Reservation Time")
  async adminOpensCalendarAndChangesReservationTime() {
    await this.page.locator("#reservation__calendar-heading").click();
    // By its text: the calendar's toolbar is aria-hidden in the app, so its buttons have no role to find them by
    await this.page
      .locator("#reservation__calendar-content")
      .getByText(CALENDAR_CHANGE_TIME_FI, { exact: true })
      .click();

    // A new random date, and start and end hours
    const [date_plus_x_days, start_hour, end_hour] = await this.pages.dataModification.getModifiedDateAndTime();

    this.state.modifiedDateSubventedReservation = date_plus_x_days;
    this.state.modifiedHourStarttimeSubventedReservation = start_hour;
    this.state.modifiedHourEndtimeSubventedReservation = end_hour;

    // The start time as "15.00", for data_modification.Set Info Card Duration Time Info
    this.state.modifiedStarttimeSubventedReservation = `${start_hour}.00`;

    // Changes the reservation time with date and hours and minutes
    await log("This test uses 00 for minutes. So all the changed times will be 10:00–11:00 -> 15:00–17:00 etc", {
      level: "DEBUG",
    });

    await this.fillTheTimeDialogAndSave(date_plus_x_days, start_hour, end_hour);

    // Not currently in use
    // This was used to navigate to reservations through calendar view
    // Admin Finds Reservation And Clicks It
    // [Arguments]  ${reservation_name}
    // Sleep  3s
    // custom_keywords.Find And Click Element With Exact Text Using JS
    // ...  [role="button"] >> css=.rbc-event-content
    // ...  ${reservation_name}
    // Sleep  500ms
    // Wait For Load State  load  timeout=15s
  }

  /**
   * Fills the date and the hours, with 00 as the minutes, in the dialog that moves a reservation or adds one to a
   * series, and saves them.
   */
  private async fillTheTimeDialogAndSave(date: string, start_hours: string, end_hours: string) {
    // The form gets a typed date when the date's field loses focus, so the date is typed before the times
    await this.page.locator("#controlled-date-input__date").clear();
    await this.page.locator("#controlled-date-input__date").pressSequentially(date);
    await this.startHoursInput.clear();
    await this.startHoursInput.pressSequentially(start_hours);
    await this.startMinutesInput.clear();
    await this.startMinutesInput.pressSequentially("00");
    await this.endHoursInput.clear();
    await this.endHoursInput.pressSequentially(end_hours);
    await this.endMinutesInput.clear();
    await this.endMinutesInput.pressSequentially("00");
    // The dialog's own submit button
    const submit = this.infoDialog.locator('button[type="submit"]');
    await expect(submit, "The new time can be saved: it is free").toBeEnabled();
    await submit.click();
    // Saving the new time closes the dialog
    await expect(this.infoDialog).toBeHidden({ timeout: 15_000 });
    await this.pages.popups.checkAndCloseTheToast(ADMIN_TOAST_NEW_TIME_SAVED);
  }

  // Seasonal reservation series
  /** The list of the dates of the reservation's series */
  private get seriesDates() {
    return this.page.getByTestId("reservations-list");
  }

  /** The reservation's row in the list of the series' dates */
  private seriesDate(reservation: SeasonalReservation) {
    return this.seriesDates.getByRole("listitem").filter({ hasText: seriesDateText(reservation) });
  }

  /** The page's own button "Hylkää kaikki". The sticky header of a scrolled page has one too, before it. */
  private get denyAllButton() {
    return this.page.getByTestId("approval-buttons-recurring__reject-button").last();
  }

  /** Opens the accordion "Toistokerrat", which lists the dates of the reservation's series. It is closed at first. */
  @step("admin_reservations.Admin Opens The Dates Of The Series")
  async adminOpensTheDatesOfTheSeries() {
    await this.page.locator("#reservation__recurring-heading").click();
    await expect(this.seriesDates, "The dates of the series show").toBeVisible();
  }

  /**
   * Checks the list of the series' dates, in date order: each one's weekday, date and time, e.g.
   * "ma 25.1.2027, 08:00-10:00", and its status. A date that the round couldn't reserve is "Ei saatavilla", a denied
   * reservation "Hylätty" and a cancelled one "Peruttu". A moved reservation has its new time and no label. The page has
   * the button "Hylkää kaikki" when a reservation of the series is on.
   */
  @step("admin_reservations.Admin Checks The Dates Of The Series")
  async adminChecksTheDatesOfTheSeries(reservations: ReadonlyArray<SeasonalReservation>) {
    const rows = this.seriesDates.getByRole("listitem");
    await expect(rows, "The dates of the series").toHaveCount(reservations.length);
    for (const [index, reservation] of reservations.entries()) {
      // oxlint-disable-next-line no-await-in-loop -- the rows in date order
      await this.checkTheSeriesDate(rows.nth(index), reservation);
    }
    // The button and the list come from the same query
    if (reservations.some((reservation) => reservation.isOn)) {
      await expect(this.denyAllButton, "The series can be denied").toBeVisible();
    } else {
      await expect(this.denyAllButton, "The series has no reservations to deny").toHaveCount(0);
    }
  }

  private async checkTheSeriesDate(row: Locator, reservation: SeasonalReservation) {
    await expect(row, `The date ${reservation.date}`).toContainText(seriesDateText(reservation));
    const label = SERIES_DATE_LABELS[reservation.status];
    if (label === "") {
      await expect(row.getByText(ANY_SERIES_DATE_LABEL), `${reservation.date} has no status`).toHaveCount(0);
    } else {
      await expect(row.getByText(ANY_SERIES_DATE_LABEL), `${reservation.date} is ${label}`).toHaveText(label);
    }
  }

  /** Moves the reservation to another time with the button "Muuta aikaa" of its row in the list of the series' dates */
  @step("admin_reservations.Admin Moves The Reservation Of The Series")
  async adminMovesTheReservationOfTheSeries(reservation: SeasonalReservation, moved: SeasonalReservation) {
    const [begins, ends] = moved.hours;
    await this.seriesDate(reservation).getByRole("button", { name: CALENDAR_CHANGE_TIME_FI, exact: true }).click();
    await this.fillTheTimeDialogAndSave(moved.date, pad2(begins), pad2(ends));
  }

  /** Adds the reservation to the series with the button "Lisää uusi varaus" above the list of the series' dates */
  @step("admin_reservations.Admin Adds A Reservation To The Series")
  async adminAddsAReservationToTheSeries(reservation: SeasonalReservation) {
    const [begins, ends] = reservation.hours;
    await this.page.getByRole("button", { name: ADMIN_SERIES_ADD_DATE, exact: true }).click();
    await this.fillTheTimeDialogAndSave(reservation.date, pad2(begins), pad2(ends));
  }

  /**
   * Changes the time of the whole series on the page that the link "Muokkaa ajankohtaa" opens, and opens the list of the
   * series' dates again. The app replaces the series' future reservations with new ones and opens the page of the first
   * new one, where the list is closed at first.
   */
  @step("admin_reservations.Admin Changes The Time Of The Series")
  async adminChangesTheTimeOfTheSeries(section: HandledRoundSection, [begins, ends]: readonly [number, number]) {
    await this.pages.customKeywords.clickAndWaitForPage(
      this.page.getByRole("link", { name: ADMIN_SERIES_CHANGE_TIME, exact: true })
    );
    const start_time = this.page.locator('[name="startTime"]');
    // The page fills its form when it has loaded the series, over anything typed before that
    await expect(start_time, "The form has the series' own time").toHaveValue(`${pad2(section.begins)}:00`);
    await start_time.fill(`${pad2(begins)}:00`);
    await this.page.locator('[name="endTime"]').fill(`${pad2(ends)}:00`);
    await this.page.getByRole("button", { name: ADMIN_SERIES_CHANGE_TIME_ACCEPT, exact: true }).click();
    // The toast shows while the new page is still loading, and closes itself after 5 s
    await this.pages.popups.checkAndCloseTheToast(`${ADMIN_TOAST_SERIES_CHANGED_START} ${HANDLED_ROUND_UNIT}`);
    await this.page.waitForURL((url) => /\/reservations\/\d+$/.test(url.pathname));
    await this.adminOpensTheDatesOfTheSeries();
  }

  /** Denies the reservation with the button "Hylkää" of its row in the list of the series' dates */
  @step("admin_reservations.Admin Denies The Reservation Of The Series")
  async adminDeniesTheReservationOfTheSeries(reservation: SeasonalReservation) {
    await this.seriesDate(reservation).getByRole("button", { name: ADMIN_SERIES_DENY_DATE, exact: true }).click();
    await this.denyInTheDialog();
  }

  /** Denies the future reservations of the series with the button "Hylkää kaikki" */
  @step("admin_reservations.Admin Denies All The Reservations Of The Series")
  async adminDeniesAllTheReservationsOfTheSeries() {
    await this.denyAllButton.click();
    await this.denyInTheDialog();
  }

  /** Picks the reason in the dialog that denies one reservation or the whole series, and accepts */
  private async denyInTheDialog() {
    await this.adminSelectsReasonForRejection(ADMIN_REASON_REJECTED);
    await this.page.getByTestId("deny-dialog__deny-button").click();
    await this.pages.popups.checkAndCloseTheToast(ADMIN_TOAST_REJECTED);
  }
}
