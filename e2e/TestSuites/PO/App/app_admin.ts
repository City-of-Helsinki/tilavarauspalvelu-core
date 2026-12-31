import { expect, step, log } from "../../../lib/runtime";
import { PageObject } from "../../page-object";
import { NewReservationUnit } from "../../reservation-unit";
import {
  ADMIN_ALLOCATION_ALLOCATED,
  ADMIN_REASON_REJECTED,
  ADMIN_REFUND_CHOICE_ALWAYS_REQUESTED_UNIT,
  ADMIN_ROUND_ALLOCATED_TIMES_TAB,
  ADMIN_ROUND_STATUS_IN_ALLOCATION,
  ADMIN_STATUS_PROCESSED,
  ADMIN_TOAST_ACCESS_CODE_CHANGED,
  ADMIN_TOAST_APPROVED,
  ADMIN_TOAST_REJECTED,
  ADMIN_TOAST_REJECTED_AND_REFUNDED,
  ADMIN_TOAST_RETURNED_TO_HANDLING,
  CHANGED_FUTURE_PRICE_AMOUNT,
  CHANGED_FUTURE_PRICE_MATERIAL_FEE,
  CHANGED_FUTURE_PRICE_TAX_LEVEL,
  CHANGED_SETTINGS_DAYS_BEFORE,
  CHANGED_SETTINGS_MAX_DURATION,
  CHANGED_SETTINGS_MAX_RESERVATIONS,
  CHANGED_SETTINGS_MIN_DURATION,
  CHANGED_SETTINGS_RESERVABLE_FROM,
  CHANGED_SETTINGS_START_INTERVAL,
  DEFAULT_PRICE_ALWAYS_REQUESTED_UNIT,
  FUTURE_PRICE_AMOUNT,
  FUTURE_PRICE_PAYMENT_TYPE,
  FUTURE_PRICE_PRICING,
  FUTURE_PRICE_TAX_LEVEL,
  FUTURE_PRICE_UNIT,
  HOME_CITY,
  MYBOOKINGS_STATUS_CONFIRMED,
  MYBOOKINGS_STATUS_PAID_CONFIRMED,
  MYBOOKINGS_STATUS_REFUNDED,
  MYBOOKINGS_STATUS_REJECTED,
  NEW_RESERVATION_UNIT_ACCESS_TYPE,
  NEW_RESERVATION_UNIT_CLOSES,
  NEW_RESERVATION_UNIT_DESCRIPTION,
  NEW_RESERVATION_UNIT_FORM,
  NEW_RESERVATION_UNIT_KIND,
  NEW_RESERVATION_UNIT_MAX_DURATION,
  NEW_RESERVATION_UNIT_MIN_DURATION,
  NEW_RESERVATION_UNIT_NAME,
  NEW_RESERVATION_UNIT_NAME_END,
  NEW_RESERVATION_UNIT_OPENING_HOURS_TYPE,
  NEW_RESERVATION_UNIT_OPENS,
  NEW_RESERVATION_UNIT_PRICING,
  NEW_RESERVATION_UNIT_RESERVABLE_FROM,
  NEW_RESERVATION_UNIT_TYPE,
  NOTIFICATION_BANNER_CLEANUP_PATTERN,
  NOTIFICATION_BANNER_MESSAGE_ERROR,
  NOTIFICATION_BANNER_MESSAGE_NORMAL,
  NOTIFICATION_BANNER_MESSAGE_WARNING,
  PURPOSE_OF_THE_BOOKING,
  RECURRING_BOOKING_WEEKDAYS,
  RESERVATION_STATUS_DIALOG,
  RESERVATION_TIME_NOT_FREE,
  SINGLEBOOKING_COMPANY_BUSINESS_ID,
  SINGLEBOOKING_COMPANY_NAME,
  SINGLEBOOKING_DESCRIPTION,
  SINGLEBOOKING_NO_PAYMENT_ADMIN_SIDE,
  SINGLEBOOKING_NUMBER_OF_PERSONS,
  SINGLEBOOKING_SUBVENTED_ADMIN_SIDE_AGE_GROUP,
  SINGLEBOOKING_SUBVENTED_PRICE_ADMIN_SIDE,
} from "../../Resources/texts_FI";
import {
  ALWAYS_PAID_UNIT_SUBVENTED_WITH_UNIT_LOCATION,
  HANDLED_ROUND,
  HANDLED_ROUND_SECTIONS,
  TEXT_CHECK_TIMEOUT,
} from "../../Resources/variables";
import type { HandledRoundSection, PaidRoundInAllocation } from "../../Resources/variables";

/** The section's weekly time in the made reservations' tab of the handled round, e.g. "Ma 8:00–10:00" */
const madeTimeOf = (section: HandledRoundSection) => {
  const [short_weekday] = RECURRING_BOOKING_WEEKDAYS[section.weekday];
  return `${short_weekday} ${section.begins}:00–${section.ends}:00`;
};

/** The admin UI's top navigation links, which the permission checks look for */
const ADMIN_LINKS = {
  reservations: "/kasittely/reservations",
  requested: "/kasittely/reservations/requested",
  myUnits: "/kasittely/my-units",
  applicationRounds: "/kasittely/application-rounds",
  notifications: "/kasittely/notifications",
  reservationUnits: "/kasittely/reservation-units",
  units: "/kasittely/units",
} as const;

type AdminLink = keyof typeof ADMIN_LINKS;

/** The admin's workflow keywords: handling bookings, access codes, menus by role and banners. */
export class AppAdmin extends PageObject {
  /** The reservation's access code (Ovikoodi) */
  private get accessCodeInfo() {
    return this.page.getByTestId("reservation__info--Ovikoodi");
  }

