import { test } from "@playwright/test";
import { readFile } from "node:fs/promises";
import { acquireLock, releaseLock } from "../../../lib/locks";
import { retry } from "../../../lib/retry";
import { step, expect, log } from "../../../lib/runtime";
import { Booking } from "../../booking";
import { PageObject } from "../../page-object";
import type { NewReservationUnit } from "../../reservation-unit";
import {
  AGEGROUP_OF_PERSONS,
  ALWAYS_REQUESTED_UNIT_PAID_PRICE_VAT_INCL,
  APPLICATION_RESERVATION_COUNT,
  APPLICATION_TOAST_CANCELLED,
  APPLICATION_TOAST_CANCELLED_ALL_START,
  CHANGED_SETTINGS_DURATIONS,
  CHANGED_SETTINGS_HEADER_DURATION,
  CHANGED_SETTINGS_RESERVATION_INFO,
  EMPTY_STATE_MESSAGE_RECURRING_APPLICATIONS,
  HOME_CITY,
  IN_RESERVATIONS_STATUS_CANCELED,
  MYBOOKINGS_FI,
  MYBOOKINGS_STATUS_CANCELED,
  MYBOOKINGS_STATUS_CONFIRMED,
  MYBOOKINGS_STATUS_REJECTED,
  MYBOOKINGS_STATUS_WAITING_FOR_PAYMENT,
  NEW_RESERVATION_UNIT_ACCESS_TYPE,
  NEW_RESERVATION_UNIT_DESCRIPTION,
  NEW_RESERVATION_UNIT_OPENS,
  NEW_RESERVATION_UNIT_PERSONS,
  NEW_RESERVATION_UNIT_PRICING,
  NEW_RESERVATION_UNIT_TYPE,
  PURPOSE_OF_THE_BOOKING,
  REASON_FOR_CANCELLATION,
  RECURRING_BOOKING_ADDITIONAL_INFO,
  RECURRING_BOOKING_AGE_GROUP_TEXT,
  RECURRING_BOOKING_CITY,
  RECURRING_BOOKING_EMAIL,
  RECURRING_BOOKING_FIRST_NAME,
  RECURRING_BOOKING_LAST_NAME,
  RECURRING_BOOKING_MAX_LENGTH_TEXT,
  RECURRING_BOOKING_MIN_LENGTH_TEXT,
  RECURRING_BOOKING_NAME,
  RECURRING_BOOKING_NO_TIMES_ERROR,
  RECURRING_BOOKING_NO_TIMES_TITLE,
  RECURRING_BOOKING_PHONE_NUMBER,
  RECURRING_BOOKING_POST_CODE,
  RECURRING_BOOKING_PRIMARY_TIME,
  RECURRING_BOOKING_PURPOSE_TEXT,
  RECURRING_BOOKING_RESERVATION_PER_WEEK,
  RECURRING_BOOKING_SECONDARY_TIME,
  RECURRING_BOOKING_SIZE_OF_GROUP,
  RECURRING_BOOKING_STREET_ADDRESS,
  RECURRING_BOOKING_TOO_SHORT_15_MIN,
  RECURRING_BOOKING_TOO_SHORT_TIMES,
  RECURRING_BOOKING_TOO_SHORT_TITLE,
  RECURRING_BOOKING_TYPE_OF_BOOKING_REQUEST_PRIMARY,
  RECURRING_BOOKING_TYPE_OF_BOOKING_REQUEST_SECONDARY,
  RECURRING_BOOKING_UNIT_NAME_KESKUSTA,
  RECURRING_BOOKING_UNIT_NAME_MALMI,
  RESERVATION_STATUS_MSG_FI,
  RESERVATION_STATUS_REQUIRESHANDLING_MSG_FI,
  RESERVEE_TYPE_COMPANY_FI,
  SEARCH_CARD_CLOSED,
  SINGLEBOOKING_COMPANY_BUSINESS_ID,
  SINGLEBOOKING_COMPANY_NAME,
  SINGLEBOOKING_DESCRIPTION,
  SINGLEBOOKING_NAME,
  SINGLEBOOKING_NO_PAYMENT,
  SINGLEBOOKING_NUMBER_OF_PERSONS,
  SINGLEBOOKING_PAID_PRICE_NEEDS_TO_BE_HANDLED_VAT_INCL,
  SINGLEBOOKING_PAID_PRICE_VAT_INCL,
  SINGLEBOOKING_SUBVENTED_PRICE_NEEDS_TO_BE_HANDLED_VAT_INCL,
  USER_LANDING_PAGE_H1_TEXT,
} from "../../Resources/texts_FI";
import {
  QUICK_RESERVATION_DURATION,
  RECURRING_FRI_15_17,
  RECURRING_MON_09_10,
  RECURRING_MON_10,
  RECURRING_MON_1015_12,
  RECURRING_MON_10_12,
  RECURRING_MON_10_13,
  RECURRING_MON_12_13,
  RECURRING_MON_13_14,
  RECURRING_SENT_TIMES,
  RECURRING_THU_07_09_CLOSED,
  RECURRING_THU_09_11_SECONDARY,
  RECURRING_THU_13_1315,
  RECURRING_THU_1845_19,
  RECURRING_THU_19_20,
  RECURRING_THU_19_21_PRIMARY,
  RECURRING_THU_19_ENDS,
  RECURRING_THU_20_21,
  RECURRING_THU_20_22_PAST_CLOSING,
  RECURRING_THU_21_23_CLOSED,
  RECURRING_THU_STARTS,
  RECURRING_TUE_11_12,
  RECURRING_TUE_11_14,
  RECURRING_TUE_12_1230,
  RECURRING_TUE_1230_14,
  RECURRING_WED_10_12,
  RESERVATION_BUSINESS,
  RESERVATION_INDIVIDUAL,
} from "../../Resources/variables";
import type { HandledRoundSection } from "../../Resources/variables";
import type { SeasonalReservation } from "../../seasonal-reservation";

/** The customer's workflow keywords: finding a unit, booking, paying, My bookings and applications. */
export class AppUser extends PageObject {
  /** The booking form's continue button */
  private get continueButton() {
    return this.page.getByTestId("reservation__button--continue");
  }

  // Front page
  @step("app_user.User Navigates To Single Booking Page")
  async userNavigatesToSingleBookingPage() {
    await this.pages.topnav.navigateToSingleBookingPage();
  }

  /** Goes to single booking and searches for the unit */
  @step("app_user.User Finds The Unit")
  async userFindsTheUnit(nameoftheunit: string) {
    await this.userNavigatesToSingleBookingPage();
    await this.userUsesSearchToFindRightUnit(nameoftheunit);
  }

  @step("app_user.User Navigates To My Bookings")
  async userNavigatesToMyBookings() {
    await this.pages.topnav.navigateToMyBookings();
  }

  @step("app_user.User Navigates To Recurring Booking Page")
  async userNavigatesToRecurringBookingPage() {
    await this.pages.topnav.navigateToRecurringBookingPage();
  }

  // Payment notification banner
  @step("app_user.User Accepts Payment To Checkout")
  async userAcceptsPaymentToCheckout() {
    await log("This clicks approve button from notification banner", { level: "DEBUG" });
    await this.pages.userLandingpage.approveInterruptedPayment();
  }

  // Checkout
  @step("app_user.User Checks Info In Paid Checkout And Confirms Booking")
  async userChecksInfoInPaidCheckoutAndConfirmsBooking(booking: Booking) {
    await log("This step gets the reservation number", { level: "DEBUG" });
    // The booking number that the order summary shows, e.g. 59927
    booking.number = await this.pages.checkout.checkTheInfoInCheckout();
  }

  /** Pays an approved booking from its page: "Maksa varaus" opens the checkout of the booking's payment */
  @step("app_user.User Pays The Approved Reservation")
  async userPaysTheApprovedReservation(booking: Booking) {
    await this.pages.mybookings.checkReservationStatus(MYBOOKINGS_STATUS_CONFIRMED);
    await this.pages.mybookings.checkReservationsPaymentStatus(MYBOOKINGS_STATUS_WAITING_FOR_PAYMENT);
    await this.pages.mybookings.clickPayReservation(booking.number);
    // The booking number that the order summary shows
    const checkout_booking_number = await this.pages.checkout.checkTheInfoInCheckout();
    expect(checkout_booking_number, `The checkout's order is for booking ${booking.number}`).toBe(booking.number);
  }

  @step("app_user.User Interrupts Paid Checkout")
  async userInterruptsPaidCheckout(input_URL: string) {
    await this.pages.checkout.interruptedCheckout(input_URL);
    await this.pages.userLandingpage.checkTheUserLandingPageH1(USER_LANDING_PAGE_H1_TEXT);
  }

  // Singlebooking
  @step("app_user.User Uses Search To Find Right Unit")
  async userUsesSearchToFindRightUnit(nameoftheunit: string) {
    // Opens the advanced search if the search field is hidden
    await this.pages.singlebooking.clickAdvancedSearchIfSearchNotVisible();
    await this.pages.singlebooking.searchUnitsByName(nameoftheunit);

    // A click is lost if the result list is re-rendered at that moment, so click again until the unit page opens
    await retry(3, 1000, () => this.openUnitFromSearchResults(nameoftheunit));
  }

  /** Checks that the search opened the reservation unit that the admin created, and the unit's info on its page */
  @step("app_user.User Checks The New Reservation Unit")
  async userChecksTheNewReservationUnit(reservation_unit: NewReservationUnit) {
    await expect(this.page, "The page is the new reservation unit's page").toHaveURL((url) =>
      url.pathname.endsWith(`/reservation-unit/${reservation_unit.pk}`)
    );
    await this.pages.reservationUnitPage.checkTheReservationUnitInfo(
      reservation_unit.name,
      reservation_unit.location,
      NEW_RESERVATION_UNIT_DESCRIPTION
    );
  }

  /**
   * Searches the new reservation unit from its closed day on, e.g. 9.12.2026: the card has the open day's first free
   * time. A search of the closed day only finds nothing, and with the closed units too, the card says "Suljettu".
   */
  @step("app_user.User Checks The Closed Day In The Search")
  async userChecksTheClosedDayInTheSearch(reservation_unit: NewReservationUnit, closed_day: string, open_day: string) {
    const search = this.pages.singlebooking;
    const infos = [
      NEW_RESERVATION_UNIT_TYPE,
      NEW_RESERVATION_UNIT_PRICING,
      NEW_RESERVATION_UNIT_PERSONS,
      NEW_RESERVATION_UNIT_ACCESS_TYPE,
    ];
    await this.userNavigatesToSingleBookingPage();
    await search.clickAdvancedSearchIfSearchNotVisible();
    await search.searchUnitsByNameAndDates(reservation_unit.name, closed_day, "", true);
    const first_free_time = `${open_day} ${NEW_RESERVATION_UNIT_OPENS}`;
    await search.checkTheSearchResult(reservation_unit.name, reservation_unit.location, infos, first_free_time);
    // "Näytä vain vapaana olevat tilat" leaves out the units that are closed on all the searched days
    await search.searchUnitsByNameAndDates(reservation_unit.name, closed_day, closed_day, true);
    await search.checkTheSearchHasNoResults();
    await search.searchUnitsByNameAndDates(reservation_unit.name, closed_day, closed_day, false);
    await search.checkTheSearchResult(reservation_unit.name, reservation_unit.location, infos, SEARCH_CARD_CLOSED);
  }

