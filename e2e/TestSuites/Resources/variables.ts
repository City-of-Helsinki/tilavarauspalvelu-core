/** A resource file with variables. */
export const URL_TEST = "https://varaamo.test.hel.ninja/";
export const URL_STAGE = "https://varaamo.test.hel.ninja/kasittely";
export const URL_PROD = "https://varaamo.hel.fi/";
export const URL_ADMIN = "https://varaamo.test.hel.ninja/kasittely";
export const URL_DJANGO_ADMIN = "https://varaamo.test.hel.ninja/admin/login/";
export const URL_MAIL = "https://www.google.com/intl/fi/gmail/about/";
// The API of the opening hours service (Aukiolosovellus, Hauki)
export const URL_OPENING_HOURS_API = "https://hauki.api.test.hel.ninja";
export const DOWNLOAD_DIR = `${import.meta.dirname}/downloads`;
export const EMAIL_FILE_PATH = `${import.meta.dirname}/downloads/cleaned_emails.json`;
// The admin's login for the notification tests, which TestSuites/notifications_login.setup.ts saves. It's a session,
// so it's kept in the git-ignored .shared-state/.
export const NOTIFICATION_ADMIN_STATE = `${import.meta.dirname}/../../.shared-state/notification-admin.json`;
// Milliseconds, like Playwright's timeouts
export const BROWSER_TIMEOUT_GLOBAL = 40_000;
export const CONTENT_WAIT_TIMEOUT = 10_000;
// How long a text check waits for its element to show the text (the page objects' checks)
export const TEXT_CHECK_TIMEOUT = 10_000 + CONTENT_WAIT_TIMEOUT;
// The cookie in which the customer site's cookie banner saves the consent (the app's sitesettings.json)
export const COOKIE_CONSENT_COOKIE = "varaamo-cookie-consents";
export const ROBOT_EMAIL = "django_email_robot@mailiposti.com";
export const DJANGO_ROBO_MAIL = "https://varaamo.test.hel.ninja/v1/robot_email_cache/";
export const WAIT_FOR_EMAIL_SECONDS = 5;
export const DOWNLOAD_ICS_FILE = `${import.meta.dirname}/downloads`;
export const ALWAYS_FREE_UNIT = "Maksuton Mankeli (AUTOMAATIOTESTI ÄLÄ POISTA)";
export const ALWAYS_FREE_UNIT_WITH_UNIT_LOCATION = "Maksuton Mankeli (AUTOMAATIOTESTI ÄLÄ POISTA), Harakka, piilokoju";
export const UNIT_REQUIRES_ALWAYS_HANDLING = "Aina käsiteltävä kellarikerros (AUTOMAATIOTESTI ÄLÄ POISTA)";
export const UNIT_REQUIRES_ALWAYS_HANDLING_WITH_UNIT_LOCATION =
  "Aina käsiteltävä kellarikerros (AUTOMAATIOTESTI ÄLÄ POISTA), Harakka, piilokoju";
export const UNIT_WITH_ACCESS_CODE = "Ovikoodi maksuton käsiteltävä (AUTOMAATIOTESTI ÄLÄ POISTA)";
export const UNIT_WITH_ACCESS_CODE_WITH_UNIT_LOCATION =
  "Ovikoodi maksuton käsiteltävä (AUTOMAATIOTESTI ÄLÄ POISTA), Harakka, piilokoju";
export const FREE_UNIT_NO_CANCEL = "Perumiskelvoton parveke, maksuton (AUTOMAATIOTESTI ÄLÄ POISTA)";
export const FREE_UNIT_NO_CANCEL_WITH_UNIT_LOCATION =
  "Perumiskelvoton parveke, maksuton (AUTOMAATIOTESTI ÄLÄ POISTA), Harakka, piilokoju";
export const ALWAYS_PAID_UNIT = "Aina maksullinen Aitio (AUTOMAATIOTESTI ÄLÄ POISTA)";
export const ALWAYS_PAID_UNIT_WITH_UNIT_LOCATION =
  "Aina maksullinen Aitio (AUTOMAATIOTESTI ÄLÄ POISTA), Harakka, piilokoju";