  /** The new reservation dialog's accept button */
  private get acceptReservationButton() {
    return this.page.getByTestId("CreateReservationModal__accept-reservation");
  }

  @step("app_admin.Admin Checks The Info And Sets Reservation Free And Approves It")
  async adminChecksTheInfoAndSetsReservationFreeAndApprovesIt() {
    await this.pages.adminReservations.adminChecksReservationH1(this.state.bookingNumOnlyBookingNameSubvented);
    await this.pages.adminReservations.adminChecksReservationTitleTagline(this.state.reservationTagline);
    await this.pages.adminReservations.adminChecksReservationInfoBeforeHandling(
      SINGLEBOOKING_SUBVENTED_PRICE_ADMIN_SIDE,
      ADMIN_STATUS_PROCESSED,
      PURPOSE_OF_THE_BOOKING,
      SINGLEBOOKING_DESCRIPTION,
      SINGLEBOOKING_NUMBER_OF_PERSONS,
      SINGLEBOOKING_SUBVENTED_ADMIN_SIDE_AGE_GROUP
    );
    await this.pages.adminReservations.adminClicksButtonInReservationPage(
      this.page.getByTestId("approval-buttons__approve-button")
    );
    // Waits for the approval dialog
    await this.pages.adminReservations.adminChecksReasonForSubventionInDialog();
    await this.pages.adminReservations.adminClicksSetReservationToFree();
    await this.pages.adminReservations.adminClicksButtonInReservationPage(
      this.page.getByTestId("approval-dialog__accept-button")
    );
    await this.pages.popups.checkAndCloseTheToast(ADMIN_TOAST_APPROVED);
    // The checks wait until the payment status is updated
    await this.pages.adminReservations.adminChecksReservationInfoAfterHandling(
      SINGLEBOOKING_NO_PAYMENT_ADMIN_SIDE,
      MYBOOKINGS_STATUS_CONFIRMED,
      PURPOSE_OF_THE_BOOKING,
      SINGLEBOOKING_DESCRIPTION,
      SINGLEBOOKING_NUMBER_OF_PERSONS,
      SINGLEBOOKING_SUBVENTED_ADMIN_SIDE_AGE_GROUP,
      null
    );
  }

  @step("app_admin.Admin Checks The Info And Cancels Reservation")
  async adminChecksTheInfoAndCancelsReservation() {
    await this.pages.adminReservations.adminChecksReservationH1(this.state.bookingNumOnlyBookingNameSubvented);
    await this.pages.adminReservations.adminChecksReservationTitleTagline(this.state.reservationTagline);
    await this.pages.adminReservations.adminChecksReservationInfoBeforeHandling(
      DEFAULT_PRICE_ALWAYS_REQUESTED_UNIT,
      ADMIN_STATUS_PROCESSED,
      PURPOSE_OF_THE_BOOKING,
      SINGLEBOOKING_DESCRIPTION,
      SINGLEBOOKING_NUMBER_OF_PERSONS,
      null
    );
    await this.adminRejectsReservationAndChecksTheStatus();
    await this.pages.adminReservations.adminSavesReservationNumber();
    await this.pages.adminReservations.adminChecksReservationInfoAfterHandling(
      DEFAULT_PRICE_ALWAYS_REQUESTED_UNIT,
      MYBOOKINGS_STATUS_REJECTED,
      PURPOSE_OF_THE_BOOKING,
      SINGLEBOOKING_DESCRIPTION,
      SINGLEBOOKING_NUMBER_OF_PERSONS,
      null,
      ADMIN_REASON_REJECTED
    );
  }

  @step("app_admin.Admin Returns Reservation To Handling State From Rejected State")
  async adminReturnsReservationToHandlingStateFromRejectedState() {
    // When UI is scrolled down, a sticky header appears with the same selector name
    // Using nth=-1 to target the last element
    await this.pages.adminReservations.adminClicksButtonInReservationPage(
      this.page.getByTestId("approval-buttons__return-to-handling-button").last()
    );
    await this.page
      .locator("#info-dialog")
      .getByRole("button", { name: RESERVATION_STATUS_DIALOG, exact: true })
      .click();
    await this.pages.popups.checkAndCloseTheToast(ADMIN_TOAST_RETURNED_TO_HANDLING);
    await this.pages.adminReservations.adminChecksReservationStatus(ADMIN_STATUS_PROCESSED);
  }

  @step("app_admin.Admin Approves Reservation With Its Price")
  async adminApprovesReservationWithItsPrice() {
    // When UI is scrolled down, a sticky header appears with the same selector name, so the last one is clicked
    await this.pages.adminReservations.adminClicksButtonInReservationPage(
      this.page.getByTestId("approval-buttons__approve-button").last()
    );
    // A booking that doesn't apply for a free booking keeps its price, so the dialog has no price field
    await this.pages.adminReservations.adminClicksButtonInReservationPage(
      this.page.getByTestId("approval-dialog__accept-button")
    );
    await this.pages.popups.checkAndCloseTheToast(ADMIN_TOAST_APPROVED);
    await this.pages.adminReservations.adminChecksReservationStatus(MYBOOKINGS_STATUS_CONFIRMED);
  }

  /** The paid booking of a company: its state, its price and payment status, and the company's info */
  @step("app_admin.Admin Checks The Paid Company Reservation")
  async adminChecksThePaidCompanyReservation() {
    await this.pages.adminReservations.adminChecksReservationStatus(MYBOOKINGS_STATUS_CONFIRMED);
    await this.pages.adminReservations.adminChecksReservationPaymentInfo(
      DEFAULT_PRICE_ALWAYS_REQUESTED_UNIT,
      MYBOOKINGS_STATUS_PAID_CONFIRMED
    );
    await this.pages.adminReservations.adminChecksReservationCompanyInfo(
      SINGLEBOOKING_COMPANY_NAME,
      SINGLEBOOKING_COMPANY_BUSINESS_ID,
      HOME_CITY
    );
  }