  /** Opens the unit from its search card, whose link takes the search's start date, e.g. 9.12.2026, to the unit's page */
  @step("app_user.User Opens The Unit From The Search Card")
  async userOpensTheUnitFromTheSearchCard(reservation_unit: NewReservationUnit, date: string) {
    // A click is lost if the result list is re-rendered at that moment, so click again until the unit page opens
    await retry(3, 1000, () => this.openUnitFromSearchResults(reservation_unit.name));
    await expect(this.page, `The unit's page opens on ${date}`).toHaveURL(
      (url) =>
        url.pathname.endsWith(`/reservation-unit/${reservation_unit.pk}`) && url.searchParams.get("date") === date
    );
  }

  /** Checks the reservation settings that the admin changed: the header and "Varauksen tiedot" of the unit's page */
  @step("app_user.User Checks The Changed Reservation Settings")
  async userChecksTheChangedReservationSettings() {
    await this.pages.reservationUnitPage.checkTheReservationSettings(
      CHANGED_SETTINGS_HEADER_DURATION,
      CHANGED_SETTINGS_RESERVATION_INFO
    );
  }

  /**
   * Checks on the unit's page, opened on the closed day, that the quick reservation and the calendar have no free times
   * on that day. "Näytä seuraava" takes the quick reservation to the open day, whose start times and durations follow
   * the changed settings.
   */
  @step("app_user.User Checks The Closed Day On The Unit Page")
  async userChecksTheClosedDayOnTheUnitPage(closed_day: string, open_day: string) {
    const quick_reservation = this.pages.quickReservation;
    await quick_reservation.checkTheDayHasNoFreeTimes(closed_day);
    await this.pages.reservationCalendar.checkTheDayIsClosedInTheCalendar(closed_day, open_day);
    await quick_reservation.clickMoreAvailableSlots();
    await quick_reservation.checkTheStartTimesAreEvery30Minutes(open_day);
    await quick_reservation.checkTheDurationOptions(CHANGED_SETTINGS_DURATIONS);
  }

  /**
   * Searches the new reservation unit from the day on, e.g. 8.12.2026, and checks its card. The card has the price on
   * that day, e.g. "Maksuton" or "20,00 €/tunti", and the day's first free time.
   */
  @step("app_user.User Checks The Price In The Search")
  async userChecksThePriceInTheSearch(reservation_unit: NewReservationUnit, day: string, price: string) {
    const search = this.pages.singlebooking;
    const infos = [NEW_RESERVATION_UNIT_TYPE, price, NEW_RESERVATION_UNIT_PERSONS, NEW_RESERVATION_UNIT_ACCESS_TYPE];
    await this.userNavigatesToSingleBookingPage();
    await search.clickAdvancedSearchIfSearchNotVisible();
    await search.searchUnitsByNameAndDates(reservation_unit.name, day, "", true);
    const first_free_time = `${day} ${NEW_RESERVATION_UNIT_OPENS}`;
    await search.checkTheSearchResult(reservation_unit.name, reservation_unit.location, infos, first_free_time);
  }

  /**
   * Checks the prices on the unit's page, which is open on a day: the header has the price of today, e.g. "Maksuton",
   * and a free time of the day has the day's price in the quick reservation and under the calendar, e.g.
   * "Hinta: 20,00 €".
   */
  @step("app_user.User Checks The Prices On The Unit Page")
  async userChecksThePricesOnTheUnitPage(header_price: string, price_with_text: string) {
    await this.pages.reservationUnitPage.checkThePriceInTheHeader(header_price);
    const quick_reservation = this.pages.quickReservation;
    await quick_reservation.selectTheFreeSlotFromQuickReservation();
    await quick_reservation.checkThePriceOfTheSelectedSlot(price_with_text);
    // The controls under the calendar have the selected time. They are closed when the page opens.
    await this.pages.reservationCalendar.userClickReservationCalendarToggleButton();
    await this.pages.reservationCalendar.checkThePriceInTheCalendarControls(price_with_text);
  }

  /**
   * Books a free time on the unit's page, which is open on a day, checks the price on the booking page, e.g.
   * "Hinta: 40,00 € (sis. alv 13,5 %) + materiaalimaksu", and cancels the booking. The unit's page shows the price
   * without its tax rate, the booking page with it.
   */
  @step("app_user.User Checks The Price On The Booking Page And Cancels")
  async userChecksThePriceOnTheBookingPageAndCancels(price_with_text: string) {
    const quick_reservation = this.pages.quickReservation;
    await quick_reservation.selectTheFreeSlotFromQuickReservation();
    await quick_reservation.userClicksSubmitButtonInQuickReservation();
    await quick_reservation.checkThePriceOfQuickReservation(price_with_text);
    await this.pages.reservationLownav.clickCancelButtonAndCheckTheBookingIsDeleted();
  }

  @step("app_user.Open Unit From Search Results")
  async openUnitFromSearchResults(nameoftheunit: string) {
    const url = this.page.url();
    const unit_page_open = url.includes("/reservation-unit/");
    if (unit_page_open) {
      return;
    }

    // The first result card with this name: a card's heading has only the unit's name
    await this.page
      .getByTestId("list-with-pagination__list--container")
      .getByRole("heading", { name: nameoftheunit, exact: true })
      .first()
      .click();
    // A function is checked at each navigation. A RegExp would be polled, every 500 ms after the first 0.3 s.
    await expect(this.page, "The unit's page opens").toHaveURL((url) => url.href.includes("/reservation-unit/"), {
      timeout: 8000,
    });
  }

  /**
   * Selects a free slot in quick reservation and returns the booking of that slot, with its info card and list time,
   * e.g. slot 12:15, info card time "To 12.11.2026 klo 12:15–13:15, 1 t" and
   * list time "To 12.11.2026 klo 12:15–13:15". The booking has no number yet.
   */
  @step("app_user.User Selects The Time With Quick Reservation")
  async userSelectsTheTimeWithQuickReservation() {
    await this.page.locator("#quick-reservation").waitFor({ state: "visible" });
    await this.pages.quickReservation.selectDuration(QUICK_RESERVATION_DURATION);

    // Checks that calendar opens and has all the buttons inside
    await this.pages.quickReservation.confirmsDatePickerOpensFromQuickReservation();

    // The date of the quick reservation, e.g. 12.11.2026
    const quick_reservation_current_date_value = await this.pages.quickReservation.getTheValueFromDateInput();

    // The time of the picked slot, e.g. 12:15
    const slot = await this.pages.quickReservation.selectTheFreeSlotFromQuickReservation();

    // The info card time and the list time of the slot, e.g. "To 12.11.2026 klo 12:15–13:15, 1 t" and
    // "To 12.11.2026 klo 12:15–13:15"
    const [formatted_date, formatted_date_minus_t] = await this.pages.dataModification.setInfoCardDurationTimeInfo(
      slot,
      quick_reservation_current_date_value
    );

    await log(formatted_date);
    await log(formatted_date_minus_t);
    return new Booking(slot, formatted_date, formatted_date_minus_t);
  }

  /**
   * Selects a free slot in quick reservation and submits it, and returns the booking of that slot.
   * The booking has no number yet. A later keyword reads it from the page.
   * A unit lock keeps parallel tests from picking overlapping slots.
   */
  @step("app_user.User Reserves A Free Quick Reservation Slot")
  async userReservesAFreeQuickReservationSlot() {
    const lock_name = await this.pages.quickReservation.getUnitLockName();
    // The unit page the slot is booked on: a submit that went through before a retry has left it
    const unit_page_url = this.page.url();
    await acquireLock(lock_name);
    try {
      return await retry(3, 2000, () => this.userSelectsAndSubmitsQuickReservationOnFreshPage(unit_page_url));
    } finally {
      await releaseLock(lock_name);
    }
  }

  @step("app_user.User Selects And Submits Quick Reservation On Fresh Page")
  async userSelectsAndSubmitsQuickReservationOnFreshPage(unit_page_url: string) {
    await this.pages.quickReservation.reloadReservationUnitPageAndWaitForReservations(unit_page_url);
    const booking = await this.userSelectsTheTimeWithQuickReservation();
    await this.pages.quickReservation.userClicksSubmitButtonInQuickReservation();
    return booking;
  }

  /**
   * Opens the current unit page on a date, e.g. 7.12.2026, with quick reservation's duration, and checks that quick
   * reservation shows the date. With a time, e.g. 10:00, quick reservation selects that time.
   */
  @step("app_user.User Opens The Unit Page On The Date")
  async userOpensTheUnitPageOnTheDate(date: string, time?: string) {
    const unit_page = new URL(this.page.url());
    // The parameters of a search result's link when the search has a date, a time and a duration
    unit_page.search = new URLSearchParams({
      date,
      duration: String(Number.parseInt(QUICK_RESERVATION_DURATION, 10)),
      ...(time === undefined ? {} : { time }),
    }).toString();
    await this.pages.quickReservation.openReservationUnitPageAndWaitForReservations(unit_page.href);
    await this.pages.quickReservation.checkTheDateOfQuickReservation(date);
  }

  /**
   * Selects the time in quick reservation on the current unit page and submits it, and returns the booking of that
   * time, e.g. slot 10:00 and info card time "Ma 7.12.2026 klo 10:00–11:00, 1 t". It opens the page on the date and
   * time, and checks that the time is selected. The booking has no number yet.
   */
  @step("app_user.User Reserves The Time With Quick Reservation")
  async userReservesTheTimeWithQuickReservation(date: string, time: string) {
    await this.userOpensTheUnitPageOnTheDate(date, time);
    await this.pages.quickReservation.checkTheSelectedSlot(time);
    const [formatted_date, formatted_date_minus_t] = await this.pages.dataModification.setInfoCardDurationTimeInfo(
      time,
      date
    );
    await this.pages.quickReservation.userClicksSubmitButtonInQuickReservation();
    return new Booking(time, formatted_date, formatted_date_minus_t);
  }

  @step("app_user.User Checks That Quick Reservation Does Not Have Reserved Time")
  async userChecksThatQuickReservationDoesNotHaveReservedTime(reservationtime: string) {
    await this.pages.quickReservation.verifyTimeSlotNotAvailable(reservationtime);
  }

  /**
   * Checks that the booked time shows as a reservation in the calendar. The weekday and the slot come from
   * data_modification.Convert Finnish Short Day To English and Compute Reservation Time Slot.
   */
  @step("app_user.User Checks That Reservation Calendar Does Not Have Reserved Time Slot Available")
  async userChecksThatReservationCalendarDoesNotHaveReservedTimeSlotAvailable(booking: Booking) {
    await this.pages.dataModification.convertFinnishShortDayToEnglish(booking.infoCardTime);

    await this.pages.dataModification.computeReservationTimeSlot(booking.slot, QUICK_RESERVATION_DURATION);

    await this.pages.customKeywords.verifyReservationSlotExists(this.state.calendarTimeslot, this.state.englishDay);
  }

  /** The reserver's contact info on the booking details page: the user's first and last name, email and phone */
  @step("app_user.User Fills The Reserver Contact Info")
  async userFillsTheReserverContactInfo() {
    await this.pages.reservationUnitReserverInfo.enterFirstName(this.testData.user.firstName);
    await this.pages.reservationUnitReserverInfo.enterLastName(this.testData.user.lastName);
    await this.pages.reservationUnitReserverInfo.enterEmail(this.testData.user.email);
    await this.pages.reservationUnitReserverInfo.enterPhoneNumber(this.testData.user.phone);
  }

