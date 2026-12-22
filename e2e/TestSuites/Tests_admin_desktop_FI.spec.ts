/** Desktop browser tests for Admin functionality */
import { test } from "./fixtures";
import {
  ADMIN_ROLE_ADMIN,
  ADMIN_ROLE_HANDLER,
  ADMIN_ROLE_NOTIFICATION_MANAGER,
  ADMIN_ROLE_RESERVER,
  ADMIN_ROLE_VIEWER,
  HANDLED_ROUND,
  HANDLED_ROUND_SECTION_WITH_REJECTED_DATE,
  PAID_ROUNDS_IN_ALLOCATION,
  UNIT_LOCATION,
  URL_ADMIN,
  URL_DJANGO_ADMIN,
} from "./Resources/variables";

test.describe(
  "Tests admin desktop FI",
  {
    annotation: [
      { type: "Documentation", description: "Desktop browser tests for Admin functionality" },
      {
        type: "Suite Setup",
        description: "Run Only Once    create_data.Create Robot Test Data (the create_data setup project)",
      },
    ],
  },
  () => {
    test.beforeEach(async ({ appCommon }) => {
      await appCommon.adminOpensDesktopBrowserToLandingPage();
    });

    test(
      "Admin logs in with suomi_fi",
      { tag: ["@admin-test-data-set-0", "@admin-suite", "@smoke"] },
      async ({ appCommon }) => {
        await appCommon.adminLogsInWithSuomiFi();
        await appCommon.adminLogsOut();
      }
    );

    test(
      "Admin verifies all reservation types and verifies no unavailable reservations exist",
      { tag: ["@admin-test-data-set-1", "@admin-suite"] },
      async ({ appAdmin, appCommon, testData }) => {
        await appCommon.adminLogsInWithSuomiFi();
        await appAdmin.adminNavigatesToOwnUnitsAndSelectsUnitGroup(UNIT_LOCATION);
        await appAdmin.adminOpensMakeReservationModalAndSelectsUnit(testData.units.unavailableUnit);

        await appAdmin.adminMakesReservationForBehalfAndClicksSubmit();
        await appAdmin.adminOpensMakeReservationModalAndSelectsUnit(testData.units.unavailableUnit);
        await appAdmin.adminAttemptsToMakeAnUnavailableReservationAndClicksCancel();
        await appAdmin.adminOpensMakeReservationModalAndSelectsUnit(testData.units.unavailableUnit);
        await appAdmin.adminMakesReservationForClosedAndClicksSubmit();
        await appAdmin.adminOpensMakeReservationModalAndSelectsUnit(testData.units.unavailableUnit);
        await appAdmin.adminAttemptsToMakeAnUnavailableReservationAndClicksCancel();
        await appAdmin.adminOpensMakeReservationModalAndSelectsUnit(testData.units.unavailableUnit);
        await appAdmin.adminMakesReservationForStaffAndClicksSubmit();
        await appAdmin.adminOpensMakeReservationModalAndSelectsUnit(testData.units.unavailableUnit);
        await appAdmin.adminAttemptsToMakeAnUnavailableReservationAndClicksCancel();
      }
    );

    test(
      "Admin checks permissions",
      { tag: ["@admin-test-data-set-2", "@admin-suite", "@general-permissions-test"] },
      async ({ adminReservations, appAdmin, appCommon, djangoAdmin, login, session, state, testData }) => {
        await appCommon.openDjangoAdminInFirefoxAndAppAdminInChromium(URL_DJANGO_ADMIN, URL_ADMIN);
        // Now in Chromium, so switch to Firefox for Django admin operations
        await session.switchTo(state.browserAdminSide);

        await login.loginDjangoAdmin(testData.djangoAdmin.djangoUsername);

        await test.step("Django admin changes permissions for admin user to notification manager", async () => {
          await djangoAdmin.adminNavigatesToGeneralRolePage();
          await djangoAdmin.adminSearchesTheUserByEmail(testData.permissionTarget.email);
          await djangoAdmin.adminClicksFirstUser();
          await djangoAdmin.adminChangesPermissions(ADMIN_ROLE_NOTIFICATION_MANAGER);
          await djangoAdmin.adminSavesChanges();

          // Switch to Chromium browser for app admin checks
          await session.switchTo(state.browserUserSide);
        });

        await test.step("Checking permissions", async () => {
          await appCommon.permissionTargetAdminLogsInWithSuomiFi();
          await appAdmin.adminChecksTopNavigationForNotificationManager();

          await session.switchTo(state.browserAdminSide);
        });

        await test.step("Django admin changes permissions to viewer", async () => {
          await djangoAdmin.adminSearchesTheUserByEmail(testData.permissionTarget.email);
          await djangoAdmin.adminClicksFirstUser();
          await djangoAdmin.adminChangesPermissions(ADMIN_ROLE_VIEWER);
          await djangoAdmin.adminSavesChanges();
          await session.switchTo(state.browserUserSide);
          await appCommon.reloadPage();
        });

        await test.step("Checking permissions", async () => {
          await appAdmin.adminChecksTopNavigationForViewer();
          await appAdmin.adminNavigatesToOwnUnitsAndSelectsUnitGroup(UNIT_LOCATION);
          await appAdmin.adminChecksThatReservationCannotBeMade();

          await session.switchTo(state.browserAdminSide);
        });

        await test.step("Django admin changes permissions to reserver", async () => {
          await djangoAdmin.adminSearchesTheUserByEmail(testData.permissionTarget.email);
          await djangoAdmin.adminClicksFirstUser();
          await djangoAdmin.adminChangesPermissions(ADMIN_ROLE_RESERVER);
          await djangoAdmin.adminSavesChanges();

          await session.switchTo(state.browserUserSide);
          await appCommon.reloadPage();
        });

        await test.step("Checking permissions", async () => {
          await appAdmin.adminChecksTopNavigationForReserver();
          await appAdmin.adminClicksMakeReservationAndChecksDialogOpens();
          await adminReservations.adminClosesDialogModal();

          await session.switchTo(state.browserAdminSide);
        });

        await test.step("Django admin changes permissions to handler", async () => {
          await djangoAdmin.adminSearchesTheUserByEmail(testData.permissionTarget.email);
          await djangoAdmin.adminClicksFirstUser();
          await djangoAdmin.adminChangesPermissions(ADMIN_ROLE_HANDLER);
          await djangoAdmin.adminSavesChanges();

          await session.switchTo(state.browserUserSide);
          await appCommon.reloadPage();
        });

        await test.step("Checking permissions", async () => {
          await appAdmin.adminChecksTopNavigationForHandler();
          await appAdmin.adminClicksMakeReservationAndChecksDialogOpens();
          await adminReservations.adminClosesDialogModal();

          await session.switchTo(state.browserAdminSide);
        });

        await test.step("Django admin changes permissions to admin", async () => {
          await djangoAdmin.adminSearchesTheUserByEmail(testData.permissionTarget.email);
          await djangoAdmin.adminClicksFirstUser();
          await djangoAdmin.adminChangesPermissions(ADMIN_ROLE_ADMIN);
          await djangoAdmin.adminSavesChanges();

          await session.switchTo(state.browserUserSide);
          await appCommon.reloadPage();
        });

        await test.step("Checking permissions", async () => {
          await appAdmin.adminChecksTopNavigationForAdmin();
          await appAdmin.adminClicksMakeReservationAndChecksDialogOpens();
          await adminReservations.adminClosesDialogModal();
        });
      }
    );

    test(
      "Admin checks unit permissions",
      { tag: ["@admin-test-data-set-3", "@admin-suite", "@unit-permissions-test"] },
      async ({ adminReservations, appAdmin, appCommon, djangoAdmin, login, session, state, testData }) => {
        await appCommon.openDjangoAdminInFirefoxAndAppAdminInChromium(URL_DJANGO_ADMIN, URL_ADMIN);

        // Now in Chromium, so switch to Firefox for Django admin operations
        await session.switchTo(state.browserAdminSide);

        await login.loginDjangoAdmin(testData.djangoAdmin.djangoUsername);

        await test.step("Django admin checks that notification manager permission is not present", async () => {
          await djangoAdmin.adminNavigatesToUnitRolePage();
          await djangoAdmin.adminSearchesTheUserByEmail(testData.permissionTarget.email);
          await djangoAdmin.adminClicksFirstUser();
          await djangoAdmin.adminChecksPermissionIsNotPresent(ADMIN_ROLE_NOTIFICATION_MANAGER);
        });

        await test.step("Django admin changes permissions to viewer", async () => {
          await djangoAdmin.adminChangesPermissions(ADMIN_ROLE_VIEWER);
          await djangoAdmin.adminSavesChanges();
          // Switch to Chromium browser for app admin checks
          await session.switchTo(state.browserUserSide);
        });

        await test.step("Checking permissions for viewer", async () => {
          await appCommon.permissionTargetAdminLogsInWithSuomiFi();
          await appAdmin.adminChecksTopNavigationForViewerWithUnitPermissions();
          await appAdmin.adminNavigatesToOwnUnitsAndSelectsUnitGroup(UNIT_LOCATION);
          await appAdmin.adminChecksThatReservationCannotBeMade();

          await session.switchTo(state.browserAdminSide);
        });

        await test.step("Django admin changes permissions to reserver", async () => {
          await djangoAdmin.adminSearchesTheUserByEmail(testData.permissionTarget.email);
          await djangoAdmin.adminClicksFirstUser();
          await djangoAdmin.adminChangesPermissions(ADMIN_ROLE_RESERVER);
          await djangoAdmin.adminSavesChanges();

          await session.switchTo(state.browserUserSide);
          await appCommon.reloadPage();
        });

        await test.step("Checking permissions", async () => {
          await appAdmin.adminChecksTopNavigationForReserverWithUnitPermissions();
          await appAdmin.adminClicksMakeReservationAndChecksDialogOpens();
          await adminReservations.adminClosesDialogModal();

          await session.switchTo(state.browserAdminSide);
        });

        await test.step("Django admin changes permissions to handler", async () => {
          await djangoAdmin.adminSearchesTheUserByEmail(testData.permissionTarget.email);
          await djangoAdmin.adminClicksFirstUser();
          await djangoAdmin.adminChangesPermissions(ADMIN_ROLE_HANDLER);
          await djangoAdmin.adminSavesChanges();

          await session.switchTo(state.browserUserSide);
          await appCommon.reloadPage();
        });

        await test.step("Checking permissions", async () => {
          await appAdmin.adminChecksTopNavigationForHandlerWithUnitPermissions();
          await appAdmin.adminClicksMakeReservationAndChecksDialogOpens();
          await adminReservations.adminClosesDialogModal();

          await session.switchTo(state.browserAdminSide);
        });

        await test.step("Django admin changes permissions to admin", async () => {
          await djangoAdmin.adminSearchesTheUserByEmail(testData.permissionTarget.email);
          await djangoAdmin.adminClicksFirstUser();
          await djangoAdmin.adminChangesPermissions(ADMIN_ROLE_ADMIN);
          await djangoAdmin.adminSavesChanges();

          await session.switchTo(state.browserUserSide);
          await appCommon.reloadPage();
        });

        await test.step("Checking permissions", async () => {
          await appAdmin.adminChecksTopNavigationForAdminWithUnitPermissions();
          await appAdmin.adminClicksMakeReservationAndChecksDialogOpens();
          await adminReservations.adminClosesDialogModal();
        });
      }
    );

    test(
      "Admin checks group unit permissions",
      { tag: ["@admin-test-data-set-4", "@admin-suite", "@unit-group-permissions-test"] },
      async ({ adminReservations, appAdmin, appCommon, djangoAdmin, login, session, state, testData }) => {
        await appCommon.openDjangoAdminInFirefoxAndAppAdminInChromium(URL_DJANGO_ADMIN, URL_ADMIN);

        // Now in Chromium, so switch to Firefox for Django admin operations
        await session.switchTo(state.browserAdminSide);

        await login.loginDjangoAdmin(testData.djangoAdmin.djangoUsername);

        await test.step("Django admin checks that notification manager permission is not present", async () => {
          await djangoAdmin.adminNavigatesToUnitRolePage();
          await djangoAdmin.adminSearchesTheUserByEmail(testData.permissionTarget.email);
          await djangoAdmin.adminClicksFirstUser();
          await djangoAdmin.adminChecksPermissionIsNotPresent(ADMIN_ROLE_NOTIFICATION_MANAGER);

          // Switch to Chromium browser for app admin checks
        });

        await test.step("Django admin changes permissions to viewer", async () => {
          await djangoAdmin.adminChangesPermissions(ADMIN_ROLE_VIEWER);
          await djangoAdmin.adminSavesChanges();
          // Switch to Chromium browser for app admin checks
          await session.switchTo(state.browserUserSide);
        });

        await test.step("Checking permissions for viewer", async () => {
          await appCommon.permissionTargetAdminLogsInWithSuomiFi();
          await appAdmin.adminChecksTopNavigationForViewerWithGroupUnitPermissions();
          await appAdmin.adminNavigatesToOwnUnitsAndSelectsUnitGroup(UNIT_LOCATION);
          await appAdmin.adminChecksThatReservationCannotBeMade();

          await session.switchTo(state.browserAdminSide);
        });

        await test.step("Django admin changes permissions to reserver", async () => {
          await djangoAdmin.adminSearchesTheUserByEmail(testData.permissionTarget.email);
          await djangoAdmin.adminClicksFirstUser();
          await djangoAdmin.adminChangesPermissions(ADMIN_ROLE_RESERVER);
          await djangoAdmin.adminSavesChanges();

          await session.switchTo(state.browserUserSide);
          await appCommon.reloadPage();
        });

        await test.step("Checking permissions", async () => {
          await appAdmin.adminChecksTopNavigationForReserverWithGroupUnitPermissions();
          await appAdmin.adminClicksMakeReservationAndChecksDialogOpens();
          await adminReservations.adminClosesDialogModal();

          await session.switchTo(state.browserAdminSide);
        });

        await test.step("Django admin changes permissions to handler", async () => {
          await djangoAdmin.adminSearchesTheUserByEmail(testData.permissionTarget.email);
          await djangoAdmin.adminClicksFirstUser();
          await djangoAdmin.adminChangesPermissions(ADMIN_ROLE_HANDLER);
          await djangoAdmin.adminSavesChanges();

          await session.switchTo(state.browserUserSide);
          await appCommon.reloadPage();
        });

        await test.step("Checking permissions", async () => {
          await appAdmin.adminChecksTopNavigationForHandlerWithGroupUnitPermissions();
          await appAdmin.adminClicksMakeReservationAndChecksDialogOpens();
          await adminReservations.adminClosesDialogModal();

          await session.switchTo(state.browserAdminSide);
        });

        await test.step("Django admin changes permissions to admin", async () => {
          await djangoAdmin.adminSearchesTheUserByEmail(testData.permissionTarget.email);
          await djangoAdmin.adminClicksFirstUser();
          await djangoAdmin.adminChangesPermissions(ADMIN_ROLE_ADMIN);
          await djangoAdmin.adminSavesChanges();

          await session.switchTo(state.browserUserSide);
          await appCommon.reloadPage();
        });

        await test.step("Checking permissions", async () => {
          await appAdmin.adminChecksTopNavigationForAdminWithGroupUnitPermissions();
          await appAdmin.adminClicksMakeReservationAndChecksDialogOpens();
          await adminReservations.adminClosesDialogModal();
        });
      }
    );

    test(
      "Admin allocates a paid seasonal application round, ends its handling and sends the results",
      { tag: ["@admin-test-data-set-5", "@admin-suite"] },
      async ({ appAdmin, appCommon }) => {
        // Each attempt has a round of its own, because an earlier attempt can leave its round half handled
        const round = PAID_ROUNDS_IN_ALLOCATION[test.info().retry];
        if (round === undefined) {
          throw new Error(`PAID_ROUNDS_IN_ALLOCATION has no round for retry ${test.info().retry}`);
        }

        await appCommon.adminLogsInWithSuomiFi();
        await appAdmin.adminAllocatesTheSectionOfTheApplicationRound(round);
        await appAdmin.adminEndsTheHandlingAndSendsTheResultsOfTheApplicationRound(round);
      }
    );

    test(
      "Admin checks the made reservations and the rejected dates of a handled application round",
      { tag: ["@admin-test-data-set-6", "@admin-suite"] },
      async ({
        adminApplicationRounds,
        adminNavigationMenu,
        adminReservations,
        appAdmin,
        appCommon,
        dataModification,
      }) => {
        const section = HANDLED_ROUND_SECTION_WITH_REJECTED_DATE;
        const [first, second, third, fourth] =
          await dataModification.getTheReservationsOfTheHandledRoundSection(section);
        // Another reservation had the second date's time, so the round couldn't reserve it
        const rejected = second.as("rejected");

        await appCommon.adminLogsInWithSuomiFi();

        await test.step("Admin opens the handled round", async () => {
          await adminNavigationMenu.adminNavigatesToApplicationRounds();
          await adminApplicationRounds.adminOpensTheRoundFromThePreviousRounds(HANDLED_ROUND);
        });

        await test.step("Admin checks the made reservations of the round's sections", async () => {
          await appAdmin.adminChecksTheMadeReservationsOfTheHandledRound();
        });

        await test.step("Admin checks the rejected date and the dates of its series", async () => {
          await adminApplicationRounds.adminChecksTheRejectedDateOfTheRound(section.name, rejected);
          await adminApplicationRounds.adminOpensTheSeriesOfTheRejectedDate(rejected);
          await adminReservations.adminOpensTheDatesOfTheSeries();
          await adminReservations.adminChecksTheDatesOfTheSeries([first, rejected, third, fourth]);
        });
      }
    );
  }
);