export const ALWAYS_PAID_UNIT_SUBVENTED = "Alennuskelpoinen aula (AUTOMAATIOTESTI ÄLÄ POISTA)";
export const ALWAYS_PAID_UNIT_SUBVENTED_WITH_UNIT_LOCATION =
  "Alennuskelpoinen aula (AUTOMAATIOTESTI ÄLÄ POISTA), Harakka, piilokoju";
export const UNAVAILABLE_UNIT = "Aina varattu yksikkö (AUTOMAATIOTESTI ÄLÄ POISTA)";
export const UNAVAILABLE_UNIT_WITH_UNIT_LOCATION =
  "Aina varattu yksikkö (AUTOMAATIOTESTI ÄLÄ POISTA), Harakka, piilokoju";
// The loft's space is a part of the barn's space, so a booking on either unit blocks the same time in the other.
export const LINKED_UNIT_BARN = "Linkitetty lato (AUTOMAATIOTESTI ÄLÄ POISTA)";
export const LINKED_UNIT_LOFT = "Linkitetyn ladon parvi (AUTOMAATIOTESTI ÄLÄ POISTA)";
// The times that the linked unit test books tomorrow, two for each attempt: the first on LINKED_UNIT_LOFT, the
// second on LINKED_UNIT_BARN. The bookings of an earlier attempt stay on the same units, so each attempt has its
// own times. The three pairs cover up to 2 retries (RETRIES).
export const LINKED_UNIT_BOOKING_TIMES = [
  ["10:00", "12:00"],
  ["14:00", "16:00"],
  ["18:00", "20:00"],
] as const;
export const RECURRING_UNIT_MALMI = "KAUSIVARAUS yksikkö Malmi (AUTOMAATIOTESTI ÄLÄ POISTA)";
export const RECURRING_UNIT_KESKUSTA = "KAUSIVARAUS yksikkö Keskusta (AUTOMAATIOTESTI ÄLÄ POISTA)";
// The paid seasonal application rounds in allocation, one for each attempt of the admin's allocation test. A round has
// one application, whose one section asks for a 2-hour time on Tuesdays, and the round's table of made reservations
// writes the time with a short weekday. The rounds share their reservation unit, so each round has its own time, which
// an earlier attempt's reservations don't block. The two rounds cover 1 retry (RETRIES).
export const PAID_ROUNDS_IN_ALLOCATION = [
  {
    name: "Maksullinen kausivaraus käsittelyyn 1 (AUTOMAATIOTESTI ÄLÄ POISTA)",
    section: "Tiistain vuoro 1",
    time: ["Tiistai", "10:00", "12:00"],
    madeTime: "Ti 10:00–12:00",
  },
  {
    name: "Maksullinen kausivaraus käsittelyyn 2 (AUTOMAATIOTESTI ÄLÄ POISTA)",
    section: "Tiistain vuoro 2",
    time: ["Tiistai", "12:00", "14:00"],
    madeTime: "Ti 12:00–14:00",
  },
] as const;
export type PaidRoundInAllocation = (typeof PAID_ROUNDS_IN_ALLOCATION)[number];
// The seasonal application round in allocation that the tests only read, with the applicants and the sections that a
// handler of the unit "Harakka, piilokoju" sees, in the order of the round's lists. The round has one more application,
// from "Automaatiotestin lintuyhdistys ry", which asks only for a reservation unit of "Harakka, lintutorni".
export const ROUND_IN_ALLOCATION = "Kausivaraus käsittelyyn, suodattimet (AUTOMAATIOTESTI ÄLÄ POISTA)";
export const ROUND_IN_ALLOCATION_APPLICANTS = [
  "Automaatiotestin urheiluseura ry",
  "Automaatiotesti Oy",
  "Hakija Automaatiotesti",
  "Automaatiotestin kuoro ry",
  "Automaatiotestin tanssiseura ry",
  "Automaatiotestin salibandyseura ry",
  "Automaatiotestin koripalloseura ry",
] as const;
export const ROUND_IN_ALLOCATION_SECTIONS = [
  "Junioreiden harjoitukset",
  "Henkilöstön virkistysvuoro",
  "Bändiharjoitukset",
  "Soittotunnit",
  "Kuoroharjoitukset",
  "Tanssiharjoitukset",
  "Salibandyvuoro",
  "Koripallovuoro",
] as const;
// Three of the round's reservation units. The space of "Kalevin osa" is a part of Kalevi's space, so an allocation in
// either unit blocks the same time in the other. "Tanssiharjoitukset" has the Thursday time in Kalevi. Nothing has the
// Friday time.
export const RECURRING_UNIT_KALEVI = "KAUSIVARAUS yksikkö Kalevi (AUTOMAATIOTESTI ÄLÄ POISTA)";
export const RECURRING_UNIT_KALEVIN_OSA = "KAUSIVARAUS yksikkö Kalevin osa (AUTOMAATIOTESTI ÄLÄ POISTA)";
export const RECURRING_UNIT_PIITU = "KAUSIVARAUS yksikkö Piitu (AUTOMAATIOTESTI ÄLÄ POISTA)";
export const ROUND_IN_ALLOCATION_THU_16_18_ALLOCATED = ["Torstai", "16:00", "18:00"] as const;
export const ROUND_IN_ALLOCATION_FRI_16_18_FREE = ["Perjantai", "16:00", "18:00"] as const;
// The seasonal application round in allocation that the tests change
export const ROUND_IN_ALLOCATION_TO_CHANGE = "Kausivaraus käsittelyyn, muutokset (AUTOMAATIOTESTI ÄLÄ POISTA)";
// The round's applications that the admin rejects and returns, one for each attempt, because an earlier attempt can
// leave its application rejected. Each section has the reservation units that it asks for, in order of preference. No
// section has an allocated time, because a section that has one can't be rejected. The two applications cover 1 retry
// (RETRIES).
export const APPLICATIONS_TO_REJECT = [
  {
    applicant: "Automaatiotestin hylkäysseura 1 ry",
    sections: [
      { name: "Maanantain vuoro 1", units: [RECURRING_UNIT_KALEVI, RECURRING_UNIT_PIITU] },
      { name: "Keskiviikon vuoro 1", units: [RECURRING_UNIT_PIITU] },
    ],
  },
  {
    applicant: "Automaatiotestin hylkäysseura 2 ry",
    sections: [
      { name: "Maanantain vuoro 2", units: [RECURRING_UNIT_KALEVI, RECURRING_UNIT_PIITU] },
      { name: "Keskiviikon vuoro 2", units: [RECURRING_UNIT_PIITU] },
    ],
  },
] as const;
export type SectionToReject = (typeof APPLICATIONS_TO_REJECT)[number]["sections"][number];
// The round's sections whose allocated time the admin removes and allocates again, one for each attempt, because an
// earlier attempt can leave its section without the time. A section asks only for Piitu, at the time that it has there.
// The times are next to each other, so the calendar shows them as one time while both are allocated. The round's table
// of allocated times writes them with a short weekday. The two sections cover 1 retry (RETRIES).
export const SECTIONS_TO_ALLOCATE_AGAIN = [
  { name: "Perjantain vuoro 1", time: ["Perjantai", "10:00", "12:00"], allocatedTime: "Pe 10:00–12:00" },
  { name: "Perjantain vuoro 2", time: ["Perjantai", "12:00", "14:00"], allocatedTime: "Pe 12:00–14:00" },
] as const;
// The seasonal application round whose results are sent. Its nine applications are Juha Heikkinen's, from
// "Automaatiotestin kerho 1 ry" to "Automaatiotestin kerho 9 ry", each with one section. A section has a weekly 2-hour
// time in the free seasonal unit, and the round made the section's reservations on four of its weekdays from 35 days on
// (HANDLED_ROUND_FIRST_DAY). A section's weekday is its index in RECURRING_BOOKING_WEEKDAYS, 0 for Monday, and its
// time is in whole hours. Another reservation of the unit has the second Monday's 8–10, so the round couldn't reserve
// that date for the first section.
export const HANDLED_ROUND = "Käsitelty kausivaraus (AUTOMAATIOTESTI ÄLÄ POISTA)";
export const HANDLED_ROUND_UNIT = "Maksuton KAUSIVARAUS yksikkö (AUTOMAATIOTESTI ÄLÄ POISTA)";
export const HANDLED_ROUND_FIRST_DAY = 35;
export const HANDLED_ROUND_SECTIONS = [
  { organisation: "Automaatiotestin kerho 1 ry", name: "Maanantain vuoro 1", weekday: 0, begins: 8, ends: 10 },
  { organisation: "Automaatiotestin kerho 2 ry", name: "Maanantain vuoro 2", weekday: 0, begins: 10, ends: 12 },
  { organisation: "Automaatiotestin kerho 3 ry", name: "Tiistain vuoro 3", weekday: 1, begins: 8, ends: 10 },
  { organisation: "Automaatiotestin kerho 4 ry", name: "Tiistain vuoro 4", weekday: 1, begins: 10, ends: 12 },
  { organisation: "Automaatiotestin kerho 5 ry", name: "Keskiviikon vuoro 5", weekday: 2, begins: 8, ends: 10 },
  { organisation: "Automaatiotestin kerho 6 ry", name: "Keskiviikon vuoro 6", weekday: 2, begins: 10, ends: 12 },
  { organisation: "Automaatiotestin kerho 7 ry", name: "Torstain vuoro 7", weekday: 3, begins: 8, ends: 10 },
  { organisation: "Automaatiotestin kerho 8 ry", name: "Torstain vuoro 8", weekday: 3, begins: 10, ends: 12 },
  { organisation: "Automaatiotestin kerho 9 ry", name: "Perjantain vuoro 9", weekday: 4, begins: 8, ends: 10 },
] as const;
export type HandledRoundSection = (typeof HANDLED_ROUND_SECTIONS)[number];
// The first section, whose second date the round couldn't reserve
export const HANDLED_ROUND_SECTION_WITH_REJECTED_DATE = HANDLED_ROUND_SECTIONS[0];
// The sections of the tests where the admin changes the series' times, where the admin denies the reservations, and
// where the customer cancels one reservation and all of them. Each has one section for each attempt, because an earlier
// attempt can leave its section's reservations changed. The two sections cover 1 retry (RETRIES).
export const HANDLED_ROUND_SECTIONS_CHANGE_TIMES = [HANDLED_ROUND_SECTIONS[1], HANDLED_ROUND_SECTIONS[2]] as const;
export const HANDLED_ROUND_SECTIONS_DENY = [HANDLED_ROUND_SECTIONS[3], HANDLED_ROUND_SECTIONS[4]] as const;
export const HANDLED_ROUND_SECTIONS_CANCEL_ONE = [HANDLED_ROUND_SECTIONS[5], HANDLED_ROUND_SECTIONS[6]] as const;
export const HANDLED_ROUND_SECTIONS_CANCEL_ALL = [HANDLED_ROUND_SECTIONS[7], HANDLED_ROUND_SECTIONS[8]] as const;
export const UNIT_LOCATION = "Harakka, piilokoju";
export const UNIT_NAME_FOR_PICTURE_TEST = "Maksuton Mankeli";
// The space of the reservation unit that the admin creates: the part space of the test data's space hierarchy.
// A reservation unit on it and "Hierarkia, koko tila" block each other's times.
export const NEW_RESERVATION_UNIT_SPACE = "Hierarkiatilan osa (AUTOMAATIOTESTI ÄLÄ POISTA)";
// The seasonal application's times: a weekday, and the start and end of the times painted in the calendar. The
// calendar paints only inside the seasonal units' opening hours, 09:00–21:00 in the test data.
export const RECURRING_THU_19_21_PRIMARY = ["Torstai", "19:00", "21:00"] as const;
export const RECURRING_THU_09_11_SECONDARY = ["Torstai", "09:00", "11:00"] as const;
// Closed hours, and a drag past the closing time, which paints only the open part
export const RECURRING_THU_07_09_CLOSED = ["Torstai", "07:00", "09:00"] as const;
export const RECURRING_THU_21_23_CLOSED = ["Torstai", "21:00", "23:00"] as const;
export const RECURRING_THU_20_22_PAST_CLOSING = ["Torstai", "20:00", "22:00"] as const;
export const RECURRING_THU_20_21 = ["Torstai", "20:00", "21:00"] as const;
// A 3-hour time, the half hour erased from its middle, and the two pieces left
export const RECURRING_TUE_11_14 = ["Tiistai", "11:00", "14:00"] as const;
export const RECURRING_TUE_12_1230 = ["Tiistai", "12:00", "12:30"] as const;
export const RECURRING_TUE_11_12 = ["Tiistai", "11:00", "12:00"] as const;
export const RECURRING_TUE_1230_14 = ["Tiistai", "12:30", "14:00"] as const;
// The form's first picks: the first open day, its first start, and an hour later
export const RECURRING_MON_09_10 = ["Maanantai", "09:00", "10:00"] as const;
// The form on Thursday: the first and the last start, the first and the last end for a 19:00 start, and the picks
// for that start, with the end an hour later
export const RECURRING_THU_STARTS = ["Torstai", "09:00", "20:45"] as const;
export const RECURRING_THU_19_ENDS = ["Torstai", "19:00", "19:15", "21:00"] as const;
export const RECURRING_THU_19_20 = ["Torstai", "19:00", "20:00"] as const;
// Times added with the form
export const RECURRING_WED_10_12 = ["Keskiviikko", "10:00", "12:00"] as const;
export const RECURRING_FRI_15_17 = ["Perjantai", "15:00", "17:00"] as const;
// A time shorter than the 30-minute minimum, and a 15-minute time just before 19:00–21:00
export const RECURRING_THU_13_1315 = ["Torstai", "13:00", "13:15"] as const;
export const RECURRING_THU_1845_19 = ["Torstai", "18:45", "19:00"] as const;
// Times painted with the keyboard or a finger, the cell toggled with Space or a tap, and times painted next to them
export const RECURRING_MON_10_12 = ["Maanantai", "10:00", "12:00"] as const;
export const RECURRING_MON_10 = ["Maanantai", "10:00"] as const;
export const RECURRING_MON_1015_12 = ["Maanantai", "10:15", "12:00"] as const;
export const RECURRING_MON_12_13 = ["Maanantai", "12:00", "13:00"] as const;
export const RECURRING_MON_10_13 = ["Maanantai", "10:00", "13:00"] as const;
export const RECURRING_MON_13_14 = ["Maanantai", "13:00", "14:00"] as const;
// The times the application is sent with, written as in recurring-times.ts
export const RECURRING_SENT_TIMES = [
  "Ma 10:00–13:00 E",
  "Ma 13:00–14:00 V",
  "Ke 10:00–12:00 V",
  "To 09:00–11:00 V",
  "To 18:45–19:00 V",
  "To 19:00–21:00 E",
  "Pe 15:00–17:00 E",
] as const;
export const QUICK_RESERVATION_DURATION = "60 min";
export const RESERVATION_INDIVIDUAL = "#reserveeType__INDIVIDUAL";
export const RESERVATION_NONPROFIT = "#reserveeType__NONPROFIT";
export const RESERVATION_BUSINESS = "#reserveeType__COMPANY";
export const RESERVATION_CARD = '[data-testid="reservation-card__container"]';
export const RESERVATION_CARDNAME = '[data-testid="reservation-card__name"]';
export const NOTIFICATION_TYPE_NORMAL = '[class*="Notification-module_notification__"]';
export const NOTIFICATION_TYPE_ERROR = '[class*="Notification-module_error__"]';
export const NOTIFICATION_TYPE_WARNING = '[class*="Notification-module_alert__"]';
export const ADMIN_ROLE_ADMIN = "ADMIN";
export const ADMIN_ROLE_HANDLER = "HANDLER";
export const ADMIN_ROLE_VIEWER = "VIEWER";
export const ADMIN_ROLE_RESERVER = "RESERVER";
export const ADMIN_ROLE_NOTIFICATION_MANAGER = "NOTIFICATION_MANAGER";
export const MAIL_TEST_TRIGGER = true;
export const ATTACHMENT_FILENAME = "asiointipalvelun-ehdot.pdf";
export const DOWNLOAD_TERMS_OF_USE_FILE = `${import.meta.dirname}/downloads/asiointipalvelun-ehdot.pdf`;
export const EXPECTED_ATTACHMENT_STATUS = true;