  @step("app_user.User Fills The Reservation Info For Always Free Unit And Submits")
  async userFillsTheReservationInfoForAlwaysFreeUnitAndSubmits(booking: Booking) {
    // Checks that "jatka" button has been loaded
    await expect(this.continueButton, "The booking details page shows its continue button").toBeVisible();
    await this.pages.reservationUnitReserverInfo.checkApplicationCannotBeMadeWithoutInfo();
    await this.userFillsTheReserverContactInfo();
    await this.pages.quickReservation.checkTheQuickReservationTime(booking.infoCardTime);
    await this.pages.reservationLownav.clickSubmitButtonContinue();
  }

  @step("app_user.User Fills The Reservation Info For Unit With Payment And Submits")
  async userFillsTheReservationInfoForUnitWithPaymentAndSubmits(booking: Booking) {
    // Checks that "jatka" button has been loaded
    // Verify we are on the correct booking details page where user info can be given
    await expect(this.continueButton, "The booking details page shows its continue button").toBeVisible();
    await this.pages.reservationUnitBookingDetails.typeTheNameOfTheBooking(SINGLEBOOKING_NAME);
    await this.pages.reservationUnitBookingDetails.selectThePurposeOfTheBooking(PURPOSE_OF_THE_BOOKING);
    await this.pages.reservationUnitBookingDetails.selectTheNumberOfParticipants(SINGLEBOOKING_NUMBER_OF_PERSONS);
    await this.pages.reservationUnitBookingDetails.typeTheDescriptionOfTheBooking(SINGLEBOOKING_DESCRIPTION);
    await this.pages.reservationUnitReserverTypes.selectReserverType(RESERVATION_INDIVIDUAL);
    await this.userFillsTheReserverContactInfo();
    await this.pages.reservationUnitReserverInfo.selectHomeCity(HOME_CITY);
    await this.pages.quickReservation.checkTheQuickReservationTime(booking.infoCardTime);
    await this.pages.reservationLownav.clickSubmitButtonContinue();
  }

  @step("app_user.User Fills Subvented Booking Details As Individual And Submits")
  async userFillsSubventedBookingDetailsAsIndividualAndSubmits(booking: Booking, justification_for_not_paying: string) {
    // Checks that "jatka" button has been loaded
    await expect(this.continueButton, "The booking details page shows its continue button").toBeVisible();
    await this.pages.reservationUnitBookingDetails.typeTheNameOfTheBooking(SINGLEBOOKING_NAME);
    await this.pages.reservationUnitBookingDetails.selectThePurposeOfTheBooking(PURPOSE_OF_THE_BOOKING);
    await this.pages.reservationUnitBookingDetails.selectTheNumberOfParticipants(SINGLEBOOKING_NUMBER_OF_PERSONS);
    await this.pages.reservationUnitBookingDetails.clickAndSelectAgeGroupButton(AGEGROUP_OF_PERSONS);
    await this.pages.reservationUnitBookingDetails.typeTheDescriptionOfTheBooking(SINGLEBOOKING_DESCRIPTION);
    await this.pages.reservationUnitBookingDetails.clickToApplyForAFreeBooking();
    await this.pages.reservationUnitBookingDetails.typeJustificationForFreeOfCharge(justification_for_not_paying);
    await this.pages.reservationUnitReserverTypes.selectReserverType(RESERVATION_INDIVIDUAL);
    await this.userFillsTheReserverContactInfo();
    await this.pages.reservationUnitReserverInfo.selectHomeCity(HOME_CITY);
    await this.pages.quickReservation.checkTheQuickReservationTime(booking.infoCardTime);
    await this.pages.reservationLownav.clickSubmitButtonContinue();
  }

  @step("app_user.User Fills Noncancelable Booking Details As Individual And Submits")
  async userFillsNoncancelableBookingDetailsAsIndividualAndSubmits(booking: Booking) {
    // Checks that "jatka" button has been loaded
    await expect(this.continueButton, "The booking details page shows its continue button").toBeVisible();
    await this.pages.reservationUnitBookingDetails.selectTheNumberOfParticipants(SINGLEBOOKING_NUMBER_OF_PERSONS);
    await this.pages.reservationUnitBookingDetails.typeTheDescriptionOfTheBooking(SINGLEBOOKING_DESCRIPTION);
    await this.pages.reservationUnitReserverTypes.selectReserverType(RESERVATION_INDIVIDUAL);
    await this.userFillsTheReserverContactInfo();
    await this.pages.quickReservation.checkTheQuickReservationTime(booking.infoCardTime);
    await this.pages.reservationLownav.clickSubmitButtonContinue();
  }

  @step("app_user.User Fills Info For Unit That Is Always Handled As Individual And Submits")
  async userFillsInfoForUnitThatIsAlwaysHandledAsIndividualAndSubmits(booking: Booking) {
    // Checks that "jatka" button has been loaded
    await expect(this.continueButton, "The booking details page shows its continue button").toBeVisible();
    await this.pages.reservationUnitBookingDetails.typeTheNameOfTheBooking(SINGLEBOOKING_NAME);
    await this.pages.reservationUnitBookingDetails.selectThePurposeOfTheBooking(PURPOSE_OF_THE_BOOKING);
    await this.pages.reservationUnitBookingDetails.selectTheNumberOfParticipants(SINGLEBOOKING_NUMBER_OF_PERSONS);
    await this.pages.reservationUnitBookingDetails.typeTheDescriptionOfTheBooking(SINGLEBOOKING_DESCRIPTION);
    await this.pages.reservationUnitReserverTypes.selectReserverType(RESERVATION_INDIVIDUAL);
    await this.userFillsTheReserverContactInfo();
    await this.pages.quickReservation.checkTheQuickReservationTime(booking.infoCardTime);
    await this.pages.reservationLownav.clickSubmitButtonContinue();
  }

  @step("app_user.User Fills Info For Unit That Is Always Handled As Company And Submits")
  async userFillsInfoForUnitThatIsAlwaysHandledAsCompanyAndSubmits(booking: Booking) {
    // Checks that "jatka" button has been loaded
    await expect(this.continueButton, "The booking details page shows its continue button").toBeVisible();
    await this.pages.reservationUnitBookingDetails.typeTheNameOfTheBooking(SINGLEBOOKING_NAME);
    await this.pages.reservationUnitBookingDetails.selectThePurposeOfTheBooking(PURPOSE_OF_THE_BOOKING);
    await this.pages.reservationUnitBookingDetails.selectTheNumberOfParticipants(SINGLEBOOKING_NUMBER_OF_PERSONS);
    await this.pages.reservationUnitBookingDetails.typeTheDescriptionOfTheBooking(SINGLEBOOKING_DESCRIPTION);
    await this.pages.reservationUnitReserverTypes.selectReserverType(RESERVATION_BUSINESS);
    await this.pages.reservationUnitReserverInfo.enterOrganisationName(SINGLEBOOKING_COMPANY_NAME);
    await this.pages.reservationUnitReserverInfo.enterBusinessId(SINGLEBOOKING_COMPANY_BUSINESS_ID);
    await this.userFillsTheReserverContactInfo();
    await this.pages.reservationUnitReserverInfo.selectHomeCity(HOME_CITY);
    await this.pages.quickReservation.checkTheQuickReservationTime(booking.infoCardTime);
    await this.pages.reservationLownav.clickSubmitButtonContinue();
  }

  @step("app_user.User Fills Booking Details As Individual For Reservation With Access Code And Submits")
  async userFillsBookingDetailsAsIndividualForReservationWithAccessCodeAndSubmits(booking: Booking) {
    // Checks that "jatka" button has been loaded
    await expect(this.continueButton, "The booking details page shows its continue button").toBeVisible();
    await this.pages.reservationUnitBookingDetails.typeTheNameOfTheBooking(SINGLEBOOKING_NAME);
    await this.pages.reservationUnitBookingDetails.selectThePurposeOfTheBooking(PURPOSE_OF_THE_BOOKING);
    await this.pages.reservationUnitBookingDetails.selectTheNumberOfParticipants(SINGLEBOOKING_NUMBER_OF_PERSONS);
    await this.pages.reservationUnitBookingDetails.clickAndSelectAgeGroupButton(AGEGROUP_OF_PERSONS);
    await this.pages.reservationUnitBookingDetails.typeTheDescriptionOfTheBooking(SINGLEBOOKING_DESCRIPTION);
    await this.pages.reservationUnitReserverTypes.selectReserverType(RESERVATION_INDIVIDUAL);
    await this.userFillsTheReserverContactInfo();
    await this.pages.reservationUnitReserverInfo.selectHomeCity(HOME_CITY);
    await this.pages.quickReservation.checkTheQuickReservationTime(booking.infoCardTime);
    await this.pages.reservationLownav.clickSubmitButtonContinue();
  }

  @step("app_user.User Checks Unit That Is Always Handled Details Are Right Before Submit")
  async userChecksUnitThatIsAlwaysHandledDetailsAreRightBeforeSubmit() {
    await this.pages.reservationUnitReservationReceipt.checkSingleBookingInfo();
    await this.pages.reservationUnitReservationReceipt.checkReservationUserInfo();
    await this.pages.quickReservation.checkThePriceOfQuickReservation(SINGLEBOOKING_PAID_PRICE_VAT_INCL);
    await this.pages.reservationUnitReservationReceipt.clickTheCheckboxAcceptedTerms();
    await this.pages.reservationUnitReservationReceipt.clickTheCheckboxGenericTerms();
  }

  @step("app_user.User Checks Unit That Is Always Handled Details Are Right After Submit")
  async userChecksUnitThatIsAlwaysHandledDetailsAreRightAfterSubmit(booking: Booking) {
    await this.pages.quickReservation.checkTheQuickReservationTime(booking.infoCardTime);
    await this.pages.quickReservation.checkThePriceOfQuickReservation(
      SINGLEBOOKING_PAID_PRICE_NEEDS_TO_BE_HANDLED_VAT_INCL
    );
    booking.number = await this.pages.quickReservation.getBookingNumber();
    await this.pages.reservationUnitReservationReceipt.checkTheReservationStatusMessage(
      RESERVATION_STATUS_REQUIRESHANDLING_MSG_FI
    );
  }

  @step("app_user.User Checks The Free Single Booking Details Are Right")
  async userChecksTheFreeSingleBookingDetailsAreRight(booking: Booking) {
    await this.pages.reservationUnitReservationReceipt.checkFreeSingleBookingInfo();
    await this.pages.reservationUnitReservationReceipt.checkReservationUserInfo();
    await this.pages.quickReservation.checkThePriceOfQuickReservation(
      SINGLEBOOKING_PAID_PRICE_NEEDS_TO_BE_HANDLED_VAT_INCL
    );
    await this.pages.reservationUnitReservationReceipt.clickTheCheckboxAcceptedTerms();
    await this.pages.reservationUnitReservationReceipt.clickTheCheckboxGenericTerms();
    await this.pages.reservationLownav.clickSubmitButtonContinue();
    await this.pages.quickReservation.checkTheQuickReservationTime(booking.infoCardTime);
    await this.pages.quickReservation.checkThePriceOfQuickReservation(
      SINGLEBOOKING_PAID_PRICE_NEEDS_TO_BE_HANDLED_VAT_INCL
    );
    booking.number = await this.pages.quickReservation.getBookingNumber();
    await this.pages.reservationUnitReservationReceipt.checkTheReservationStatusMessage(
      RESERVATION_STATUS_REQUIRESHANDLING_MSG_FI
    );
  }