  /** Denies a paid booking and refunds its payment. The deny button stays disabled until a refund choice is made. */
  @step("app_admin.Admin Denies Paid Reservation With Refund")
  async adminDeniesPaidReservationWithRefund() {
    // Click the last one to avoid strict mode violation that might happen when accordion is open
    await this.page.getByTestId("approval-buttons__reject-button").last().click();
    await this.pages.adminReservations.adminSelectsReasonForRejection(ADMIN_REASON_REJECTED);
    const deny_button = this.page.getByTestId("deny-dialog__deny-button");
    // The choice has the price in its name. The circle of a radio's label is drawn over its input, so a click on the
    // input would hit the label.
    const refund = this.page.getByRole("radio", { name: ADMIN_REFUND_CHOICE_ALWAYS_REQUESTED_UNIT, exact: true });
    const refund_label = refund.locator("..").getByText(ADMIN_REFUND_CHOICE_ALWAYS_REQUESTED_UNIT, { exact: true });
    await expect(refund_label, "The dialog offers to refund the payment").toBeVisible();
    await expect(deny_button, "The deny button is disabled until a refund choice is made").toBeDisabled();
    await refund_label.click();
    await expect(refund, "The refund is chosen").toBeChecked();
    await deny_button.click();
    await this.pages.popups.checkAndCloseTheToast(ADMIN_TOAST_REJECTED_AND_REFUNDED);
    await this.pages.adminReservations.adminChecksReservationStatus(MYBOOKINGS_STATUS_REJECTED);
  }

  /** The denied booking whose payment is refunded: its state, its price and payment status */
  @step("app_admin.Admin Checks The Refunded Reservation")
  async adminChecksTheRefundedReservation() {
    await this.pages.adminReservations.adminChecksReservationStatus(MYBOOKINGS_STATUS_REJECTED);
    await this.pages.adminReservations.adminChecksReservationPaymentInfo(
      DEFAULT_PRICE_ALWAYS_REQUESTED_UNIT,
      MYBOOKINGS_STATUS_REFUNDED
    );
  }

  @step("app_admin.Admin Edits Reservation Time")
  async adminEditsReservationTime() {
    await log("Reservation needs to be approved first in order to do this step", { level: "DEBUG" });

    // Saves the new date and times in state (modified…SubventedReservation)
    await this.pages.adminReservations.adminOpensCalendarAndChangesReservationTime();
    await this.pages.dataModification.setInfoCardDurationTimeInfo(
      this.state.modifiedStarttimeSubventedReservation,
      this.state.modifiedDateSubventedReservation
    );
    const [admin_modified_formatted_date, admin_modified_formatted_date_minus_t] =
      await this.pages.dataModification.setInfoCardDurationTimeInfo(
        this.state.modifiedStarttimeSubventedReservation,
        this.state.modifiedDateSubventedReservation
      );

    this.state.adminModifiesTimeOfInfoCard = admin_modified_formatted_date;
    this.state.adminModifiesTimeOfInfoCardMinusT = admin_modified_formatted_date_minus_t;

    // Updates state.reservationTagline to the new time
    await this.pages.dataModification.formatsTaglineForAdminSide(
      this.state.adminModifiesTimeOfInfoCard,
      ALWAYS_PAID_UNIT_SUBVENTED_WITH_UNIT_LOCATION
    );
    await this.pages.adminReservations.adminChecksReservationH1(this.state.bookingNumOnlyBookingNameSubvented);
    await this.pages.adminReservations.adminChecksReservationTitleTagline(this.state.reservationTagline);
    await this.pages.adminReservations.adminChecksReservationStatus(MYBOOKINGS_STATUS_CONFIRMED);
  }

  @step("app_admin.Admin Navigates To Own Units And Selects Unit Group")
  async adminNavigatesToOwnUnitsAndSelectsUnitGroup(unit_group_name: string) {
    await this.pages.adminNavigationMenu.adminNavigatesToMyUnits();
    await this.pages.adminMyUnits.adminSearchesOwnUnitAndClicksIt(unit_group_name);
  }

  @step("app_admin.Admin Opens Make Reservation Modal And Selects Unit")
  async adminOpensMakeReservationModalAndSelectsUnit(unit_name: string) {
    await this.pages.adminMyUnits.adminClicksMakeReservation();
    await this.pages.adminMyUnits.adminSelectsUnitFromReservationUnitsDropdown(unit_name);
  }

  @step("app_admin.Admin Checks That Reservation Cannot Be Made")
  async adminChecksThatReservationCannotBeMade() {
    await this.pages.adminMyUnits.adminChecksMakeReservationButtonIsDisabled();
  }

