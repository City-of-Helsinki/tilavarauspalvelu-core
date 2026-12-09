/**
 * Desktop tests where a customer books and an admin handles the booking, and where an admin creates and changes a
 * reservation unit that the customer finds.
 */
import type { Booking } from "./booking";
import { test } from "./fixtures";
import type { NewReservationUnit } from "./reservation-unit";
import {
  ALWAYS_REQUESTED_UNIT_PAID_PRICE_VAT_INCL,
  ALWAYS_REQUESTED_UNIT_PRICE_IN_MAIL,
  CHANGED_FUTURE_PRICE_OF_A_FREE_TIME,
  CHANGED_FUTURE_PRICE_SEARCH_CARD,
  CHANGED_FUTURE_PRICE_VAT_INCL,
  COMPANY_GREETING_IN_MAIL,
  DENIED_REASON_IN_MAIL,
  DENIED_SUBJECT_IN_MAIL,
  FUTURE_PRICE_OF_A_FREE_TIME,
  FUTURE_PRICE_SEARCH_CARD,
  JUSTIFICATION_FOR_SUBVENTION,
  MYBOOKINGS_STATUS_CONFIRMED,
  MYBOOKINGS_STATUS_PAID_CONFIRMED,
  MYBOOKINGS_STATUS_PROCESSED,
  MYBOOKINGS_STATUS_REFUNDED,
  MYBOOKINGS_STATUS_REJECTED,
  NEW_RESERVATION_UNIT_PRICING,
  PAY_LINK_TEXT_IN_MAIL,
  PAYMENT_DUE_DATE_IN_MAIL,
  REQUIRES_HANDLING_SUBJECT_IN_MAIL,
  REQUIRES_HANDLING_TEXT_IN_MAIL,
  REQUIRES_PAYMENT_SUBJECT_IN_MAIL,
  SINGLEBOOKING_COMPANY_NAME,
  SINGLEBOOKING_NO_PAYMENT,
  SINGLEBOOKING_PAID_PRICE_NEEDS_TO_BE_HANDLED_VAT_INCL,
  SINGLEBOOKING_SUBVENTED_PRICE_NEEDS_TO_BE_HANDLED_VAT_INCL,
} from "./Resources/texts_FI";
import { NEW_RESERVATION_UNIT_SPACE, UNIT_LOCATION, URL_TEST } from "./Resources/variables";