  @step("app_user.User Checks The Paid Reservation Info Is Right And Submits")
  async userChecksThePaidReservationInfoIsRightAndSubmits(booking: Booking) {
    await this.pages.reservationUnitReservationReceipt.checkReservationUserInfo();
    await this.pages.reservationUnitReservationReceipt.clickTheCheckboxAcceptedTerms();
    await this.pages.reservationUnitReservationReceipt.clickTheCheckboxGenericTerms();
    await this.pages.quickReservation.checkTheQuickReservationTime(booking.infoCardTime);
    await this.pages.reservationLownav.clickSubmitButtonContinue();
  }

  @step("app_user.User Checks The Subvented Reservation Info Is Right And Submits")
  async userChecksTheSubventedReservationInfoIsRightAndSubmits(booking: Booking) {
    await this.pages.reservationUnitReservationReceipt.checkReservationUserInfo();
    await this.pages.reservationUnitReservationReceipt.clickTheCheckboxAcceptedTerms();
    await this.pages.reservationUnitReservationReceipt.clickTheCheckboxGenericTerms();
    await this.pages.quickReservation.checkTheQuickReservationTime(booking.infoCardTime);
    await this.pages.quickReservation.checkThePriceOfQuickReservation(
      SINGLEBOOKING_SUBVENTED_PRICE_NEEDS_TO_BE_HANDLED_VAT_INCL
    );
    await this.pages.reservationLownav.clickSubmitButtonContinue();
  }

  @step("app_user.User Checks The Subvented Reservation Info Is Right After Submitting")
  async userChecksTheSubventedReservationInfoIsRightAfterSubmitting(booking: Booking) {
    await this.pages.quickReservation.checkTheQuickReservationTime(booking.infoCardTime);
    await this.pages.quickReservation.checkThePriceOfQuickReservation(
      SINGLEBOOKING_SUBVENTED_PRICE_NEEDS_TO_BE_HANDLED_VAT_INCL
    );
    booking.number = await this.pages.quickReservation.getBookingNumber();
  }

  @step("app_user.User Checks The Paid Reservation That Requires Handling Info Is Right And Submits")
  async userChecksThePaidReservationThatRequiresHandlingInfoIsRightAndSubmits(booking: Booking) {
    await this.pages.reservationUnitReservationReceipt.checkReservationUserInfo();
    await this.pages.reservationUnitReservationReceipt.clickTheCheckboxAcceptedTerms();
    await this.pages.reservationUnitReservationReceipt.clickTheCheckboxGenericTerms();
    await this.pages.quickReservation.checkTheQuickReservationTime(booking.infoCardTime);
    await this.pages.reservationLownav.clickSubmitButtonContinue();
    await this.pages.reservationUnitReservationReceipt.checkTheReservationStatusMessage(
      RESERVATION_STATUS_REQUIRESHANDLING_MSG_FI
    );
    booking.number = await this.pages.quickReservation.getBookingNumber();
  }

  @step("app_user.User Checks The Paid Reservation Info Is Right After Checkout")
  async userChecksThePaidReservationInfoIsRightAfterCheckout(booking: Booking) {
    await this.pages.quickReservation.checkTheQuickReservationTime(booking.infoCardTime);
    await this.pages.reservationUnitReservationReceipt.checkTheReservationStatusMessage(RESERVATION_STATUS_MSG_FI);
    await this.pages.quickReservation.checkThePriceOfQuickReservation(SINGLEBOOKING_PAID_PRICE_VAT_INCL);
    await this.pages.quickReservation.checkBookingNumber(booking.number);
  }

  @step("app_user.User Checks The Reservation Info Is Right Before Submit")
  async userChecksTheReservationInfoIsRightBeforeSubmit() {
    await this.pages.reservationUnitReservationReceipt.checkReservationUserInfo();
    await this.pages.reservationUnitReservationReceipt.clickTheCheckboxAcceptedTerms();
    await this.pages.reservationUnitReservationReceipt.clickTheCheckboxGenericTerms();
  }

  @step("app_user.User Checks The Reservation Info Is Right After Submit")
  async userChecksTheReservationInfoIsRightAfterSubmit(booking: Booking) {
    await this.pages.quickReservation.checkTheQuickReservationTime(booking.infoCardTime);
    await this.pages.reservationUnitReservationReceipt.checkTheReservationStatusMessage(RESERVATION_STATUS_MSG_FI);
    booking.number = await this.pages.quickReservation.getBookingNumber();
  }

  @step("app_user.User Checks The Reservation Info Is Right Before Submit With Access Code")
  async userChecksTheReservationInfoIsRightBeforeSubmitWithAccessCode() {
    await this.pages.reservationUnitReservationReceipt.checkReservationUserInfo();
    await this.pages.reservationUnitReservationReceipt.clickTheCheckboxAcceptedTerms();
    await this.pages.reservationUnitReservationReceipt.clickTheCheckboxGenericTerms();
  }

  @step("app_user.User Checks The Reservation Info Is Right After Submit With Access Code")
  async userChecksTheReservationInfoIsRightAfterSubmitWithAccessCode(booking: Booking) {
    await this.pages.quickReservation.checkTheQuickReservationTime(booking.infoCardTime);
    await this.pages.reservationUnitReservationReceipt.checkTheReservationStatusMessage(RESERVATION_STATUS_MSG_FI);
    booking.number = await this.pages.quickReservation.getBookingNumber();
    await this.pages.quickReservation.getAccessCode();
  }

  @step("app_user.User Checks The Noncancelable Reservation Info Is Right Before Submit")
  async userChecksTheNoncancelableReservationInfoIsRightBeforeSubmit() {
    await this.pages.reservationUnitReservationReceipt.checkReservationUserInfo();
    await this.pages.reservationUnitReservationReceipt.checkNoncancelableBookingInfo();
    await this.pages.reservationUnitReservationReceipt.clickTheCheckboxAcceptedTerms();
    await this.pages.reservationUnitReservationReceipt.clickTheCheckboxGenericTerms();
  }

  @step("app_user.User Checks The Noncancelable Reservation Info Is Right After Submit")
  async userChecksTheNoncancelableReservationInfoIsRightAfterSubmit(booking: Booking) {
    await this.pages.quickReservation.checkTheQuickReservationTime(booking.infoCardTime);
    await this.pages.reservationUnitReservationReceipt.checkTheReservationStatusMessage(RESERVATION_STATUS_MSG_FI);
    booking.number = await this.pages.quickReservation.getBookingNumber();
  }

  @step("app_user.User Checks The Modified Reservation Info Is Right And Clicks Continue")
  async userChecksTheModifiedReservationInfoIsRightAndClicksContinue(booking: Booking) {
    await this.pages.reservationUnitReservationReceipt.clickTheCheckboxAcceptedTerms();
    await this.pages.reservationUnitReservationReceipt.clickTheCheckboxGenericTerms();
    await this.pages.quickReservation.checkTheQuickReservationTime(booking.infoCardTime);
    // TODO: Separate the submit and the next page check into their own keywords
    await this.pages.reservationLownav.clickSubmitButtonContinue();
    // The edit page has the same time card, wait for the reservation page itself
    await this.page.getByTestId("reservation__content").waitFor({ state: "visible", timeout: 15_000 });

    await log("This check is done in reservations page", { level: "DEBUG" });
    await this.pages.quickReservation.checkTheQuickReservationTime(booking.infoCardTime);
  }

  @step("app_user.User Cancel Booking In Reservations And Checks It Got Cancelled")
  async userCancelBookingInReservationsAndChecksItGotCancelled(booking: Booking) {
    await this.pages.mybookings.userCancelBooking();
    await this.pages.mybookings.clickReasonForCancellation();
    await this.pages.mybookings.selectReasonForCancellation(REASON_FOR_CANCELLATION);
    await this.pages.mybookings.clickCancelButton();
    await this.pages.popups.checkAndCloseTheToast(MYBOOKINGS_STATUS_CANCELED);
    await this.pages.mybookings.checkReservationStatus(IN_RESERVATIONS_STATUS_CANCELED);
    await this.pages.quickReservation.checkBookingNumber(booking.number);
  }

  /**
   * Changes the time of the booking in My bookings and returns the booking after the change: the new slot and times,
   * and the same number.
   */
  @step("app_user.User Modifies Booking And Verifies The Changes")
  async userModifiesBookingAndVerifiesTheChanges(booking: Booking) {
    await this.pages.mybookings.userClickChangeTime();
    // This opens calendar controls
    await this.pages.reservationCalendar.userClickReservationCalendarToggleButton();

    await this.pages.reservationCalendar.selectDurationCalendar(QUICK_RESERVATION_DURATION);

    // Sets state.calendarControlTimeOfFreeSlot
    await this.pages.reservationCalendar.clickAndStoreFreeReservationTime();

    const date_value_from_calendar = await this.pages.reservationCalendar.getCurrentDateFromDatepicker();

    // Formats the new time and date, e.g. 11:45 and 12.11.2026, as a 1 h booking
    const [formatted_date, formatted_date_minus_t] = await this.pages.dataModification.setInfoCardDurationTimeInfo(
      this.state.calendarControlTimeOfFreeSlot,
      date_value_from_calendar
    );

    // The booking after the change, e.g. slot 11:45, times "To 12.11.2026 klo 11:45–12:45, 1 t" and
    // "To 12.11.2026 klo 11:45–12:45", and the number the booking had before, e.g. 59923
    const modified = new Booking(
      this.state.calendarControlTimeOfFreeSlot,
      formatted_date,
      formatted_date_minus_t,
      booking.number
    );

    // Log  ${returned_formatted_values}
    await log(modified.infoCardTime);
    await log(modified.listTime);

    await expect(this.continueButton, "The continue button is enabled: the reservation time has changed").toBeEnabled();
    await this.pages.reservationCalendar.clickContinueButton();
    return modified;
  }

  @step("app_user.User Checks Cancelled Booking Is Found")
  async userChecksCancelledBookingIsFound(unitname_mybookings: string, time_of_quick_reservation_minusT: string) {
    await log("This checks the canceled booking is not found in upcoming reservations", { level: "DEBUG" });

    if (this.isMobile) {
      // The phone's tab list scrolls sideways: its button brings the tabs after the first ones into view
      await this.pages.topnav.clickTablistScrollButtonToRightMobile();
    }

    await this.pages.mybookings.checkUnitnameAndReservationAreNotFound(
      unitname_mybookings,
      time_of_quick_reservation_minusT
    );

    await this.pages.mybookings.navigateToCancelledBookings();

    await this.pages.mybookings.checkUnitnameAndReservationTimeAndClickShow(
      unitname_mybookings,
      time_of_quick_reservation_minusT
    );
  }

  /** Goes to My bookings and opens the upcoming booking of the unit at that time */
  @step("app_user.User Opens The Booking In My Bookings")
  async userOpensTheBookingInMyBookings(unitname: string, reservationtime: string) {
    await this.pages.topnav.navigateToMyBookings();
    await this.userCanSeeUpcomingBookingInListAndClicksIt(unitname, reservationtime);
  }