  // Reservation units
  /**
   * Creates a reservation unit on a space of the unit (toimipiste), and returns it. The admin saves the reservation
   * unit as a draft, sets its opening hours on weekdays in the opening hours service (Aukiolosovellus), and publishes
   * it. With a closed day, e.g. 9.12.2026, the admin also closes that day in the service. Each reservation unit has a
   * name of its own, so the customer's search finds only one.
   */
  @step("app_admin.Admin Creates Reservation Unit With Opening Hours")
  async adminCreatesReservationUnitWithOpeningHours(unit_location: string, space: string, closed_day?: string) {
    const name_with_time = await this.pages.dataModification.addTimeStamp(NEW_RESERVATION_UNIT_NAME);
    // Tests that run at the same time can create their reservation units in the same second
    const random_part = await this.pages.dataModification.generateRandomLetterAndNumber();
    const name = `${name_with_time} ${random_part} ${NEW_RESERVATION_UNIT_NAME_END}`;
    await this.pages.adminNavigationMenu.adminNavigatesToUnits();
    await this.pages.adminUnits.adminSearchesUnitAndOpensIt(unit_location);
    await this.pages.adminUnits.adminClicksCreateNewReservationUnit(unit_location);

    const editor = this.pages.adminReservationUnitEditor;
    await editor.adminFillsBasicInformation(NEW_RESERVATION_UNIT_KIND, name, space);
    await editor.adminFillsTypeAndDescriptions(NEW_RESERVATION_UNIT_TYPE, NEW_RESERVATION_UNIT_DESCRIPTION);
    await editor.adminFillsReservationSettings(
      NEW_RESERVATION_UNIT_MIN_DURATION,
      NEW_RESERVATION_UNIT_MAX_DURATION,
      NEW_RESERVATION_UNIT_RESERVABLE_FROM,
      NEW_RESERVATION_UNIT_FORM
    );
    await editor.adminSetsThePrice(NEW_RESERVATION_UNIT_PRICING);
    // A new reservation unit needs an access type that has begun. A past date is refused, so it begins today.
    const today = await this.pages.dataModification.getDateToday();
    await editor.adminAddsAccessType(NEW_RESERVATION_UNIT_ACCESS_TYPE, today);
    const pk = await editor.adminSavesTheReservationUnitAsDraft(name);

    const editor_page = this.page;
    await editor.adminOpensTheOpeningHoursService();
    await this.pages.adminOpeningHours.adminAddsOpeningHoursForWeekdays(
      NEW_RESERVATION_UNIT_OPENING_HOURS_TYPE,
      NEW_RESERVATION_UNIT_OPENS,
      NEW_RESERVATION_UNIT_CLOSES
    );
    if (closed_day != null) {
      await this.pages.adminOpeningHours.adminAddsClosedExceptionDay(closed_day);
    }
    // The service's tab closes, and the admin goes on in the editor
    await this.page.close();
    await this.session.switchTo(editor_page);

    await editor.adminPublishesTheReservationUnit();
    return new NewReservationUnit(name, unit_location, pk);
  }

  /** Changes the reservation settings of the published reservation unit in the editor, and publishes the changes */
  @step("app_admin.Admin Changes Reservation Settings And Publishes")
  async adminChangesReservationSettingsAndPublishes() {
    const editor = this.pages.adminReservationUnitEditor;
    await editor.adminChangesReservationSettings(
      CHANGED_SETTINGS_MIN_DURATION,
      CHANGED_SETTINGS_MAX_DURATION,
      CHANGED_SETTINGS_START_INTERVAL,
      CHANGED_SETTINGS_RESERVABLE_FROM,
      CHANGED_SETTINGS_DAYS_BEFORE,
      CHANGED_SETTINGS_MAX_RESERVATIONS
    );
    await editor.adminPublishesTheReservationUnit();
  }

  /**
   * Adds a paid price to the published reservation unit in the editor, from the date on, e.g. 9.12.2026, and publishes
   * it. The reservation unit is free until then.
   */
  @step("app_admin.Admin Adds A Future Price And Publishes")
  async adminAddsAFuturePriceAndPublishes(begins: string) {
    const editor = this.pages.adminReservationUnitEditor;
    await editor.adminSetsTheFuturePrice(
      begins,
      FUTURE_PRICE_PRICING,
      FUTURE_PRICE_AMOUNT,
      FUTURE_PRICE_UNIT,
      FUTURE_PRICE_TAX_LEVEL,
      FUTURE_PRICE_PAYMENT_TYPE
    );
    await editor.adminPublishesTheReservationUnit();
  }

  /**
   * Changes the saved new price of the published reservation unit in the editor, and publishes the change: the price
   * with tax and the tax level change, and the price gets a material fee. The new price begins on the date, e.g.
   * 9.12.2026. First checks that the editor shows the saved price, because a new price saved in its place would look
   * the same to the customer.
   */
  @step("app_admin.Admin Changes The Future Price And Publishes")
  async adminChangesTheFuturePriceAndPublishes(begins: string) {
    const editor = this.pages.adminReservationUnitEditor;
    await editor.adminChecksTheSavedFuturePrice(
      begins,
      FUTURE_PRICE_PRICING,
      FUTURE_PRICE_AMOUNT,
      FUTURE_PRICE_UNIT,
      FUTURE_PRICE_TAX_LEVEL
    );
    await editor.adminSetsTheFuturePrice(
      begins,
      FUTURE_PRICE_PRICING,
      CHANGED_FUTURE_PRICE_AMOUNT,
      FUTURE_PRICE_UNIT,
      CHANGED_FUTURE_PRICE_TAX_LEVEL,
      FUTURE_PRICE_PAYMENT_TYPE
    );
    await editor.adminAddsAMaterialFeeToTheFuturePrice(CHANGED_FUTURE_PRICE_MATERIAL_FEE);
    await editor.adminPublishesTheReservationUnit();
  }

  // Seasonal application rounds
  /** Opens a round in allocation from the list of rounds, and its allocation view */
  @step("app_admin.Admin Opens The Allocation View Of The Application Round")
  async adminOpensTheAllocationViewOfTheApplicationRound(round_name: string) {
    await this.pages.adminNavigationMenu.adminNavigatesToApplicationRounds();
    await this.pages.adminApplicationRounds.adminOpensTheApplicationRound(round_name, ADMIN_ROUND_STATUS_IN_ALLOCATION);
    await this.pages.adminApplicationRounds.adminOpensTheAllocationOfTheRound();
  }