test.describe(
  "Tests users with admin desktop",
  {
    tag: ["@combined-suite"],
    annotation: [
      { type: "Documentation", description: "Desktop browser tests" },
      {
        type: "Suite Setup",
        description: "Run Only Once    create_data.Create Robot Test Data (the create_data setup project)",
      },
    ],
  },
  () => {
    test.beforeEach(async ({ appCommon }) => {
      await appCommon.userOpensBrowserToLandingPage();
    });

    test(
      "User creates and Admin accepts single booking that requires handling",
      { tag: ["@combined-test-data-set-0", "@accept-booking"] },
      async ({
        adminNavigationMenu,
        adminReservations,
        appAdmin,
        appCommon,
        appUser,
        dataModification,
        session,
        state,
        testData,
      }) => {
        await appCommon.userLogsInWithSuomiFi();

        let booking: Booking;
        await test.step("User creates subvented reservation", async () => {
          await appUser.userFindsTheUnit(testData.units.alwaysPaidUnitSubvented);
          booking = await appUser.userReservesAFreeQuickReservationSlot();
          await appUser.userFillsSubventedBookingDetailsAsIndividualAndSubmits(booking, JUSTIFICATION_FOR_SUBVENTION);
          await appUser.userChecksTheSubventedReservationInfoIsRightAndSubmits(booking);
          await appUser.userChecksTheSubventedReservationInfoIsRightAfterSubmitting(booking);
          await appUser.userOpensTheBookingInMyBookings(
            testData.units.alwaysPaidUnitSubventedWithLocation,
            booking.listTime
          );
          await appUser.userChecksBookingInfoInReservationsWithAllReservationInfo(
            booking,
            MYBOOKINGS_STATUS_PROCESSED,
            SINGLEBOOKING_SUBVENTED_PRICE_NEEDS_TO_BE_HANDLED_VAT_INCL
          );
        });

        await test.step("Formats info of subvented reservation to admin side", async () => {
          await dataModification.formatsReservationNumberAndNameForAdminSide(booking.number);
          await dataModification.formatsTaglineForAdminSide(
            booking.infoCardTime,
            testData.units.alwaysPaidUnitSubventedWithLocation
          );
        });

        await test.step("Admin logs in and approves reservation", async () => {
          await appCommon.adminOpensOwnBrowserToLandingPage();
          await appCommon.adminLogsInWithSuomiFi();
          await adminNavigationMenu.adminNavigatesToRequestedReservations();
          await adminReservations.adminSearchesReservationWithIdNumberAndClicksItFromName(
            booking.number,
            testData.user.fullName
          );
          await appAdmin.adminChecksTheInfoAndSetsReservationFreeAndApprovesIt();
          await appAdmin.adminEditsReservationTime();
        });

        await test.step("User verifies approved reservation", async () => {
          await session.switchTo(state.pageUserSide);
          // A full page load, so the lists are fetched again
          await appCommon.userGoesToLandingPage();
          await appUser.userOpensTheBookingInMyBookings(
            testData.units.alwaysPaidUnitSubventedWithLocation,
            state.adminModifiesTimeOfInfoCardMinusT
          );
          await appUser.userVerifiesDetailsOfSubventedReservationAfterAdminApprovalWithoutPayment(booking);
        });
      }
    );

    test(
      "User books as a company, Admin declines and approves it, User pays it, and Admin denies it with a refund",
      { tag: ["@combined-test-data-set-1", "@decline-booking"] },
      async ({
        adminNavigationMenu,
        adminReservations,
        appAdmin,
        appCommon,
        appUser,
        dataModification,
        mail,
        mybookings,
        reservationLownav,
        session,
        state,
        testData,
      }) => {
        await appCommon.userLogsInWithSuomiFi();

        // A booking that begins within 2 hours of its approval is paid on site, so the booking is for next week
        const bookingDay = await dataModification.getDateOfNextWeek("Wednesday");

        let booking: Booking;
        await test.step("User creates reservation that requires handling as a company", async () => {
          await appUser.userFindsTheUnit(testData.units.unitRequiresAlwaysHandling);
          await appUser.userOpensTheUnitPageOnTheDate(bookingDay);
          booking = await appUser.userReservesAFreeQuickReservationSlot();
          await appUser.userFillsInfoForUnitThatIsAlwaysHandledAsCompanyAndSubmits(booking);
          await appUser.userChecksUnitThatIsAlwaysHandledDetailsAreRightBeforeSubmit();
          await reservationLownav.clickSubmitButtonContinue();
          await appUser.userChecksUnitThatIsAlwaysHandledDetailsAreRightAfterSubmit(booking);
          await appUser.userOpensTheBookingInMyBookings(
            testData.units.unitRequiresAlwaysHandlingWithLocation,
            booking.listTime
          );
          await appUser.userChecksBookingInfoInReservationsWithNumberOfParticipantsAndDescriptionAndPurpose(
            booking,
            MYBOOKINGS_STATUS_PROCESSED,
            SINGLEBOOKING_PAID_PRICE_NEEDS_TO_BE_HANDLED_VAT_INCL
          );
        });

        await test.step("Formats info of reservation to admin side", async () => {
          await dataModification.formatsReservationNumberAndNameForAdminSide(booking.number);
          await dataModification.formatsTaglineForAdminSide(
            booking.infoCardTime,
            testData.units.unitRequiresAlwaysHandlingWithLocation
          );
        });

        await test.step("Admin logs in and rejects reservation", async () => {
          await appCommon.adminOpensOwnBrowserToLandingPage();
          await appCommon.adminLogsInWithSuomiFi();
          await adminNavigationMenu.adminNavigatesToRequestedReservations();
          // The list names a company's booking by the company
          await adminReservations.adminSearchesReservationWithIdNumberAndClicksItFromName(
            booking.number,
            SINGLEBOOKING_COMPANY_NAME
          );
          await appAdmin.adminChecksTheInfoAndCancelsReservation();
        });

        await test.step("User verifies rejected reservation", async () => {
          await session.switchTo(state.pageUserSide);
          // A full page load, so the lists are fetched again
          await appCommon.userGoesToLandingPage();
          await appUser.userOpensTheBookingInMyBookings(
            testData.units.unitRequiresAlwaysHandlingWithLocation,
            booking.listTime
          );
          await appUser.userChecksTheRejectedReservationInfoIsRightAfterAdminHandling(booking);
        });

        await test.step("Admin returns reservation to handling and approves it", async () => {
          await session.switchTo(state.pageAdminSide);
          await appAdmin.adminReturnsReservationToHandlingStateFromRejectedState();
          await appAdmin.adminApprovesReservationWithItsPrice();
        });

        await test.step("User pays approved reservation", async () => {
          await session.switchTo(state.pageUserSide);
          // A full page load, so the lists are fetched again
          await appCommon.userGoesToLandingPage();
          await appUser.userOpensTheBookingInMyBookings(
            testData.units.unitRequiresAlwaysHandlingWithLocation,
            booking.listTime
          );
          await appUser.userPaysTheApprovedReservation(booking);
        });

        await test.step("User verifies paid reservation and company info", async () => {
          await appUser.userChecksThePaidReservationInfoIsRightInReservations(
            booking,
            MYBOOKINGS_STATUS_CONFIRMED,
            MYBOOKINGS_STATUS_PAID_CONFIRMED,
            ALWAYS_REQUESTED_UNIT_PAID_PRICE_VAT_INCL
          );
          await appUser.userChecksTheBookerCompanyInfo();
        });

        await test.step("Admin verifies paid reservation and company info", async () => {
          await session.switchTo(state.pageAdminSide);
          // The admin's page was loaded before the payment
          await appCommon.reloadPage();
          await appAdmin.adminChecksThePaidCompanyReservation();
        });

        await test.step("Admin denies paid reservation with a refund", async () => {
          await appAdmin.adminDeniesPaidReservationWithRefund();
        });

        await test.step("User verifies refunded reservation", async () => {
          await session.switchTo(state.pageUserSide);
          // A full page load, so the lists are fetched again
          await appCommon.userGoesToLandingPage();
          await appUser.userOpensTheBookingInMyBookings(
            testData.units.unitRequiresAlwaysHandlingWithLocation,
            booking.listTime
          );
          await mybookings.waitForPaymentStatus(MYBOOKINGS_STATUS_REFUNDED);
          await appUser.userChecksThePaidReservationInfoIsRightInReservations(
            booking,
            MYBOOKINGS_STATUS_REJECTED,
            MYBOOKINGS_STATUS_REFUNDED,
            ALWAYS_REQUESTED_UNIT_PAID_PRICE_VAT_INCL
          );
        });

        await test.step("Admin verifies refunded reservation", async () => {
          await session.switchTo(state.pageAdminSide);
          // The admin's page was loaded before the refund
          await appCommon.reloadPage();
          await appAdmin.adminChecksTheRefundedReservation();
        });

        await test.step("User checks the booking's emails", async () => {
          await mail.formatReservationTimeForEmailTextsAndReceipts(booking.listTime);
          // Varaamo emails the booker when a booking is sent for handling, denied, returned to handling and approved,
          // but not when it is paid or refunded
          await mail.verifyReservationEmailsInOrder(
            booking.number,
            [COMPANY_GREETING_IN_MAIL, testData.units.unitRequiresAlwaysHandling],
            [
              {
                subject: REQUIRES_HANDLING_SUBJECT_IN_MAIL,
                texts: [REQUIRES_HANDLING_TEXT_IN_MAIL, ALWAYS_REQUESTED_UNIT_PRICE_IN_MAIL],
              },
              { subject: DENIED_SUBJECT_IN_MAIL, texts: [DENIED_REASON_IN_MAIL] },
              {
                subject: REQUIRES_HANDLING_SUBJECT_IN_MAIL,
                texts: [REQUIRES_HANDLING_TEXT_IN_MAIL, ALWAYS_REQUESTED_UNIT_PRICE_IN_MAIL],
              },
              {
                subject: REQUIRES_PAYMENT_SUBJECT_IN_MAIL,
                texts: [
                  PAYMENT_DUE_DATE_IN_MAIL,
                  `${PAY_LINK_TEXT_IN_MAIL} ${URL_TEST}reservations/${booking.number}`,
                  ALWAYS_REQUESTED_UNIT_PRICE_IN_MAIL,
                ],
              },
              { subject: DENIED_SUBJECT_IN_MAIL, texts: [DENIED_REASON_IN_MAIL] },
            ]
          );
        });
      }
    );

    test(
      "User can make reservation with access code and admin changes the code",
      { tag: ["@combined-test-data-set-2", "@access-code"] },
      async ({
        adminNavigationMenu,
        adminReservations,
        appAdmin,
        appCommon,
        appUser,
        reservationLownav,
        session,
        state,
        testData,
      }) => {
        await appCommon.userLogsInWithSuomiFi();

        let booking: Booking;
        await test.step("User creates reservation", async () => {
          await appUser.userFindsTheUnit(testData.units.unitWithAccessCode);
          booking = await appUser.userReservesAFreeQuickReservationSlot();
          await appUser.userFillsBookingDetailsAsIndividualForReservationWithAccessCodeAndSubmits(booking);
          await appUser.userChecksTheReservationInfoIsRightBeforeSubmitWithAccessCode();
          await reservationLownav.clickSubmitButtonContinue();
          await appUser.userChecksTheReservationInfoIsRightAfterSubmitWithAccessCode(booking);
        });

        await test.step("Admin logs in and changes access code", async () => {
          await appCommon.adminOpensOwnBrowserToLandingPage();
          await appCommon.adminLogsInWithSuomiFi();
          await adminNavigationMenu.adminNavigatesToRequestedReservations();
          await adminReservations.adminSearchesReservationWithIdNumberAndClicksItFromName(
            booking.number,
            testData.user.fullName
          );
        });

        await test.step("Changing access code", async () => {
          await appAdmin.adminOpensAccessCodeModal();
          await appAdmin.adminChecksAccessCodeMatches(state.accessCode);
          await appAdmin.adminChangesAccessCode();
          await appAdmin.adminChecksAccessCodeDoesNotMatch(state.accessCode);
          await appAdmin.adminSavesAccessCode();
        });

        await test.step("User checks access code was changed", async () => {
          await session.switchTo(state.pageUserSide);
          // A full page load, so the lists are fetched again
          await appCommon.userGoesToLandingPage();
          await appUser.userOpensTheBookingInMyBookings(
            testData.units.unitWithAccessCodeWithLocation,
            booking.listTime
          );
          await appUser.userChecksBookingInfoInReservationsWithAccessCode(
            booking,
            MYBOOKINGS_STATUS_CONFIRMED,
            SINGLEBOOKING_NO_PAYMENT,
            state.accessCodeAdminside
          );
        });
      }
    );

    test(
      "Admin creates reservation unit with opening hours and User finds it",
      { tag: ["@combined-test-data-set-3", "@new-reservation-unit-with-opening-hours"] },
      async ({ appAdmin, appCommon, appUser, session, state }) => {
        let reservationUnit: NewReservationUnit;
        await test.step("Admin logs in and creates reservation unit with opening hours", async () => {
          await appCommon.adminOpensOwnBrowserToLandingPage();
          await appCommon.adminLogsInWithSuomiFi();
          reservationUnit = await appAdmin.adminCreatesReservationUnitWithOpeningHours(
            UNIT_LOCATION,
            NEW_RESERVATION_UNIT_SPACE
          );
        });

        await test.step("User finds reservation unit with free times", async () => {
          await session.switchTo(state.pageUserSide);
          // The search shows only the units that have free times
          await appUser.userFindsTheUnit(reservationUnit.name);
          await appUser.userChecksTheNewReservationUnit(reservationUnit);
        });
      }
    );

    test(
      "Admin closes a day and changes reservation settings and User sees them",
      { tag: ["@combined-test-data-set-4", "@closed-day-and-reservation-settings"] },
      async ({ appAdmin, appCommon, appUser, dataModification, session, state }) => {
        // The closed day, and the first open day after it
        const closedDay = await dataModification.getDateOfNextWeek("Wednesday");
        const openDay = await dataModification.getDateOfNextWeek("Thursday");

        let reservationUnit: NewReservationUnit;
        await test.step("Admin logs in and creates reservation unit with opening hours and a closed day", async () => {
          await appCommon.adminOpensOwnBrowserToLandingPage();
          await appCommon.adminLogsInWithSuomiFi();
          reservationUnit = await appAdmin.adminCreatesReservationUnitWithOpeningHours(
            UNIT_LOCATION,
            NEW_RESERVATION_UNIT_SPACE,
            closedDay
          );
        });

        await test.step("Admin changes reservation settings", async () => {
          await appAdmin.adminChangesReservationSettingsAndPublishes();
        });

        await test.step("User sees the closed day in the search", async () => {
          await session.switchTo(state.pageUserSide);
          await appUser.userChecksTheClosedDayInTheSearch(reservationUnit, closedDay, openDay);
          await appUser.userOpensTheUnitFromTheSearchCard(reservationUnit, closedDay);
        });

        await test.step("User sees the changed settings and the closed day on the unit's page", async () => {
          await appUser.userChecksTheNewReservationUnit(reservationUnit);
          await appUser.userChecksTheChangedReservationSettings();
          await appUser.userChecksTheClosedDayOnTheUnitPage(closedDay, openDay);
        });
      }
    );

    test(
      "Admin adds and changes a future price and User sees them",
      { tag: ["@combined-test-data-set-5", "@reservation-unit-future-price"] },
      async ({ appAdmin, appCommon, appUser, dataModification, session, state }) => {
        // The day when the new price begins, and the day before it
        const changeDay = await dataModification.getDateOfNextWeek("Wednesday");
        const dayBeforeChange = await dataModification.getDateOfNextWeek("Tuesday");

        let reservationUnit: NewReservationUnit;
        await test.step("Admin logs in and creates reservation unit with opening hours", async () => {
          await appCommon.adminOpensOwnBrowserToLandingPage();
          await appCommon.adminLogsInWithSuomiFi();
          reservationUnit = await appAdmin.adminCreatesReservationUnitWithOpeningHours(
            UNIT_LOCATION,
            NEW_RESERVATION_UNIT_SPACE
          );
        });

        await test.step("Admin adds a price that begins next week", async () => {
          await appAdmin.adminAddsAFuturePriceAndPublishes(changeDay);
        });

        await test.step("User sees the free price on the day before the change", async () => {
          await session.switchTo(state.pageUserSide);
          await appUser.userChecksThePriceInTheSearch(reservationUnit, dayBeforeChange, NEW_RESERVATION_UNIT_PRICING);
          await appUser.userOpensTheUnitFromTheSearchCard(reservationUnit, dayBeforeChange);
          await appUser.userChecksThePricesOnTheUnitPage(NEW_RESERVATION_UNIT_PRICING, SINGLEBOOKING_NO_PAYMENT);
        });

        await test.step("User sees the new price from the day of the change", async () => {
          await appUser.userChecksThePriceInTheSearch(reservationUnit, changeDay, FUTURE_PRICE_SEARCH_CARD);
          await appUser.userOpensTheUnitFromTheSearchCard(reservationUnit, changeDay);
          // The header has the price of today, which is free
          await appUser.userChecksThePricesOnTheUnitPage(NEW_RESERVATION_UNIT_PRICING, FUTURE_PRICE_OF_A_FREE_TIME);
        });

        await test.step("Admin changes the price that begins next week", async () => {
          await session.switchTo(state.pageAdminSide);
          await appAdmin.adminChangesTheFuturePriceAndPublishes(changeDay);
        });

        await test.step("User sees the changed price with the material fee from the day of the change", async () => {
          await session.switchTo(state.pageUserSide);
          await appUser.userChecksThePriceInTheSearch(reservationUnit, changeDay, CHANGED_FUTURE_PRICE_SEARCH_CARD);
          await appUser.userOpensTheUnitFromTheSearchCard(reservationUnit, changeDay);
          await appUser.userChecksThePricesOnTheUnitPage(
            NEW_RESERVATION_UNIT_PRICING,
            CHANGED_FUTURE_PRICE_OF_A_FREE_TIME
          );
        });

        await test.step("User logs in and sees the changed price with its tax rate on the booking page", async () => {
          // The login returns to the page that it starts from, and it checks the landing page
          await appCommon.userGoesToLandingPage();
          await appCommon.userLogsInWithSuomiFi();
          await appUser.userChecksThePriceInTheSearch(reservationUnit, changeDay, CHANGED_FUTURE_PRICE_SEARCH_CARD);
          await appUser.userOpensTheUnitFromTheSearchCard(reservationUnit, changeDay);
          await appUser.userChecksThePriceOnTheBookingPageAndCancels(CHANGED_FUTURE_PRICE_VAT_INCL);
        });
      }
    );
  }
);