  @step("app_user.User Can See Upcoming Booking In List And Clicks It")
  async userCanSeeUpcomingBookingInListAndClicksIt(unitname: string, reservationtime: string) {
    // The list is fetched once when the page opens, so open it again if the booking is not in it. A slow "Näytä" can
    // leave the browser on the reservation page, so the list page is opened rather than the current page reloaded.
    await this.pages.customKeywords.retryWithRecovery(
      () => this.pages.mybookings.checkUnitnameAndReservationTimeAndClickShow(unitname, reservationtime),
      async () => {
        await this.page.goto("/reservations");
      }
    );
  }

  @step("app_user.User Can See Upcoming Noncancelable Booking In List And Clicks It")
  async userCanSeeUpcomingNoncancelableBookingInListAndClicksIt(unitname: string, reservationtime: string) {
    await this.pages.mybookings.checkMyBookingsH1(MYBOOKINGS_FI);
    // Opens the list page again if the booking is not in it, see User Can See Upcoming Booking In List And Clicks It
    await this.pages.customKeywords.retryWithRecovery(
      () => this.pages.mybookings.checkUnitnameAndReservationTimeAndVerifyNoCancelButton(unitname, reservationtime),
      async () => {
        await this.page.goto("/reservations");
      }
    );
    await this.pages.mybookings.checkUnitnameAndReservationTimeAndClickShow(unitname, reservationtime);
  }

  @step("app_user.User Navigates To Unit From Bookings List")
  async userNavigatesToUnitFromBookingsList() {
    await this.pages.topnav.navigateToMyBookings();
  }

  // Reservations
  /** The booker's contact info on the reservation's page: the user's email, first and last name and phone */
  @step("app_user.User Checks The Booker Info")
  async userChecksTheBookerInfo() {
    await this.pages.mybookings.checkReservationBookerEmail(this.testData.user.email);
    await this.pages.mybookings.checkReservationBookerFirstName(this.testData.user.firstName);
    await this.pages.mybookings.checkReservationBookerLastName(this.testData.user.lastName);
    await this.pages.mybookings.checkReservationBookerPhone(this.testData.user.phone);
  }

  /** The company's info on the reservation's page: the booker type, the company's name and business ID, the home city */
  @step("app_user.User Checks The Booker Company Info")
  async userChecksTheBookerCompanyInfo() {
    await this.pages.mybookings.checkReservationBookerType(RESERVEE_TYPE_COMPANY_FI);
    await this.pages.mybookings.checkReservationBookerOrganisationName(SINGLEBOOKING_COMPANY_NAME);
    await this.pages.mybookings.checkReservationBookerBusinessId(SINGLEBOOKING_COMPANY_BUSINESS_ID);
    await this.pages.mybookings.checkReservationBookerHomeCity(HOME_CITY);
  }

  @step("app_user.User Checks The Paid Reservation Info Is Right In Reservations")
  async userChecksThePaidReservationInfoIsRightInReservations(
    booking: Booking,
    booking_status: string,
    payment_status: string,
    booking_price: string
  ) {
    await this.pages.quickReservation.checkTheQuickReservationTime(booking.infoCardTime);
    await this.pages.quickReservation.checkThePriceOfQuickReservation(booking_price);
    await this.pages.mybookings.checkReservationStatus(booking_status);
    await this.pages.mybookings.checkReservationsPaymentStatus(payment_status);
    await this.userChecksTheBookerInfo();
    await this.pages.mybookings.checkReservationDescription(SINGLEBOOKING_DESCRIPTION);
    await this.pages.mybookings.checkNumberOfParticipants(SINGLEBOOKING_NUMBER_OF_PERSONS);
    await this.pages.mybookings.checkReservationPurpose(PURPOSE_OF_THE_BOOKING);
    await this.pages.mybookings.checkReservationNumberFromH1Text(booking.number);
  }

  @step("app_user.User Checks Booking Info In Reservations With Number Of Participants And Description And Purpose")
  async userChecksBookingInfoInReservationsWithNumberOfParticipantsAndDescriptionAndPurpose(
    booking: Booking,
    booking_status: string,
    booking_price: string
  ) {
    await this.pages.quickReservation.checkTheQuickReservationTime(booking.infoCardTime);
    await this.pages.quickReservation.checkBookingNumber(booking.number);
    await this.pages.quickReservation.checkThePriceOfQuickReservation(booking_price);

    await this.pages.mybookings.checkReservationNumberFromH1Text(booking.number);
    await this.pages.mybookings.checkReservationStatus(booking_status);
    await this.userChecksTheBookerInfo();
    await this.pages.mybookings.checkReservationDescription(SINGLEBOOKING_DESCRIPTION);
    await this.pages.mybookings.checkNumberOfParticipants(SINGLEBOOKING_NUMBER_OF_PERSONS);
    await this.pages.mybookings.checkReservationPurpose(PURPOSE_OF_THE_BOOKING);
  }

  @step("app_user.User Checks Booking Info In Reservations")
  async userChecksBookingInfoInReservations(booking: Booking, booking_status: string, booking_price: string) {
    await this.page.getByTestId("reservation__reservation-info-card__content").waitFor({ state: "visible" });
    await this.pages.quickReservation.checkTheQuickReservationTime(booking.infoCardTime);
    await this.pages.quickReservation.checkBookingNumber(booking.number);
    await this.pages.quickReservation.checkThePriceOfQuickReservation(booking_price);

    await this.pages.mybookings.checkReservationNumberFromH1Text(booking.number);
    await this.pages.mybookings.checkReservationStatus(booking_status);
    await this.userChecksTheBookerInfo();
  }

  @step("app_user.User Checks Booking Info In Reservations With Access Code")
  async userChecksBookingInfoInReservationsWithAccessCode(
    booking: Booking,
    booking_status: string,
    booking_price: string,
    access_code: string
  ) {
    await this.pages.quickReservation.checkTheQuickReservationTime(booking.infoCardTime);
    await this.pages.quickReservation.checkBookingNumber(booking.number);
    await this.pages.quickReservation.checkThePriceOfQuickReservation(booking_price);

    await this.pages.mybookings.checkReservationNumberFromH1Text(booking.number);
    await this.pages.mybookings.checkReservationStatus(booking_status);
    await this.userChecksTheBookerInfo();
    await this.pages.mybookings.checkReservationAccessCode(access_code);
  }

  @step("app_user.User Checks Booking Info In Reservations With All Reservation Info")
  async userChecksBookingInfoInReservationsWithAllReservationInfo(
    booking: Booking,
    booking_status: string,
    booking_price: string
  ) {
    await this.pages.quickReservation.checkTheQuickReservationTime(booking.infoCardTime);
    await this.pages.quickReservation.checkBookingNumber(booking.number);
    await this.pages.quickReservation.checkThePriceOfQuickReservation(booking_price);

    await this.pages.mybookings.checkReservationNumberFromH1Text(booking.number);
    await this.pages.mybookings.checkReservationStatus(booking_status);
    await this.userChecksTheBookerInfo();
    await this.pages.mybookings.checkReservationDescription(SINGLEBOOKING_DESCRIPTION);
    await this.pages.mybookings.checkNumberOfParticipants(SINGLEBOOKING_NUMBER_OF_PERSONS);
    await this.pages.mybookings.checkReservationPurpose(PURPOSE_OF_THE_BOOKING);
    await this.pages.mybookings.checkReservationAgeGroup(AGEGROUP_OF_PERSONS);
  }

  @step("app_user.User Checks Booking Info In Reservations For Noncancelable Booking")
  async userChecksBookingInfoInReservationsForNoncancelableBooking(booking: Booking) {
    await this.pages.mybookings.checkReservationNumberFromH1Text(booking.number);
    await this.pages.mybookings.checkReservationStatus(MYBOOKINGS_STATUS_CONFIRMED);
    await this.userChecksTheBookerInfo();
    await this.pages.mybookings.checkReservationDescription(SINGLEBOOKING_DESCRIPTION);
    await this.pages.mybookings.checkNumberOfParticipants(SINGLEBOOKING_NUMBER_OF_PERSONS);
    await this.pages.mybookings.checkCancelButtonIsNotFoundInReservations();
    await this.pages.quickReservation.checkThePriceOfQuickReservation(SINGLEBOOKING_NO_PAYMENT);
  }

  @step("app_user.User Verifies Details Of Subvented Reservation After Admin Approval Without Payment")
  async userVerifiesDetailsOfSubventedReservationAfterAdminApprovalWithoutPayment(booking: Booking) {
    await log(
      "If the booking number comparison fails, verify that there are no duplicate times in the upcoming bookings list."
    );

    await this.pages.quickReservation.checkBookingNumber(booking.number);
    await this.pages.quickReservation.checkTheQuickReservationTime(this.state.adminModifiesTimeOfInfoCard);
    await this.pages.quickReservation.checkThePriceOfQuickReservation(SINGLEBOOKING_NO_PAYMENT);
    await this.pages.mybookings.checkReservationStatus(MYBOOKINGS_STATUS_CONFIRMED);
    await this.pages.mybookings.checkReservationNumberFromH1Text(booking.number);
    await this.pages.mybookings.checkReservationPurpose(PURPOSE_OF_THE_BOOKING);
    await this.pages.mybookings.checkNumberOfParticipants(SINGLEBOOKING_NUMBER_OF_PERSONS);
    await this.pages.mybookings.checkReservationAgeGroup(AGEGROUP_OF_PERSONS);
    await this.pages.mybookings.checkReservationDescription(SINGLEBOOKING_DESCRIPTION);
    await this.userChecksTheBookerInfo();
  }

  @step("app_user.User Checks The Rejected Reservation Info Is Right After Admin Handling")
  async userChecksTheRejectedReservationInfoIsRightAfterAdminHandling(booking: Booking) {
    await log(
      "If the booking number comparison fails, verify that there are no duplicate times in the upcoming bookings list."
    );

    await this.pages.quickReservation.checkBookingNumber(booking.number);
    await this.pages.quickReservation.checkTheQuickReservationTime(booking.infoCardTime);
    await this.pages.quickReservation.checkThePriceOfQuickReservation(ALWAYS_REQUESTED_UNIT_PAID_PRICE_VAT_INCL);
    await this.pages.mybookings.checkReservationStatus(MYBOOKINGS_STATUS_REJECTED);
    await this.pages.mybookings.checkReservationNumberFromH1Text(booking.number);
    await this.pages.mybookings.checkReservationPurpose(PURPOSE_OF_THE_BOOKING);
    await this.pages.mybookings.checkNumberOfParticipants(SINGLEBOOKING_NUMBER_OF_PERSONS);
    await this.pages.mybookings.checkReservationDescription(SINGLEBOOKING_DESCRIPTION);
    await this.userChecksTheBookerInfo();
  }