  /** Opens a round in allocation from the list of rounds, and the tab of its allocated times */
  @step("app_admin.Admin Opens The Allocated Times Of The Application Round")
  async adminOpensTheAllocatedTimesOfTheApplicationRound(round_name: string) {
    await this.pages.adminNavigationMenu.adminNavigatesToApplicationRounds();
    await this.pages.adminApplicationRounds.adminOpensTheApplicationRound(round_name, ADMIN_ROUND_STATUS_IN_ALLOCATION);
    await this.pages.adminApplicationRounds.adminOpensTheTab(ADMIN_ROUND_ALLOCATED_TIMES_TAB);
  }

  /**
   * Opens the round from the list of rounds, and in its allocation view gives the round's only section the time that
   * the section asks for. The section's application is then handled, and the calendar shows the time as allocated.
   */
  @step("app_admin.Admin Allocates The Section Of The Application Round")
  async adminAllocatesTheSectionOfTheApplicationRound(round: PaidRoundInAllocation) {
    const [weekday, begins, ends] = round.time;
    await this.adminOpensTheAllocationViewOfTheApplicationRound(round.name);
    await this.pages.adminAllocation.adminSelectsTheTime(weekday, begins, ends);
    await this.pages.adminAllocation.adminAllocatesTheTimeToTheSection(round.section);
    await this.pages.adminAllocation.adminChecksTheTimeInTheCalendar(weekday, begins, ends, ADMIN_ALLOCATION_ALLOCATED);
  }

  /**
   * Opens the allocated round from the list of rounds, where it is still in allocation, ends its handling, which makes
   * the section's reservations, and sends the results to the applicant. Then checks the made reservations' tab.
   */
  @step("app_admin.Admin Ends The Handling And Sends The Results Of The Application Round")
  async adminEndsTheHandlingAndSendsTheResultsOfTheApplicationRound(round: PaidRoundInAllocation) {
    const rounds = this.pages.adminApplicationRounds;
    await this.pages.adminNavigationMenu.adminNavigatesToApplicationRounds();
    await rounds.adminOpensTheApplicationRound(round.name, ADMIN_ROUND_STATUS_IN_ALLOCATION);
    await rounds.adminEndsTheHandlingOfTheRound();
    await rounds.adminSendsTheResultsOfTheRound(round.name);
    await rounds.adminChecksTheMadeReservationsOfTheSection(round.section, round.madeTime);
  }

  /**
   * Checks the made reservations' tab of the handled round, whose page is open: each section's row has the section's
   * weekly time, e.g. "Ma 8:00–10:00", and there are no other rows.
   */
  @step("app_admin.Admin Checks The Made Reservations Of The Handled Round")
  async adminChecksTheMadeReservationsOfTheHandledRound() {
    for (const section of HANDLED_ROUND_SECTIONS) {
      // oxlint-disable-next-line no-await-in-loop -- one section at a time
      await this.pages.adminApplicationRounds.adminChecksTheMadeReservationsOfTheSection(
        section.name,
        madeTimeOf(section)
      );
    }
    await expect(
      this.page
        .getByRole("tabpanel")
        .getByRole("row")
        .filter({ has: this.page.getByRole("cell") }),
      "The tab has no other sections"
    ).toHaveCount(HANDLED_ROUND_SECTIONS.length);
  }

  /**
   * Opens the handled round from the list of rounds, and the section's series from the round's made reservations: the
   * page of the series' first reservation, with the list of the series' dates open.
   */
  @step("app_admin.Admin Opens The Series Of The Handled Round Section")
  async adminOpensTheSeriesOfTheHandledRoundSection(section: HandledRoundSection) {
    const rounds = this.pages.adminApplicationRounds;
    await this.pages.adminNavigationMenu.adminNavigatesToApplicationRounds();
    await rounds.adminOpensTheRoundFromThePreviousRounds(HANDLED_ROUND);
    await rounds.adminOpensTheSeriesOfTheSection(section.name, madeTimeOf(section));
    await this.pages.adminReservations.adminOpensTheDatesOfTheSeries();
  }

  // Access code
  @step("app_admin.Admin Opens Access Code Modal")
  async adminOpensAccessCodeModal() {
    await this.pages.adminReservations.adminOpenAccessCodeModal();
  }

  @step("app_admin.Admin Changes Access Code")
  async adminChangesAccessCode() {
    await this.pages.adminReservations.adminChangesAccessCode();
    await this.pages.adminReservations.adminClicksConfirmAccessCodeButton();
    await this.pages.popups.checkAndCloseTheToast(ADMIN_TOAST_ACCESS_CODE_CHANGED);
    // Admin Checks Access Code Does Not Match waits until the access code has changed
    await expect(this.accessCodeInfo).toBeVisible();
  }

  /** Verifies that the access code matches the expected value. */
  @step("app_admin.Admin Checks Access Code Matches")
  async adminChecksAccessCodeMatches(access_code: string) {
    await expect(this.accessCodeInfo).toHaveText(access_code, {
      useInnerText: true,
      timeout: TEXT_CHECK_TIMEOUT,
    });
  }

  /** Verifies that the access code does NOT match the expected value. */
  @step("app_admin.Admin Checks Access Code Does Not Match")
  async adminChecksAccessCodeDoesNotMatch(access_code: string) {
    // Waits until the row shows another code. A missing row fails the check.
    await expect(this.accessCodeInfo, "The access code has changed").not.toHaveText(access_code, {
      useInnerText: true,
      timeout: TEXT_CHECK_TIMEOUT,
    });
  }

  @step("app_admin.Admin Saves Access Code")
  async adminSavesAccessCode() {
    const access_code = await this.accessCodeInfo.innerText();
    this.state.accessCodeAdminside = access_code;
    await log(this.state.accessCodeAdminside);

    // Top navigation
  }

