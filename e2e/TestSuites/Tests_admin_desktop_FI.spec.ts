/** Desktop browser tests for Admin functionality */
import { test } from "./fixtures";
import {
  ADMIN_ALLOCATION_ALL_1_SHOWN,
  ADMIN_ALLOCATION_ALL_5_SHOWN,
  ADMIN_ALLOCATION_ALLOCATED,
  ADMIN_ALLOCATION_BLOCKED,
  ADMIN_ALLOCATION_LIST_ALLOCATED,
  ADMIN_ALLOCATION_LIST_IN_ALLOCATION,
  ADMIN_APPLICATION_STATUS_HANDLED,
  ADMIN_APPLICATION_STATUS_IN_ALLOCATION,
  ADMIN_FILTER_AGES_9_TO_12,
  ADMIN_FILTER_IN_ALLOCATION,
  ADMIN_FILTER_NONPROFITS,
  ADMIN_FILTER_REJECTED,
  ADMIN_FILTER_SECONDARY_TIMES,
  ADMIN_FILTER_TUESDAY,
  ADMIN_ROUND_ALLOCATED_TIMES_TAB,
  ADMIN_ROUND_APPLIED_SECTIONS_TAB,
  ADMIN_ROUND_STATUS_IN_ALLOCATION,
  ADMIN_SECTION_STATUS_IN_ALLOCATION,
  ADMIN_SECTION_STATUS_REJECTED,
} from "./Resources/texts_FI";
import {
  ADMIN_ROLE_ADMIN,
  ADMIN_ROLE_HANDLER,
  ADMIN_ROLE_NOTIFICATION_MANAGER,
  ADMIN_ROLE_RESERVER,
  ADMIN_ROLE_VIEWER,
  APPLICATIONS_TO_REJECT,
  HANDLED_ROUND,
  HANDLED_ROUND_SECTION_WITH_REJECTED_DATE,
  PAID_ROUNDS_IN_ALLOCATION,
  RECURRING_UNIT_KALEVI,
  RECURRING_UNIT_KALEVIN_OSA,
  RECURRING_UNIT_PIITU,
  ROUND_IN_ALLOCATION,
  ROUND_IN_ALLOCATION_APPLICANTS,
  ROUND_IN_ALLOCATION_FRI_16_18_FREE,
  ROUND_IN_ALLOCATION_SECTIONS,
  ROUND_IN_ALLOCATION_THU_16_18_ALLOCATED,
  ROUND_IN_ALLOCATION_TO_CHANGE,
  SECTIONS_TO_ALLOCATE_AGAIN,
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

    test(
      "Admin of one unit sees and filters only the applications of that unit in a seasonal application round",
      { tag: ["@admin-test-data-set-7", "@admin-suite", "@own-users-in-sequential-mode"] },
      async ({ adminApplicationRounds, adminFilters, adminNavigationMenu, appCommon }) => {
        await appCommon.adminLogsInWithSuomiFi();

        await test.step("Admin sees seven of the round's eight applications", async () => {
          await adminNavigationMenu.adminNavigatesToApplicationRounds();
          await adminApplicationRounds.adminChecksTheCountOfApplicationsOnTheCard(ROUND_IN_ALLOCATION, 8);
          await adminApplicationRounds.adminOpensTheApplicationRound(
            ROUND_IN_ALLOCATION,
            ADMIN_ROUND_STATUS_IN_ALLOCATION
          );
          await adminApplicationRounds.adminChecksTheApplications(ROUND_IN_ALLOCATION_APPLICANTS);
        });

        await test.step("Admin filters the applications by the applicant's type and the status", async () => {
          // The filter of the status has every status picked at first. Either filter alone leaves more applications: five
          // by the type and three by the status.
          await adminFilters.adminPicksTheFilter(...ADMIN_FILTER_NONPROFITS);
          await adminFilters.adminUnpicksTheFilter(...ADMIN_FILTER_IN_ALLOCATION);
          await adminFilters.adminClicksSearch();
          await adminApplicationRounds.adminChecksTheApplications([
            "Automaatiotestin kuoro ry",
            "Automaatiotestin tanssiseura ry",
          ]);
          await adminFilters.adminClearsTheFilters();
          await adminApplicationRounds.adminChecksTheApplications(ROUND_IN_ALLOCATION_APPLICANTS);
        });

        await test.step("Admin sees the sections of the same applications, and filters them", async () => {
          await adminApplicationRounds.adminOpensTheTab(ADMIN_ROUND_APPLIED_SECTIONS_TAB);
          await adminApplicationRounds.adminChecksTheAppliedSections(ROUND_IN_ALLOCATION_SECTIONS);
          await adminFilters.adminPicksTheFilter(...ADMIN_FILTER_REJECTED);
          await adminFilters.adminClicksSearch();
          await adminApplicationRounds.adminChecksTheAppliedSections(["Kuoroharjoitukset"]);
          await adminFilters.adminClearsTheFilters();
          await adminApplicationRounds.adminChecksTheAppliedSections(ROUND_IN_ALLOCATION_SECTIONS);
          await adminFilters.adminSearchesWithTheText("salibandy");
          await adminApplicationRounds.adminChecksTheAppliedSections(["Salibandyvuoro"]);
          // The filters stay when the tab changes, so they are cleared first
          await adminFilters.adminClearsTheFilters();
          await adminApplicationRounds.adminChecksTheAppliedSections(ROUND_IN_ALLOCATION_SECTIONS);
        });

        await test.step("Admin filters the allocated times by the weekday", async () => {
          await adminApplicationRounds.adminOpensTheTab(ADMIN_ROUND_ALLOCATED_TIMES_TAB);
          await adminApplicationRounds.adminChecksTheAllocatedTimes([
            "Henkilöstön virkistysvuoro",
            "Bändiharjoitukset",
            "Junioreiden harjoitukset",
            "Tanssiharjoitukset",
          ]);
          await adminFilters.adminPicksTheFilter(...ADMIN_FILTER_TUESDAY);
          await adminFilters.adminClicksSearch();
          await adminApplicationRounds.adminChecksTheAllocatedTimes(["Bändiharjoitukset", "Junioreiden harjoitukset"]);
        });
      }
    );

    test(
      "Admin filters the sections in the allocation view of a seasonal application round",
      { tag: ["@admin-test-data-set-8", "@admin-suite", "@own-users-in-sequential-mode"] },
      async ({ adminAllocation, adminFilters, appAdmin, appCommon }) => {
        const all_sections = [
          RECURRING_UNIT_PIITU,
          ["Soittotunnit", "Junioreiden harjoitukset", "Henkilöstön virkistysvuoro", "Tanssiharjoitukset"],
          ADMIN_ALLOCATION_ALL_5_SHOWN,
        ] as const;
        await appCommon.adminLogsInWithSuomiFi();

        await test.step("Admin opens the allocation view, which lists the first unit's sections", async () => {
          await appAdmin.adminOpensTheAllocationViewOfTheApplicationRound(ROUND_IN_ALLOCATION);
          await adminAllocation.adminChecksTheSectionsOfTheReservationUnit(
            RECURRING_UNIT_KALEVI,
            ["Salibandyvuoro", "Junioreiden harjoitukset", "Bändiharjoitukset", "Tanssiharjoitukset"],
            ADMIN_ALLOCATION_ALL_5_SHOWN
          );
          // TODO check that "Hylätyt" has "Kuoroharjoitukset", when the app bug TILA-4898 is fixed: the locked list of
          // ApplicationSectionColumn (staff app, ApplicationEvents.tsx) keeps only the sections of the allocated list
        });

        await test.step("Admin opens another reservation unit, which lists its own sections", async () => {
          await adminAllocation.adminOpensTheReservationUnit(RECURRING_UNIT_PIITU);
          await adminAllocation.adminChecksTheSectionsOfTheReservationUnit(...all_sections);
        });

        await test.step("Admin filters the sections by the age group, then also by the type of the times", async () => {
          await adminAllocation.adminShowsMoreFilters();
          await adminFilters.adminPicksTheFilter(...ADMIN_FILTER_AGES_9_TO_12);
          await adminFilters.adminClicksSearch();
          await adminAllocation.adminChecksTheSectionsOfTheReservationUnit(
            RECURRING_UNIT_PIITU,
            ["Soittotunnit", "Junioreiden harjoitukset", "Tanssiharjoitukset"],
            "3 / 5"
          );
          await adminFilters.adminPicksTheFilter(...ADMIN_FILTER_SECONDARY_TIMES);
          await adminFilters.adminClicksSearch();
          // "Henkilöstön virkistysvuoro" has a secondary time too, but the age group leaves it out
          await adminAllocation.adminChecksTheSectionsOfTheReservationUnit(
            RECURRING_UNIT_PIITU,
            ["Junioreiden harjoitukset"],
            "1 / 5"
          );
        });

        await test.step("Admin clears the filters", async () => {
          await adminAllocation.adminClearsTheFiltersOfTheSections();
          await adminAllocation.adminChecksTheSectionsOfTheReservationUnit(...all_sections);
        });
      }
    );

    test(
      "Admin cannot allocate a time that is already allocated in the same or a linked reservation unit",
      { tag: ["@admin-test-data-set-9", "@admin-suite", "@own-users-in-sequential-mode"] },
      async ({ adminAllocation, appAdmin, appCommon }) => {
        await appCommon.adminLogsInWithSuomiFi();

        await test.step("Admin can allocate a free time of the first unit", async () => {
          await appAdmin.adminOpensTheAllocationViewOfTheApplicationRound(ROUND_IN_ALLOCATION);
          await adminAllocation.adminSelectsTheTime(...ROUND_IN_ALLOCATION_FRI_16_18_FREE);
          await adminAllocation.adminChecksThatTheSectionCanGetTheTime("Junioreiden harjoitukset");
        });

        await test.step("Admin cannot allocate a time that another section has in the unit", async () => {
          await adminAllocation.adminChecksTheTimeInTheCalendar(
            ...ROUND_IN_ALLOCATION_THU_16_18_ALLOCATED,
            ADMIN_ALLOCATION_ALLOCATED
          );
          await adminAllocation.adminSelectsTheTime(...ROUND_IN_ALLOCATION_THU_16_18_ALLOCATED);
          await adminAllocation.adminChecksThatTheSectionCannotGetTheTime("Salibandyvuoro");
        });

        await test.step("Admin cannot allocate the same time in the linked unit", async () => {
          await adminAllocation.adminOpensTheReservationUnit(RECURRING_UNIT_KALEVIN_OSA);
          await adminAllocation.adminChecksTheSectionsOfTheReservationUnit(
            RECURRING_UNIT_KALEVIN_OSA,
            ["Koripallovuoro"],
            ADMIN_ALLOCATION_ALL_1_SHOWN
          );
          await adminAllocation.adminChecksTheTimeInTheCalendar(
            ...ROUND_IN_ALLOCATION_THU_16_18_ALLOCATED,
            ADMIN_ALLOCATION_BLOCKED
          );
          await adminAllocation.adminSelectsTheTime(...ROUND_IN_ALLOCATION_THU_16_18_ALLOCATED);
          await adminAllocation.adminChecksThatTheSectionCannotGetTheTime("Koripallovuoro");
        });
      }
    );

    test(
      "Admin rejects a section and a whole seasonal application, and returns them to handling",
      { tag: ["@admin-test-data-set-10", "@admin-suite"] },
      async ({ adminApplication, adminApplicationRounds, adminNavigationMenu, appCommon, session }) => {
        // Each attempt has an application of its own, because an earlier attempt can leave its application rejected
        const application = APPLICATIONS_TO_REJECT[test.info().retry];
        if (application === undefined) {
          throw new Error(`APPLICATIONS_TO_REJECT has no application for retry ${test.info().retry}`);
        }
        const [monday, wednesday] = application.sections;

        await appCommon.adminLogsInWithSuomiFi();
        const round_page = session.page;

        await test.step("Admin opens the application from the sections of the round", async () => {
          await adminNavigationMenu.adminNavigatesToApplicationRounds();
          await adminApplicationRounds.adminOpensTheApplicationRound(
            ROUND_IN_ALLOCATION_TO_CHANGE,
            ADMIN_ROUND_STATUS_IN_ALLOCATION
          );
          await adminApplicationRounds.adminOpensTheTab(ADMIN_ROUND_APPLIED_SECTIONS_TAB);
          await adminApplicationRounds.adminChecksTheStatusOfTheAppliedSection(
            monday.name,
            ADMIN_SECTION_STATUS_IN_ALLOCATION
          );
          await adminApplicationRounds.adminChecksTheStatusOfTheAppliedSection(
            wednesday.name,
            ADMIN_SECTION_STATUS_IN_ALLOCATION
          );
          await adminApplicationRounds.adminOpensTheApplicationOfTheAppliedSection(monday.name);
          await adminApplication.adminChecksThatTheSectionIsNotRejected(monday);
          await adminApplication.adminChecksThatTheSectionIsNotRejected(wednesday);
          await adminApplication.adminChecksTheStatusOfTheApplication(
            application.applicant,
            ADMIN_APPLICATION_STATUS_IN_ALLOCATION
          );
        });
        const application_page = session.page;

        await test.step("Admin rejects one section and returns it, and the other one stays in handling", async () => {
          await adminApplication.adminRejectsTheSection(monday.name);
          await adminApplication.adminChecksThatTheSectionIsRejected(monday);
          await adminApplication.adminChecksThatTheSectionIsNotRejected(wednesday);
          await adminApplication.adminChecksTheStatusOfTheApplication(
            application.applicant,
            ADMIN_APPLICATION_STATUS_IN_ALLOCATION
          );
          await adminApplication.adminReturnsTheSectionToHandling(monday.name);
          await adminApplication.adminChecksThatTheSectionIsNotRejected(monday);
          await adminApplication.adminChecksThatTheSectionIsNotRejected(wednesday);
        });

        await test.step("Admin rejects the whole application, and the round shows its sections rejected", async () => {
          await adminApplication.adminRejectsTheWholeApplication();
          await adminApplication.adminChecksThatTheSectionIsRejected(monday);
          await adminApplication.adminChecksThatTheSectionIsRejected(wednesday);
          await adminApplication.adminChecksTheStatusOfTheApplication(
            application.applicant,
            ADMIN_APPLICATION_STATUS_HANDLED
          );
          await session.switchTo(round_page);
          await appCommon.reloadPage();
          await adminApplicationRounds.adminChecksTheStatusOfTheAppliedSection(
            monday.name,
            ADMIN_SECTION_STATUS_REJECTED
          );
          await adminApplicationRounds.adminChecksTheStatusOfTheAppliedSection(
            wednesday.name,
            ADMIN_SECTION_STATUS_REJECTED
          );
        });

        await test.step("Admin returns the whole application to handling", async () => {
          await session.switchTo(application_page);
          await adminApplication.adminReturnsTheWholeApplicationToHandling();
          await adminApplication.adminChecksThatTheSectionIsNotRejected(monday);
          await adminApplication.adminChecksThatTheSectionIsNotRejected(wednesday);
          await adminApplication.adminChecksTheStatusOfTheApplication(
            application.applicant,
            ADMIN_APPLICATION_STATUS_IN_ALLOCATION
          );
        });
        // TODO reject and return a section in the allocation view too ("Hylkää kaikki" and "Palauta käsittelyyn" in the
        // menu of its card), when the app bug TILA-4898 is fixed: the view doesn't show the card of a rejected section
      }
    );

    test(
      "Admin removes an allocated time of a seasonal application round and allocates it again",
      { tag: ["@admin-test-data-set-11", "@admin-suite", "@own-users-in-sequential-mode"] },
      async ({ adminAllocation, adminApplicationRounds, appAdmin, appCommon }) => {
        // Each attempt has a section of its own, because an earlier attempt can leave its section without the time
        const section = SECTIONS_TO_ALLOCATE_AGAIN[test.info().retry];
        if (section === undefined) {
          throw new Error(`SECTIONS_TO_ALLOCATE_AGAIN has no section for retry ${test.info().retry}`);
        }
        const [weekday, begins, ends] = section.time;

        await appCommon.adminLogsInWithSuomiFi();

        await test.step("Admin opens the reservation unit where the section has its time", async () => {
          await appAdmin.adminOpensTheAllocationViewOfTheApplicationRound(ROUND_IN_ALLOCATION_TO_CHANGE);
          await adminAllocation.adminOpensTheReservationUnit(RECURRING_UNIT_PIITU);
          // The section asks only for this unit, so a list has it only when the unit's sections have loaded
          await adminAllocation.adminChecksTheListOfTheSection(section.name, ADMIN_ALLOCATION_LIST_ALLOCATED);
        });

        await test.step("Admin removes the time, and the section waits for a time", async () => {
          await adminAllocation.adminSelectsTheTime(weekday, begins, ends);
          await adminAllocation.adminRemovesTheTimeOfTheSection(section.name);
          await adminAllocation.adminChecksTheListOfTheSection(section.name, ADMIN_ALLOCATION_LIST_IN_ALLOCATION);
        });

        await test.step("Admin doesn't see the time among the round's allocated times", async () => {
          await appAdmin.adminOpensTheAllocatedTimesOfTheApplicationRound(ROUND_IN_ALLOCATION_TO_CHANGE);
          await adminApplicationRounds.adminChecksThatTheSectionHasNoAllocatedTime(section.name);
        });

        await test.step("Admin allocates the same time to the section", async () => {
          await adminApplicationRounds.adminOpensTheAllocationOfTheRound();
          await adminAllocation.adminOpensTheReservationUnit(RECURRING_UNIT_PIITU);
          await adminAllocation.adminChecksTheListOfTheSection(section.name, ADMIN_ALLOCATION_LIST_IN_ALLOCATION);
          await adminAllocation.adminSelectsTheTime(weekday, begins, ends);
          await adminAllocation.adminAllocatesTheTimeToTheSection(section.name);
          await adminAllocation.adminChecksTheListOfTheSection(section.name, ADMIN_ALLOCATION_LIST_ALLOCATED);
        });

        await test.step("Admin sees the time among the round's allocated times again", async () => {
          await appAdmin.adminOpensTheAllocatedTimesOfTheApplicationRound(ROUND_IN_ALLOCATION_TO_CHANGE);
          await adminApplicationRounds.adminChecksTheAllocatedTimeOfTheSection(section.name, section.allocatedTime);
        });
      }
    );
  }
);