  // Calendar usage
  /**
   * This formats example like Ti 1.10.2024 klo 10:30–11:30
   * to DTSTART;TZID=Europe/Helsinki:20241001T103000, DTEND;TZID=Europe/Helsinki:20241001T113000
   */
  @step("app_user.User Saves File And Formats Booking Time To ICS")
  // oxlint-disable-next-line eslint/no-unused-vars -- the file is saved into the test's results folder
  async userSavesFileAndFormatsBookingTimeToIcs(booking: Booking, file_path: string) {
    await this.pages.customKeywords.convertBookingTimeToIcsFormat(booking.listTime);

    // Create a promise that waits for the download
    const download_promise = this.page.waitForEvent("download");

    // Saves the calendar file
    await this.page.getByTestId("reservation__button--calendar-link").click();

    // Wait for the file to be fully downloaded, and save it into the test's results folder
    const download = await download_promise;
    const saved_path = test.info().outputPath(download.suggestedFilename());
    // Fails if the download failed
    await download.saveAs(saved_path);

    // Retrieves text content from the downloaded file and saves it for the next keywords
    const ICS_TEXT = await readFile(saved_path, "utf8");
    this.state.icsTextFromFile = ICS_TEXT;

    // Extracts the DTSTART and DTEND timestamps from an ICS file's text
    // example --> DTSTART;TZID=Europe/Helsinki:20241003T083000 and DTEND;TZID=Europe/Helsinki:20241003T093000
    await this.pages.customKeywords.extractStartAndEndTimeFromIcsFile(this.state.icsTextFromFile);
    await log(ICS_TEXT, { level: "DEBUG" });
  }

  @step("app_user.User Checks That Calendar File Matches Booking Time")
  async userChecksThatCalendarFileMatchesBookingTime() {
    // Log for verification
    await log("Checking if ICS times match with booking times...", { level: "DEBUG" });
    await log(`ICS Start Time: ${this.state.formattedStartToIcs}`, { level: "DEBUG" });
    await log(`ICS End Time: ${this.state.formattedEndToIcs}`, { level: "DEBUG" });
    await log(`Extracted Start Time: ${this.state.startTimeFromIcs}`, { level: "DEBUG" });
    await log(`Extracted End Time: ${this.state.endTimeFromIcs}`, { level: "DEBUG" });

    // Comparisons
    // If the times don't match, check custom_keywords.Convert Booking Time To ICS Format
    // Assert Start Times
    expect(this.state.startTimeFromIcs, "The calendar file has the booking's start time").toBe(
      this.state.formattedStartToIcs
    );

    // Assert End Times
    expect(this.state.endTimeFromIcs, "The calendar file has the booking's end time").toBe(
      this.state.formattedEndToIcs
    );
  }

  // Recurring
  @step("app_user.User Fills In The Application Details For Recurring Application")
  async userFillsInTheApplicationDetailsForRecurringApplication() {
    await this.pages.recurringApplications.userSelectsTheDefaultTimePeriodForTheRecurringReservation();
    await this.pages.recurringApplications.userFillsTheRecurringReservationName(RECURRING_BOOKING_NAME);
    await this.pages.recurringApplications.userFillsTheNumberOfPeopleInTheRecurringReservation(
      RECURRING_BOOKING_SIZE_OF_GROUP
    );
    await this.pages.recurringApplications.userFillsTheAgeGroupInTheRecurringReservation(
      RECURRING_BOOKING_AGE_GROUP_TEXT
    );
    await this.pages.recurringApplications.userChoosesThePurposeOfTheRecurringReservation(
      RECURRING_BOOKING_PURPOSE_TEXT
    );
    await this.pages.recurringApplications.userSelectsTheMinimumLengthForTheRecurringReservation(
      RECURRING_BOOKING_MIN_LENGTH_TEXT
    );
    await this.pages.recurringApplications.userSelectsTheMaximumLengthForTheRecurringReservation(
      RECURRING_BOOKING_MAX_LENGTH_TEXT
    );
    await this.pages.recurringApplications.userSelectsTheAmountOfReservationsPerWeek(
      RECURRING_BOOKING_RESERVATION_PER_WEEK
    );
    await this.pages.recurringApplications.userClicksContinueButton();
  }

  /**
   * Page 2 in phases, one keyword each, that use the calendar, the form and the list of the selected times. The
   * application is sent with the times of `RECURRING_SENT_TIMES`. Times are written as in `recurring-times.ts`, e.g.
   * "To 19:00–21:00 E". A phase's `earlier_times` are the times it doesn't change. On a phone, a finger paints with a
   * long press and a drag, and taps take the place of the keyboard.
   */
  @step("app_user.User Selects Times For Recurring Application")
  async userSelectsTimesForRecurringApplication() {
    await this.pages.recurringApplicationsPage2.userSelectsTypeOfTheBookingRequest(
      RECURRING_BOOKING_TYPE_OF_BOOKING_REQUEST_PRIMARY
    );
    await this.pages.recurringApplicationsPage2.userClicksAvailableSeasonalBookingTimesFor(
      RECURRING_BOOKING_UNIT_NAME_KESKUSTA
    );
    await this.pages.recurringApplicationsPage2.userChecksContinueIsDisabled(
      RECURRING_BOOKING_NO_TIMES_TITLE,
      RECURRING_BOOKING_NO_TIMES_ERROR
    );
    await this.userCannotPaintClosedHours();
    await this.userPaintsAndErasesTimes();
    await this.userSplitsATime();
    await this.userRemovesTimesFromTheList();
    await this.userChecksTheTimeForm();
    await this.userChangesTheTypeOfTimes();
    await this.userChecksTooShortTimes();
    if (this.isMobile) {
      await this.userPaintsWithTouch();
    } else {
      await this.userPaintsWithTheKeyboard();
    }
    await this.userJoinsTouchingTimes();
    await this.pages.recurringApplicationsPage2.userClicksContinueButton();
  }

  /** Closed hours can't be painted. A drag past the closing time paints only the open part, which enables Continue */
  @step("app_user.User Cannot Paint Closed Hours")
  async userCannotPaintClosedHours() {
    await this.pages.recurringApplicationsPage2.userDragsOverTheTimes(...RECURRING_THU_07_09_CLOSED);
    await this.pages.recurringApplicationsPage2.userChecksTheTimesAreClosed(...RECURRING_THU_07_09_CLOSED);
    await this.pages.recurringApplicationsPage2.userChecksTheSelectedTimes();
    await this.pages.recurringApplicationsPage2.userDragsOverTheTimes(...RECURRING_THU_21_23_CLOSED);
    await this.pages.recurringApplicationsPage2.userChecksTheTimesAreClosed(...RECURRING_THU_21_23_CLOSED);
    await this.pages.recurringApplicationsPage2.userChecksTheSelectedTimes();
    await this.pages.recurringApplicationsPage2.userDragsOverTheTimes(...RECURRING_THU_20_22_PAST_CLOSING);
    await this.pages.recurringApplicationsPage2.userChecksThePaintedTimes(
      ...RECURRING_THU_20_21,
      RECURRING_BOOKING_PRIMARY_TIME
    );
    await this.pages.recurringApplicationsPage2.userChecksTheSelectedTimes("To 20:00–21:00 E");
    await this.pages.recurringApplicationsPage2.userChecksContinueIsEnabled();
    await this.pages.recurringApplicationsPage2.userRemovesTheSelectedTime("To 20:00–21:00 E");
    await this.pages.recurringApplicationsPage2.userChecksTheSelectedTimes();
    await this.pages.recurringApplicationsPage2.userChecksContinueIsDisabled(
      RECURRING_BOOKING_NO_TIMES_TITLE,
      RECURRING_BOOKING_NO_TIMES_ERROR
    );
  }

  /** A drag over free cells paints them, and a drag over a time of the selected type erases it */
  @step("app_user.User Paints And Erases Times")
  async userPaintsAndErasesTimes() {
    await this.pages.recurringApplicationsPage2.userSelectsTheTimesForRecurringApplication(
      ...RECURRING_THU_19_21_PRIMARY
    );
    await this.pages.recurringApplicationsPage2.userChecksTheSelectedTimes("To 19:00–21:00 E");
    await this.pages.recurringApplicationsPage2.userClicksAvailableSeasonalBookingTimesFor(
      RECURRING_BOOKING_UNIT_NAME_MALMI
    );
    await this.pages.recurringApplicationsPage2.userSelectsTypeOfTheBookingRequest(
      RECURRING_BOOKING_TYPE_OF_BOOKING_REQUEST_SECONDARY
    );
    await this.pages.recurringApplicationsPage2.userSelectsTheTimesForRecurringApplication(
      ...RECURRING_THU_09_11_SECONDARY
    );
    await this.pages.recurringApplicationsPage2.userChecksTheSelectedTimes("To 09:00–11:00 V", "To 19:00–21:00 E");
    await this.pages.recurringApplicationsPage2.userDragsOverTheTimes(...RECURRING_THU_09_11_SECONDARY);
    await this.pages.recurringApplicationsPage2.userChecksTheTimesAreFree(...RECURRING_THU_09_11_SECONDARY);
    await this.pages.recurringApplicationsPage2.userChecksTheSelectedTimes("To 19:00–21:00 E");
    await this.pages.recurringApplicationsPage2.userSelectsTypeOfTheBookingRequest(
      RECURRING_BOOKING_TYPE_OF_BOOKING_REQUEST_PRIMARY
    );
    await this.pages.recurringApplicationsPage2.userDragsOverTheTimes(...RECURRING_THU_19_21_PRIMARY);
    await this.pages.recurringApplicationsPage2.userChecksTheTimesAreFree(...RECURRING_THU_19_21_PRIMARY);
    await this.pages.recurringApplicationsPage2.userChecksTheSelectedTimes();
    await this.pages.recurringApplicationsPage2.userChecksContinueIsDisabled(
      RECURRING_BOOKING_NO_TIMES_TITLE,
      RECURRING_BOOKING_NO_TIMES_ERROR
    );
    await this.pages.recurringApplicationsPage2.userFollowsTheErrorSummaryLink(RECURRING_BOOKING_NO_TIMES_TITLE);
    await this.pages.recurringApplicationsPage2.userSelectsTheTimesForRecurringApplication(
      ...RECURRING_THU_19_21_PRIMARY
    );
    await this.pages.recurringApplicationsPage2.userSelectsTypeOfTheBookingRequest(
      RECURRING_BOOKING_TYPE_OF_BOOKING_REQUEST_SECONDARY
    );
    await this.pages.recurringApplicationsPage2.userSelectsTheTimesForRecurringApplication(
      ...RECURRING_THU_09_11_SECONDARY
    );
    await this.pages.recurringApplicationsPage2.userChecksTheSelectedTimes("To 09:00–11:00 V", "To 19:00–21:00 E");
    await this.pages.recurringApplicationsPage2.userChecksContinueIsEnabled();
  }

  /** Erasing the middle of a time splits it in two */
  @step("app_user.User Splits A Time")
  async userSplitsATime() {
    const earlier_times = ["To 09:00–11:00 V", "To 19:00–21:00 E"];
    await this.pages.recurringApplicationsPage2.userSelectsTypeOfTheBookingRequest(
      RECURRING_BOOKING_TYPE_OF_BOOKING_REQUEST_PRIMARY
    );
    await this.pages.recurringApplicationsPage2.userSelectsTheTimesForRecurringApplication(...RECURRING_TUE_11_14);
    await this.pages.recurringApplicationsPage2.userChecksTheSelectedTimes("Ti 11:00–14:00 E", ...earlier_times);
    await this.pages.recurringApplicationsPage2.userDragsOverTheTimes(...RECURRING_TUE_12_1230);
    await this.pages.recurringApplicationsPage2.userChecksTheTimesAreFree(...RECURRING_TUE_12_1230);
    await this.pages.recurringApplicationsPage2.userChecksThePaintedTimes(
      ...RECURRING_TUE_11_12,
      RECURRING_BOOKING_PRIMARY_TIME
    );
    await this.pages.recurringApplicationsPage2.userChecksThePaintedTimes(
      ...RECURRING_TUE_1230_14,
      RECURRING_BOOKING_PRIMARY_TIME
    );
    await this.pages.recurringApplicationsPage2.userChecksTheSelectedTimes(
      "Ti 11:00–12:00 E",
      "Ti 12:30–14:00 E",
      ...earlier_times
    );
  }