  /**
   * Checks the top navigation's links: first the shown ones, which wait for the navigation to render, then the hidden
   * ones. The checks are soft, so the report lists every wrong link and the test fails at the end.
   */
  private async checkTopNavigation(shown: AdminLink[], hidden: AdminLink[]) {
    for (const link of shown) {
      // oxlint-disable-next-line no-await-in-loop -- one link after another, the shown ones first
      await expect
        .soft(this.page.locator(`[href="${ADMIN_LINKS[link]}"]`), `The menu has a link to ${ADMIN_LINKS[link]}`)
        .not.toHaveCount(0);
    }
    for (const link of hidden) {
      // oxlint-disable-next-line no-await-in-loop -- after the shown links, so the navigation has rendered
      await expect
        .soft(this.page.locator(`[href="${ADMIN_LINKS[link]}"]`), `The menu has no link to ${ADMIN_LINKS[link]}`)
        .toHaveCount(0);
    }
  }

  // Basic permissions
  @step("app_admin.Admin Checks Top Navigation For Notification Manager")
  async adminChecksTopNavigationForNotificationManager() {
    await this.checkTopNavigation(
      ["notifications"],
      ["reservations", "reservationUnits", "units", "myUnits", "applicationRounds", "requested"]
    );
  }

  @step("app_admin.Admin Checks Top Navigation For Reserver")
  async adminChecksTopNavigationForReserver() {
    await this.checkTopNavigation(
      ["reservations", "requested", "myUnits"],
      ["notifications", "reservationUnits", "units", "applicationRounds"]
    );
  }

  @step("app_admin.Admin Checks Top Navigation For Viewer")
  async adminChecksTopNavigationForViewer() {
    await this.checkTopNavigation(
      ["reservations", "requested", "myUnits"],
      ["notifications", "reservationUnits", "units", "applicationRounds"]
    );
  }

  @step("app_admin.Admin Checks Top Navigation For Handler")
  async adminChecksTopNavigationForHandler() {
    await this.checkTopNavigation(
      ["reservations", "requested", "myUnits", "applicationRounds"],
      ["notifications", "reservationUnits", "units"]
    );
  }

  @step("app_admin.Admin Checks Top Navigation For Admin")
  async adminChecksTopNavigationForAdmin() {
    await this.checkTopNavigation(
      ["reservations", "requested", "myUnits", "applicationRounds", "notifications", "reservationUnits", "units"],
      []
    );
  }

  // Unit permissions
  @step("app_admin.Admin Checks Top Navigation For Notification Manager With Unit Permissions")
  async adminChecksTopNavigationForNotificationManagerWithUnitPermissions() {
    await this.checkTopNavigation(
      ["myUnits"],
      ["notifications", "reservations", "requested", "applicationRounds", "reservationUnits", "units"]
    );
  }

  @step("app_admin.Admin Checks Top Navigation For Viewer With Unit Permissions")
  async adminChecksTopNavigationForViewerWithUnitPermissions() {
    await this.checkTopNavigation(
      ["myUnits", "reservations", "requested"],
      ["notifications", "applicationRounds", "reservationUnits", "units"]
    );
  }

  @step("app_admin.Admin Checks Top Navigation For Reserver With Unit Permissions")
  async adminChecksTopNavigationForReserverWithUnitPermissions() {
    await this.checkTopNavigation(
      ["myUnits", "reservations", "requested"],
      ["notifications", "applicationRounds", "reservationUnits", "units"]
    );
  }

  @step("app_admin.Admin Checks Top Navigation For Handler With Unit Permissions")
  async adminChecksTopNavigationForHandlerWithUnitPermissions() {
    await this.checkTopNavigation(
      ["applicationRounds", "myUnits", "reservations", "requested"],
      ["notifications", "reservationUnits", "units"]
    );
  }

  @step("app_admin.Admin Checks Top Navigation For Admin With Unit Permissions")
  async adminChecksTopNavigationForAdminWithUnitPermissions() {
    await this.checkTopNavigation(
      ["applicationRounds", "reservationUnits", "units", "myUnits", "reservations", "requested"],
      ["notifications"]
    );
  }

  // Group unit permissions
  @step("app_admin.Admin Checks Top Navigation For Notification Manager With Group Unit Permissions")
  async adminChecksTopNavigationForNotificationManagerWithGroupUnitPermissions() {
    await this.checkTopNavigation(
      ["myUnits"],
      ["notifications", "reservations", "requested", "applicationRounds", "reservationUnits", "units"]
    );
  }

  @step("app_admin.Admin Checks Top Navigation For Viewer With Group Unit Permissions")
  async adminChecksTopNavigationForViewerWithGroupUnitPermissions() {
    await this.checkTopNavigation(
      ["myUnits", "reservations", "requested"],
      ["notifications", "applicationRounds", "reservationUnits", "units"]
    );
  }

  @step("app_admin.Admin Checks Top Navigation For Reserver With Group Unit Permissions")
  async adminChecksTopNavigationForReserverWithGroupUnitPermissions() {
    await this.checkTopNavigation(
      ["myUnits", "reservations", "requested"],
      ["notifications", "applicationRounds", "reservationUnits", "units"]
    );
  }

  @step("app_admin.Admin Checks Top Navigation For Handler With Group Unit Permissions")
  async adminChecksTopNavigationForHandlerWithGroupUnitPermissions() {
    await this.checkTopNavigation(
      ["applicationRounds", "myUnits", "reservations", "requested"],
      ["notifications", "reservationUnits", "units"]
    );
  }