  /** The × buttons in the list of the selected times remove whole times */
  @step("app_user.User Removes Times From The List")
  async userRemovesTimesFromTheList() {
    const earlier_times = ["To 09:00–11:00 V", "To 19:00–21:00 E"];
    await this.pages.recurringApplicationsPage2.userRemovesTheSelectedTime("Ti 11:00–12:00 E");
    await this.pages.recurringApplicationsPage2.userRemovesTheSelectedTime("Ti 12:30–14:00 E");
    await this.pages.recurringApplicationsPage2.userChecksTheTimesAreFree(...RECURRING_TUE_11_12);
    await this.pages.recurringApplicationsPage2.userChecksTheTimesAreFree(...RECURRING_TUE_1230_14);
    await this.pages.recurringApplicationsPage2.userChecksTheSelectedTimes(...earlier_times);
  }

  /**
   * The form offers only times inside the opening hours of the application's units, 09:00–21:00 every day in the test
   * data. It adds times with the selected type.
   */
  @step("app_user.User Checks The Time Form")
  async userChecksTheTimeForm() {
    const earlier_times = ["To 09:00–11:00 V", "To 19:00–21:00 E"];
    await this.pages.recurringApplicationsPage2.userChecksTheFormPicks(...RECURRING_MON_09_10);
    await this.pages.recurringApplicationsPage2.userChecksTheFormDays();
    await this.pages.recurringApplicationsPage2.userChecksTheFormStartTimes(...RECURRING_THU_STARTS);
    await this.pages.recurringApplicationsPage2.userChecksTheFormEndTimes(...RECURRING_THU_19_ENDS);
    // An end the start can't reach moves an hour after the start, or to the last end if an hour doesn't fit.
    // From 19:00 these are 20:00 and 21:00, so the check tells the two apart.
    await this.pages.recurringApplicationsPage2.userChecksTheFormPicks(...RECURRING_THU_19_20);
    await this.pages.recurringApplicationsPage2.userSelectsTypeOfTheBookingRequest(
      RECURRING_BOOKING_TYPE_OF_BOOKING_REQUEST_PRIMARY
    );
    await this.pages.recurringApplicationsPage2.userAddsTheTimesWithTheForm(...RECURRING_WED_10_12);
    await this.pages.recurringApplicationsPage2.userChecksTheFormAnnouncesTheAddedTime(...RECURRING_WED_10_12);
    await this.pages.recurringApplicationsPage2.userChecksThePaintedTimes(
      ...RECURRING_WED_10_12,
      RECURRING_BOOKING_PRIMARY_TIME
    );
    await this.pages.recurringApplicationsPage2.userChecksTheSelectedTimes("Ke 10:00–12:00 E", ...earlier_times);
    await this.pages.recurringApplicationsPage2.userSelectsTypeOfTheBookingRequest(
      RECURRING_BOOKING_TYPE_OF_BOOKING_REQUEST_SECONDARY
    );
    await this.pages.recurringApplicationsPage2.userAddsTheTimesWithTheForm(...RECURRING_FRI_15_17);
    await this.pages.recurringApplicationsPage2.userChecksTheFormAnnouncesTheAddedTime(...RECURRING_FRI_15_17);
    await this.pages.recurringApplicationsPage2.userChecksThePaintedTimes(
      ...RECURRING_FRI_15_17,
      RECURRING_BOOKING_SECONDARY_TIME
    );
    await this.pages.recurringApplicationsPage2.userChecksTheSelectedTimes(
      "Ke 10:00–12:00 E",
      "Pe 15:00–17:00 V",
      ...earlier_times
    );
  }

  /** A drag over a time of the other type gives it the selected type */
  @step("app_user.User Changes The Type Of Times")
  async userChangesTheTypeOfTimes() {
    const earlier_times = ["To 09:00–11:00 V", "To 19:00–21:00 E"];
    await this.pages.recurringApplicationsPage2.userSelectsTypeOfTheBookingRequest(
      RECURRING_BOOKING_TYPE_OF_BOOKING_REQUEST_SECONDARY
    );
    await this.pages.recurringApplicationsPage2.userDragsOverTheTimes(...RECURRING_WED_10_12);
    await this.pages.recurringApplicationsPage2.userChecksThePaintedTimes(
      ...RECURRING_WED_10_12,
      RECURRING_BOOKING_SECONDARY_TIME
    );
    await this.pages.recurringApplicationsPage2.userChecksTheSelectedTimes(
      "Ke 10:00–12:00 V",
      "Pe 15:00–17:00 V",
      ...earlier_times
    );
    await this.pages.recurringApplicationsPage2.userSelectsTypeOfTheBookingRequest(
      RECURRING_BOOKING_TYPE_OF_BOOKING_REQUEST_PRIMARY
    );
    await this.pages.recurringApplicationsPage2.userDragsOverTheTimes(...RECURRING_FRI_15_17);
    await this.pages.recurringApplicationsPage2.userChecksThePaintedTimes(
      ...RECURRING_FRI_15_17,
      RECURRING_BOOKING_PRIMARY_TIME
    );
    // The calendar names a time by its own type, not by the selected one
    await this.pages.recurringApplicationsPage2.userChecksThePaintedTimes(
      ...RECURRING_WED_10_12,
      RECURRING_BOOKING_SECONDARY_TIME
    );
    await this.pages.recurringApplicationsPage2.userChecksTheSelectedTimes(
      "Ke 10:00–12:00 V",
      "Pe 15:00–17:00 E",
      ...earlier_times
    );
  }

  /**
   * A time shorter than the minimum length disables Continue. A short Vaihtoehtoinen time counts together with the
   * times it touches, so next to a long enough time it is valid.
   */
  @step("app_user.User Checks Too Short Times")
  async userChecksTooShortTimes() {
    const earlier_times = ["Ke 10:00–12:00 V", "To 09:00–11:00 V", "To 19:00–21:00 E", "Pe 15:00–17:00 E"];
    await this.pages.recurringApplicationsPage2.userSelectsTypeOfTheBookingRequest(
      RECURRING_BOOKING_TYPE_OF_BOOKING_REQUEST_PRIMARY
    );
    await this.pages.recurringApplicationsPage2.userAddsTheTimesWithTheForm(...RECURRING_THU_13_1315);
    await this.pages.recurringApplicationsPage2.userChecksThePaintedTimes(
      ...RECURRING_THU_13_1315,
      RECURRING_BOOKING_PRIMARY_TIME,
      RECURRING_BOOKING_TOO_SHORT_15_MIN
    );
    await this.pages.recurringApplicationsPage2.userChecksTheSelectedTimes(
      "To 13:00–13:15 E (liian lyhyt)",
      ...earlier_times
    );
    await this.pages.recurringApplicationsPage2.userChecksContinueIsDisabled(
      RECURRING_BOOKING_TOO_SHORT_TITLE,
      RECURRING_BOOKING_TOO_SHORT_TIMES,
      "To 13:00–13:15 E"
    );
    await this.pages.recurringApplicationsPage2.userRemovesTheSelectedTime("To 13:00–13:15 E");
    await this.pages.recurringApplicationsPage2.userChecksTheSelectedTimes(...earlier_times);
    await this.pages.recurringApplicationsPage2.userChecksContinueIsEnabled();
    await this.pages.recurringApplicationsPage2.userSelectsTypeOfTheBookingRequest(
      RECURRING_BOOKING_TYPE_OF_BOOKING_REQUEST_SECONDARY
    );
    // 18:45–19:00 touches 19:00–21:00, so it counts together with it and is valid
    await this.pages.recurringApplicationsPage2.userAddsTheTimesWithTheForm(...RECURRING_THU_1845_19);
    await this.pages.recurringApplicationsPage2.userChecksThePaintedTimes(
      ...RECURRING_THU_1845_19,
      RECURRING_BOOKING_SECONDARY_TIME
    );
    await this.pages.recurringApplicationsPage2.userChecksTheSelectedTimes("To 18:45–19:00 V", ...earlier_times);
  }

  /** Shift+↓ paints a time with the keyboard, and Space erases and paints one cell */
  @step("app_user.User Paints With The Keyboard")
  async userPaintsWithTheKeyboard() {
    const earlier_times = [
      "Ke 10:00–12:00 V",
      "To 09:00–11:00 V",
      "To 18:45–19:00 V",
      "To 19:00–21:00 E",
      "Pe 15:00–17:00 E",
    ];
    await this.pages.recurringApplicationsPage2.userSelectsTypeOfTheBookingRequest(
      RECURRING_BOOKING_TYPE_OF_BOOKING_REQUEST_PRIMARY
    );
    await this.pages.recurringApplicationsPage2.userSelectsTheTimesWithTheKeyboard(...RECURRING_MON_10_12);
    await this.pages.recurringApplicationsPage2.userChecksThePaintedTimes(
      ...RECURRING_MON_10_12,
      RECURRING_BOOKING_PRIMARY_TIME
    );
    await this.pages.recurringApplicationsPage2.userChecksTheSelectedTimes("Ma 10:00–12:00 E", ...earlier_times);
    await this.pages.recurringApplicationsPage2.userTogglesTheTimeWithTheKeyboard(...RECURRING_MON_10);
    await this.pages.recurringApplicationsPage2.userChecksThePaintedTimes(
      ...RECURRING_MON_1015_12,
      RECURRING_BOOKING_PRIMARY_TIME
    );
    await this.pages.recurringApplicationsPage2.userChecksTheSelectedTimes("Ma 10:15–12:00 E", ...earlier_times);
    await this.pages.recurringApplicationsPage2.userTogglesTheTimeWithTheKeyboard(...RECURRING_MON_10);
    await this.pages.recurringApplicationsPage2.userChecksThePaintedTimes(
      ...RECURRING_MON_10_12,
      RECURRING_BOOKING_PRIMARY_TIME
    );
    await this.pages.recurringApplicationsPage2.userChecksTheSelectedTimes("Ma 10:00–12:00 E", ...earlier_times);
  }

  /** On a phone, a long press and a drag paint a time, and a tap erases and paints one cell */
  @step("app_user.User Paints With Touch")
  async userPaintsWithTouch() {
    const earlier_times = [
      "Ke 10:00–12:00 V",
      "To 09:00–11:00 V",
      "To 18:45–19:00 V",
      "To 19:00–21:00 E",
      "Pe 15:00–17:00 E",
    ];
    await this.pages.recurringApplicationsPage2.userSelectsTypeOfTheBookingRequest(
      RECURRING_BOOKING_TYPE_OF_BOOKING_REQUEST_PRIMARY
    );
    await this.pages.recurringApplicationsPage2.userSelectsTheTimesForRecurringApplication(...RECURRING_MON_10_12);
    await this.pages.recurringApplicationsPage2.userChecksThePaintedTimes(
      ...RECURRING_MON_10_12,
      RECURRING_BOOKING_PRIMARY_TIME
    );
    await this.pages.recurringApplicationsPage2.userChecksTheSelectedTimes("Ma 10:00–12:00 E", ...earlier_times);
    await this.pages.recurringApplicationsPage2.userTogglesTheTimeWithATap(...RECURRING_MON_10);
    await this.pages.recurringApplicationsPage2.userChecksThePaintedTimes(
      ...RECURRING_MON_1015_12,
      RECURRING_BOOKING_PRIMARY_TIME
    );
    await this.pages.recurringApplicationsPage2.userChecksTheSelectedTimes("Ma 10:15–12:00 E", ...earlier_times);
    await this.pages.recurringApplicationsPage2.userTogglesTheTimeWithATap(...RECURRING_MON_10);
    await this.pages.recurringApplicationsPage2.userChecksThePaintedTimes(
      ...RECURRING_MON_10_12,
      RECURRING_BOOKING_PRIMARY_TIME
    );
    await this.pages.recurringApplicationsPage2.userChecksTheSelectedTimes("Ma 10:00–12:00 E", ...earlier_times);
  }

  /** Touching times of the same type join into one, and times of different types stay apart */
  @step("app_user.User Joins Touching Times")
  async userJoinsTouchingTimes() {
    const earlier_times = [
      "Ke 10:00–12:00 V",
      "To 09:00–11:00 V",
      "To 18:45–19:00 V",
      "To 19:00–21:00 E",
      "Pe 15:00–17:00 E",
    ];
    await this.pages.recurringApplicationsPage2.userSelectsTypeOfTheBookingRequest(
      RECURRING_BOOKING_TYPE_OF_BOOKING_REQUEST_PRIMARY
    );
    await this.pages.recurringApplicationsPage2.userDragsOverTheTimes(...RECURRING_MON_12_13);
    await this.pages.recurringApplicationsPage2.userChecksThePaintedTimes(
      ...RECURRING_MON_10_13,
      RECURRING_BOOKING_PRIMARY_TIME
    );
    await this.pages.recurringApplicationsPage2.userChecksTheSelectedTimes("Ma 10:00–13:00 E", ...earlier_times);
    await this.pages.recurringApplicationsPage2.userSelectsTypeOfTheBookingRequest(
      RECURRING_BOOKING_TYPE_OF_BOOKING_REQUEST_SECONDARY
    );
    await this.pages.recurringApplicationsPage2.userSelectsTheTimesForRecurringApplication(...RECURRING_MON_13_14);
    await this.pages.recurringApplicationsPage2.userChecksThePaintedTimes(
      ...RECURRING_MON_10_13,
      RECURRING_BOOKING_PRIMARY_TIME
    );
    await this.pages.recurringApplicationsPage2.userChecksThePaintedTimes(
      ...RECURRING_MON_13_14,
      RECURRING_BOOKING_SECONDARY_TIME
    );
    await this.pages.recurringApplicationsPage2.userChecksTheSelectedTimes(...RECURRING_SENT_TIMES);
  }

  @step("app_user.User Fills In The Application User Info Details")
  async userFillsInTheApplicationUserInfoDetails() {
    await this.pages.recurringApplicationsPage3.userSelectsWhoIsTheApplicationCreatedFor("INDIVIDUAL");
    await this.pages.recurringApplicationsPage3.userTypesFirstName(RECURRING_BOOKING_FIRST_NAME);
    await this.pages.recurringApplicationsPage3.userTypesLastName(RECURRING_BOOKING_LAST_NAME);
    await this.pages.recurringApplicationsPage3.userTypesStreetAddress(RECURRING_BOOKING_STREET_ADDRESS);
    await this.pages.recurringApplicationsPage3.userTypesPostCode(RECURRING_BOOKING_POST_CODE);
    await this.pages.recurringApplicationsPage3.userTypesCity(RECURRING_BOOKING_CITY);
    await this.pages.recurringApplicationsPage3.userTypesPhoneNumber(RECURRING_BOOKING_PHONE_NUMBER);
    await this.pages.recurringApplicationsPage3.userTypesEmail(RECURRING_BOOKING_EMAIL);
    await this.pages.recurringApplicationsPage3.userTypesAdditionalInformation(RECURRING_BOOKING_ADDITIONAL_INFO);
    await this.pages.recurringApplicationsPage2.userClicksContinueButton();
  }

  /** The preview page shows the times the application is sent with */
  @step("app_user.User Checks The Times In The Preview")
  async userChecksTheTimesInThePreview() {
    await this.pages.recurringApplicationsPagePreview.userChecksTheTimes(...RECURRING_SENT_TIMES);
  }

  @step("app_user.User Accepts Terms Of Use And Clicks Submit")
  async userAcceptsTermsOfUseAndClicksSubmit() {
    await this.pages.recurringApplicationsPagePreview.userClicksTheAcceptTermsOfUseCheckbox();
    await this.pages.recurringApplicationsPagePreview.userClicksTheSpecificTermsOfUseCheckbox();
    await this.pages.recurringApplicationsPagePreview.userClicksTheSubmitButton();
  }

  @step("app_user.User Checks The Sent Page")
  async userChecksTheSentPage() {
    await this.pages.recurringApplicationsPageSent.userChecksH1OfTheSentPage();
  }

  /**
   * Cancels the last sent application of the robot round (its card's heading is the round's name), so applications
   * don't pile up.
   */
  @step("app_user.User Checks The Recurring Reservation Is Sent State And Cancels It")
  async userChecksTheRecurringReservationIsSentStateAndCancelsIt() {
    // In the received applications ("Vastaanotettu", the group's heading), the last card of the round that is sent
    // ("Lähetetty", its status tag)
    const application_card = this.page
      .getByTestId("applications__group--wrapper")
      .filter({ has: this.page.getByRole("heading", { level: 2, name: "Vastaanotettu", exact: true }) })
      .locator(".card--default")
      .filter({ has: this.page.getByRole("heading", { name: "Kausivaraus (AUTOMAATIO TESTI ÄLÄ POISTA)" }) })
      .filter({ has: this.page.getByTestId("card__tags").filter({ hasText: "Lähetetty" }) })
      .last();
    await application_card.getByRole("button", { name: "Peru", exact: true }).click();

    // The click waits until the modal's animation has ended
    await this.page.locator("#application-card-modal").getByRole("button", { name: "Kyllä", exact: true }).click();
    // The app saves the cancellation and then fetches the list again, without the application. A reload before the
    // save ends can stop it.
    await expect(application_card, "The cancelled application is gone from the list").toBeHidden();
  }

  /**
   * Cancels the applications that an earlier attempt of the test left, like a draft whose send failed, because the test
   * checks at the end that the user has no applications. Does nothing when there are none.
   */
  @step("app_user.User Cancels Leftover Applications")
  async userCancelsLeftoverApplications() {
    await this.pages.topnav.navigateToMyApplications();
    const cancel_buttons = this.page
      .getByTestId("applications__group--wrapper")
      .getByRole("button", { name: "Peru", exact: true, disabled: false });
    // The list of applications, or the empty state
    await expect(
      cancel_buttons
        .first()
        .or(this.page.locator("#main").getByText(EMPTY_STATE_MESSAGE_RECURRING_APPLICATIONS, { exact: true })),
      "The applications page shows applications to cancel or its empty state"
    ).toBeVisible();
    for (let left = await cancel_buttons.count(); left > 0; left = await cancel_buttons.count()) {
      await log(`Cancelling a leftover application, ${left} left`);
      await cancel_buttons.first().click();
      // The click waits until the modal's animation has ended
      await this.page.locator("#application-card-modal").getByRole("button", { name: "Kyllä", exact: true }).click();
      // The list is fetched again after the cancellation
      await expect(cancel_buttons).toHaveCount(left - 1);
    }
  }

  /** Checks that the user has no applications left: the list shows its empty state. */
  @step("app_user.User Verifies The Recurring Reservation Is Cancelled")
  async userVerifiesTheRecurringReservationIsCancelled() {
    // The empty state is a span with only the message
    await expect(
      this.page.locator("#main").getByText(EMPTY_STATE_MESSAGE_RECURRING_APPLICATIONS, { exact: true }),
      "The applications page shows its empty state: no applications are left"
    ).toBeVisible();
  }

  // Seasonal reservations
  /** Cancels the reservation from its row on the application's page, which shows again after the cancel, with a toast */
  @step("app_user.User Cancels The Seasonal Reservation")
  async userCancelsTheSeasonalReservation(section: HandledRoundSection, reservation: SeasonalReservation) {
    await this.pages.applicationView.userOpensTheCancelPageOfTheReservation(section, reservation);
    await this.pages.mybookings.clickReasonForCancellation();
    await this.pages.mybookings.selectReasonForCancellation(REASON_FOR_CANCELLATION);
    await this.pages.mybookings.clickCancelButton();
    await this.pages.popups.checkAndCloseTheToast(APPLICATION_TOAST_CANCELLED);
  }

  /** Cancels all the section's reservations from the application's page, which shows again after it, with a toast */
  @step("app_user.User Cancels All The Seasonal Reservations")
  async userCancelsAllTheSeasonalReservations(section: HandledRoundSection, reservation_count: number) {
    await this.pages.applicationView.userOpensTheCancelPageOfAllTheReservations(section, reservation_count);
    // The link loads the page in full, and the page's select ignores clicks until its scripts run
    await this.pages.customKeywords.openSelectList("#reservation-cancel__reason-main-button");
    await this.pages.mybookings.selectReasonForCancellation(REASON_FOR_CANCELLATION);
    await this.pages.applicationView.userAcceptsTheCancelOfAllTheReservations();
    await this.pages.popups.checkAndCloseTheToast(
      `${APPLICATION_TOAST_CANCELLED_ALL_START} ${reservation_count} ${APPLICATION_RESERVATION_COUNT}.`
    );
  }

  // Misc
  @step("app_user.User Checks That Reservation Unit Picture Is Loaded")
  async userChecksThatReservationUnitPictureIsLoaded(unit_name: string) {
    // Target the image by its alt text - this is the most reliable selector
    const image = this.page.locator(`img[alt*="${unit_name}"]`).first();

    // Wait for the image element to be attached
    await expect(image, `The unit page has a picture of ${unit_name}`).toBeAttached({ timeout: 5000 });

    // Verify the src attribute is present
    await expect(image, "The picture has a source").toHaveAttribute("src", /.+/);

    // Verify the image has actually loaded (not broken): complete is true, naturalWidth > 0 and naturalHeight > 0.
    // Waits for the image to load
    await expect
      .poll(
        () =>
          image.evaluate((element) => {
            const img = element as HTMLImageElement;
            return img.complete && img.naturalWidth > 0 && img.naturalHeight > 0;
          }),
        { message: "The picture has loaded, with a width and a height" }
      )
      .toBe(true);

    // Get and log the image dimensions for debugging
    const { width, height } = await image.evaluate((element) => ({
      width: (element as HTMLImageElement).naturalWidth,
      height: (element as HTMLImageElement).naturalHeight,
    }));
    await log(`Image loaded successfully with dimensions: ${width}x${height}`, { level: "DEBUG" });
  }
}