  @step("app_admin.Admin Checks Top Navigation For Admin With Group Unit Permissions")
  async adminChecksTopNavigationForAdminWithGroupUnitPermissions() {
    await this.checkTopNavigation(
      ["applicationRounds", "reservationUnits", "units", "myUnits", "reservations", "requested"],
      ["notifications"]
    );

    // Not currently in use
    // This was used to navigate to reservations through calendar view
    // Admin Navigates To Reservations By Units And Checks Reservation Info
    // ${ByUnitsElement}=  Browser.Get Element  css=[role="tablist"] >> span:text-is("${RESERVATIONS_BY_UNITS_FI}")
    // Click  ${ByUnitsElement}
    // admin_reservations.Admin Selects Reservation Unit  ${ALWAYS_FREE_UNIT}
    // admin_reservations.Admin Finds Reservation And Clicks It  ${CALENDAR_EVENT_NAME}
    // app_common.Switch To New Tab From Current Page
    // admin_reservations.Admin Checks Reservation Title Tagline  ${RESERVATION_TAGLINE}
    // admin_reservations.Admin Checks Reservation User Info
  }

  @step("app_admin.Admin Clicks Make Reservation And Checks Dialog Opens")
  async adminClicksMakeReservationAndChecksDialogOpens() {
    await this.pages.adminMyUnits.adminClicksMakeReservation();
    await expect(this.page.locator("#info-dialog"), "The reservation dialog opens").toBeVisible();
  }

  @step("app_admin.Admin Rejects Reservation And Checks The Status")
  async adminRejectsReservationAndChecksTheStatus() {
    // Click the last one to avoid strict mode violation that might happen when accordion is open
    await this.page.getByTestId("approval-buttons__reject-button").last().click();
    await this.pages.adminReservations.adminSelectsReasonForRejection(ADMIN_REASON_REJECTED);
    await this.page.getByTestId("deny-dialog__deny-button").click();
    await this.pages.popups.checkAndCloseTheToast(ADMIN_TOAST_REJECTED);
    await this.pages.adminReservations.adminChecksReservationStatus(MYBOOKINGS_STATUS_REJECTED);
  }

  @step("app_admin.Admin Makes Reservation For Behalf And Clicks Submit")
  async adminMakesReservationForBehalfAndClicksSubmit() {
    await log(
      "This sets variables for MODIFIED_HOUR_STARTTIME_SUBVENTED_RESERVATION, MODIFIED_HOUR_ENDTIME_SUBVENTED_RESERVATION, MODIFIED_DATE_SUBVENTED_RESERVATION and MODIFIED_STARTTIME_SUBVENTED_RESERVATION",
      { level: "DEBUG" }
    );

    // A new random date, and start and end hours
    const [date_plus_x_days, start_hour, end_hour] = await this.pages.dataModification.getModifiedDateAndTime();

    this.state.unavailableReservationDate = date_plus_x_days;
    this.state.unavailableReservationHourStarttime = start_hour;
    this.state.unavailableReservationHourEndtime = end_hour;

    await this.pages.adminReservations.adminEntersReservationTimeAndTypeOfReservation(
      "[for=BEHALF]",
      this.state.unavailableReservationHourStarttime,
      this.state.unavailableReservationHourEndtime,
      this.state.unavailableReservationDate
    );
    await this.pages.adminReservations.adminFillsReservationDetailsBehalf(); // also saves the calendar event's text
    await this.pages.adminReservations.adminClicksButtonInReservationPage(this.acceptReservationButton);
    await this.pages.adminReservations.adminVerifiesReservationModalIsClosed();
  }

  @step("app_admin.Admin Makes Reservation For Closed And Clicks Submit")
  async adminMakesReservationForClosedAndClicksSubmit() {
    // A new random date, and start and end hours
    const [date_plus_x_days, start_hour, end_hour] = await this.pages.dataModification.getModifiedDateAndTime();

    this.state.unavailableReservationDate = date_plus_x_days;
    this.state.unavailableReservationHourStarttime = start_hour;
    this.state.unavailableReservationHourEndtime = end_hour;

    await this.pages.adminReservations.adminEntersReservationTimeAndTypeOfReservation(
      "[for=BLOCKED]",
      this.state.unavailableReservationHourStarttime,
      this.state.unavailableReservationHourEndtime,
      this.state.unavailableReservationDate
    );
    await this.pages.adminReservations.adminClicksButtonInReservationPage(this.acceptReservationButton);
    await this.pages.adminReservations.adminVerifiesReservationModalIsClosed();
  }

  @step("app_admin.Admin Makes Reservation For Staff And Clicks Submit")
  async adminMakesReservationForStaffAndClicksSubmit() {
    // A new random date, and start and end hours
    const [date_plus_x_days, start_hour, end_hour] = await this.pages.dataModification.getModifiedDateAndTime();

    this.state.unavailableReservationDate = date_plus_x_days;
    this.state.unavailableReservationHourStarttime = start_hour;
    this.state.unavailableReservationHourEndtime = end_hour;

    await this.pages.adminReservations.adminEntersReservationTimeAndTypeOfReservation(
      "[for=STAFF]",
      this.state.unavailableReservationHourStarttime,
      this.state.unavailableReservationHourEndtime,
      this.state.unavailableReservationDate
    );
    await this.pages.adminReservations.adminClicksButtonInReservationPage(this.acceptReservationButton);
    await this.pages.adminReservations.adminVerifiesReservationModalIsClosed();
  }

  @step("app_admin.Admin Attempts To Make An Unavailable Reservation And Clicks Cancel")
  async adminAttemptsToMakeAnUnavailableReservationAndClicksCancel() {
    await this.pages.adminReservations.adminEntersReservationTimeAndTypeOfReservation(
      '[for="BEHALF"]',
      this.state.unavailableReservationHourStarttime,
      this.state.unavailableReservationHourEndtime,
      this.state.unavailableReservationDate
    );
    await this.acceptReservationButton.scrollIntoViewIfNeeded();
    // The warning's label and body both have the text
    await expect(this.page.getByTestId("CreateReservationModal__collision-warning")).toContainText(
      RESERVATION_TIME_NOT_FREE,
      { useInnerText: true }
    );
    await this.page.getByTestId("CreateReservationModal__cancel-reservation").click();
    await this.pages.adminReservations.adminVerifiesReservationModalIsClosed();
  }

  // Notifications
  @step("app_admin.Admin Creates Normal Notification For User And Admin Side")
  async adminCreatesNormalNotificationForUserAndAdminSide() {
    await this.pages.adminNotifications.adminClicksCreateNotificationButton();
    await this.pages.adminNotificationsCreatePage.adminSelectsImmediateValidityPeriod();
    const date_plus_60_days = await this.pages.dataModification.getDatePlus60Days();
    this.state.notificationActiveUntil = date_plus_60_days;
    await this.pages.adminNotificationsCreatePage.adminSelectsNotificationActiveUntil(
      this.state.notificationActiveUntil
    );
    // A random name: a notification can't be published under a name that exists already
    let randomvalue = await this.pages.dataModification.generateRandomLetterAndNumber();
    this.state.notificationBannerMessageName = `${NOTIFICATION_BANNER_MESSAGE_NORMAL} ${randomvalue}`;
    await this.pages.adminNotificationsCreatePage.adminFillsNotificationName(this.state.notificationBannerMessageName);
    await this.pages.adminNotificationsCreatePage.adminSelectsTypeOfNotification(NOTIFICATION_BANNER_MESSAGE_NORMAL);
    await this.pages.adminNotificationsCreatePage.adminSelectsTargetGroupAll();

    randomvalue = await this.pages.dataModification.generateRandomLetterAndNumber();
    this.state.notificationBannerMessageTextFi = `${NOTIFICATION_BANNER_MESSAGE_NORMAL} ${NOTIFICATION_BANNER_CLEANUP_PATTERN} ${randomvalue}`;
    await this.pages.adminNotificationsCreatePage.adminFillsNotificationTextFi(
      this.state.notificationBannerMessageTextFi
    );
    await this.pages.adminNotificationsCreatePage.adminPublishesNotification();
  }

  @step("app_admin.Admin Creates Warning Notification For User And Admin Side")
  async adminCreatesWarningNotificationForUserAndAdminSide() {
    await this.pages.adminNotifications.adminClicksCreateNotificationButton();
    await this.pages.adminNotificationsCreatePage.adminSelectsImmediateValidityPeriod();
    const date_plus_60_days = await this.pages.dataModification.getDatePlus60Days();
    this.state.notificationActiveUntil = date_plus_60_days;
    await this.pages.adminNotificationsCreatePage.adminSelectsNotificationActiveUntil(
      this.state.notificationActiveUntil
    );
    // A random name: a notification can't be published under a name that exists already
    let randomvalue = await this.pages.dataModification.generateRandomLetterAndNumber();
    this.state.notificationBannerMessageNameWarning = `${NOTIFICATION_BANNER_MESSAGE_WARNING} ${randomvalue}`;
    await this.pages.adminNotificationsCreatePage.adminFillsNotificationName(
      this.state.notificationBannerMessageNameWarning
    );
    await this.pages.adminNotificationsCreatePage.adminSelectsTypeOfNotification(NOTIFICATION_BANNER_MESSAGE_WARNING);
    await this.pages.adminNotificationsCreatePage.adminSelectsTargetGroupAll();
    randomvalue = await this.pages.dataModification.generateRandomLetterAndNumber();
    this.state.notificationBannerMessageTextFi = `${NOTIFICATION_BANNER_MESSAGE_WARNING} ${NOTIFICATION_BANNER_CLEANUP_PATTERN} ${randomvalue}`;
    await this.pages.adminNotificationsCreatePage.adminFillsNotificationTextFi(
      this.state.notificationBannerMessageTextFi
    );
    await this.pages.adminNotificationsCreatePage.adminPublishesNotification();
  }

  @step("app_admin.Admin Creates Error Notification For User And Admin Side")
  async adminCreatesErrorNotificationForUserAndAdminSide() {
    await this.pages.adminNotifications.adminClicksCreateNotificationButton();
    await this.pages.adminNotificationsCreatePage.adminSelectsImmediateValidityPeriod();
    const date_plus_60_days = await this.pages.dataModification.getDatePlus60Days();
    this.state.notificationActiveUntil = date_plus_60_days;
    await this.pages.adminNotificationsCreatePage.adminSelectsNotificationActiveUntil(
      this.state.notificationActiveUntil
    );
    // A random name: a notification can't be published under a name that exists already
    let randomvalue = await this.pages.dataModification.generateRandomLetterAndNumber();
    this.state.notificationBannerMessageNameError = `${NOTIFICATION_BANNER_MESSAGE_ERROR} ${randomvalue}`;
    await this.pages.adminNotificationsCreatePage.adminFillsNotificationName(
      this.state.notificationBannerMessageNameError
    );
    await this.pages.adminNotificationsCreatePage.adminSelectsTypeOfNotification(NOTIFICATION_BANNER_MESSAGE_ERROR);
    await this.pages.adminNotificationsCreatePage.adminSelectsTargetGroupAll();

    randomvalue = await this.pages.dataModification.generateRandomLetterAndNumber();
    this.state.notificationBannerMessageTextFi = `${NOTIFICATION_BANNER_MESSAGE_ERROR} ${NOTIFICATION_BANNER_CLEANUP_PATTERN} ${randomvalue}`;
    await this.pages.adminNotificationsCreatePage.adminFillsNotificationTextFi(
      this.state.notificationBannerMessageTextFi
    );
    await this.pages.adminNotificationsCreatePage.adminPublishesNotification();
  }
}
