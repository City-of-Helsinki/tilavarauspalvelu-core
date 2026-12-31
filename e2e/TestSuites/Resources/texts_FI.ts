/** A resource file with all the finnish texts */

export const USER_LANDING_PAGE_H1_TEXT = "Varaa tiloja ja laitteita";
export const LOGIN_TEXT = "Kirjaudu";
export const SELECTED_LANGUAGE = "Suomeksi";
export const USER_LOGOUT_TEXT = "You have been logged out of City of Helsinki services.";
export const ADMIN_LANDING_PAGE_H1_TEXT_NOT_LOGGED_IN = "Tilavarauskäsittely";
export const ADMIN_LANDING_PAGE_H1_TEXT_LOGGED_IN = "Tervetuloa!";
// The admin's first name follows, so the check accepts any admin
export const ADMIN_LANDING_PAGE_H1_TEXT_LOGGED_IN_WITH_USER_INFO = "Tervetuloa, ";
export const LOGIN_TEXT_ADMIN = "Kirjaudu sisään";
export const PAYMENT_NOTIFICATION_BANNER_TITLE = "Varauksesi odottaa maksua";
export const NOTIFICATION_BANNER_MESSAGE_NORMAL = "Normaali (sininen)";
export const NOTIFICATION_BANNER_MESSAGE_ERROR = "Poikkeus (punainen)";
export const NOTIFICATION_BANNER_MESSAGE_WARNING = "Varoitus (keltainen)";
export const NOTIFICATION_BANNER_CLEANUP_PATTERN = "ROBOVIESTI";
export const NOTIFICATION_BANNER_TARGET_GROUP_ALL = "Kaikki";
export const NOTIFICATION_BANNER_TARGET_GROUP_ADMIN = "Henkilökunta";
export const NOTIFICATION_BANNER_TARGET_GROUP_USER = "Asiakkaat";
export const DELETE_NOTIFICATION_BUTTON_TEXT = "Poista";
export const RESERVATION_STATUS_MSG_FI = "Varauksesi on vahvistettu";
export const RESERVATION_STATUS_REQUIRESHANDLING_MSG_FI = "Varauksesi on käsittelyssä";
export const SINGLEBOOKING_BUTTON_TEXT = "Tilan varaus";
export const MYBOOKINGS_FI = "Omat varaukset";
export const SINGLEBOOKING_FI = "Tilan varaus";
export const RECURRING_BOOKINGS_FI = "Kausivaraus";
export const MYAPPLICATIONS_FI = "Omat hakemukset";
export const SINGLEBOOKING_NAME = "Yksittäisvaraaja123";
export const SINGLEBOOKING_DESCRIPTION = "Yksittäisvaraaja varailee";
export const PURPOSE_OF_THE_BOOKING = "Muu toiminta";
export const JUSTIFICATION_FOR_FREE_OF_CHARGE = "En halua maksaa";
export const JUSTIFICATION_FOR_SUBVENTION = "Haluan alennusta -20";
export const HOME_CITY = "Helsinki";
// A company booker: its name and a made-up business ID (Y-tunnus) in the right format
export const SINGLEBOOKING_COMPANY_NAME = "Yritysvaraaja Oy";
export const SINGLEBOOKING_COMPANY_BUSINESS_ID = "0000000-0";
// The booker type of a company: "Teen varauksen..." on the customer's reservation page, Asiakastyyppi in the admin UI
export const RESERVEE_TYPE_COMPANY_FI = "Yrityksen puolesta";
export const ADMIN_RESERVEE_TYPE_COMPANY = "Yritys";
export const SINGLEBOOKING_NUMBER_OF_PERSONS = "1";
export const AGEGROUP_OF_PERSONS = "18 - 24";
// The heading of the booking form's list of missing fields
export const FORM_ERRORS_TITLE_FI = "Täytä puuttuvat tiedot";
export const SINGLEBOOKING_PAID_PRICE_NEEDS_TO_BE_HANDLED_VAT_INCL = "Hinta: 40,00 € (sis. alv 25,5 %)";
export const SINGLEBOOKING_PAID_PRICE_VAT_INCL = "Hinta: 40,00 € (sis. alv 25,5 %)";
export const SINGLEBOOKING_SUBVENTED_PRICE_NEEDS_TO_BE_HANDLED_VAT_INCL = "Hinta: 0–30 € (sis. alv 25,5 %)";
export const ALWAYS_REQUESTED_UNIT_PAID_PRICE_VAT_INCL = "Hinta: 40,00 € (sis. alv 25,5 %)";
export const SINGLEBOOKING_NO_PAYMENT = "Hinta: Maksuton";
export const SINGLEBOOKING_PAID_PRICE_CHECKOUT = "40.00€";
export const REASON_FOR_CANCELLATION = "Muu syy";
export const ACCESS_CODE_TXT_BY_CODE = "Pääsy tilaan: Ovikoodi";
export const MYBOOKINGS_H1 = "Omat varaukset";
export const MYBOOKINGS_NO_UPCOMING_FI = "Ei tulevia varauksia";
export const MYBOOKINGS_STATUS_CONFIRMED = "Hyväksytty";
export const MYBOOKINGS_STATUS_REJECTED = "Hylätty";
export const MYBOOKINGS_STATUS_REFUNDED = "Maksu palautettu";
export const MYBOOKINGS_STATUS_PROCESSED = "Käsiteltävänä";
// Also the toast that the reservation's page shows after a cancellation
export const MYBOOKINGS_STATUS_CANCELED = "Varauksesi on peruttu!";
export const IN_RESERVATIONS_STATUS_CANCELED = "Peruttu";
export const MYBOOKINGS_STATUS_PAID_CONFIRMED = "Maksettu";
// The payment status of an approved booking that isn't paid yet, on the customer's reservation page
export const MYBOOKINGS_STATUS_WAITING_FOR_PAYMENT = "Odottaa maksua";
// The link of the reservation page's payment notification, which opens the checkout of an approved booking
export const PAY_RESERVATION_LINK_FI = "Maksa varaus";
export const ADMIN_STATUS_PROCESSED = "Käsittelyssä";
export const RECURRING_BOOKING_NAME = "Kausivaraus (AUTOMAATIO TESTI ÄLÄ POISTA)";
// The count of the selected units in the bar of the round's page, and the shorter count that a phone shows
export const RECURRING_BOOKING_UNIT_COUNT_TEXT = "2 tilaa valittuna";
export const RECURRING_BOOKING_UNIT_COUNT_TEXT_SHORT = "2 tilaa";
export const RECURRING_BOOKING_AGE_GROUP_TEXT = "18 - 24";
export const RECURRING_BOOKING_PURPOSE_TEXT = "Harrastustoiminta, muu";
export const RECURRING_BOOKING_RESERVATION_PER_WEEK = "1";
export const RECURRING_BOOKING_MIN_LENGTH_TEXT = "30 minuuttia";
export const RECURRING_BOOKING_MAX_LENGTH_TEXT = "2 tuntia";
export const RECURRING_BOOKING_TYPE_OF_BOOKING_REQUEST_PRIMARY = "Ensisijaiset aikatoiveet";
export const RECURRING_BOOKING_TYPE_OF_BOOKING_REQUEST_SECONDARY = "Vaihtoehtoiset aikatoiveet";
// The legend of the two radio buttons above, which set the type of the painted and added times
export const RECURRING_BOOKING_TYPE_OF_BOOKING_REQUEST_GROUP = "Valitse aikatoiveen tyyppi";
// The tab of the application's calendar, where the times are painted, and the calendar itself
export const RECURRING_BOOKING_CALENDAR_FI = "Valitse aikatoiveet kalenterista";
// The other tab, with the form that adds times and the list of the selected times
export const RECURRING_BOOKING_FORM_TAB = "Valitse aikatoiveet lomakkeella";
// The select in the calendar's tab, whose unit's opening hours the calendar shows
export const RECURRING_BOOKING_UNIT_SELECT = "Näytä kalenterissa kausivarattavat ajat tilalle";
// The states of the calendar's cells, and the types of the times as the calendar and the error summary name them.
// An unavailable cell is closed in every unit of the application. A cell closed only in the unit shown can be
// painted; the app names it "Ei varattavissa tässä tilassa".
export const RECURRING_BOOKING_FREE_CELL = "Varattavissa tässä tilassa";
export const RECURRING_BOOKING_UNAVAILABLE_CELL = "Ei varattavissa missään hakemukselle valituista tiloista";
export const RECURRING_BOOKING_PRIMARY_TIME = "Ensisijainen toive";
export const RECURRING_BOOKING_SECONDARY_TIME = "Vaihtoehtoinen toive";
// The message in the calendar cell of a 15-minute time, shorter than the 30-minute minimum length
export const RECURRING_BOOKING_TOO_SHORT_15_MIN =
  "Aikatoive (15 minuuttia) on lyhyempi kuin varauksen vähimmäiskesto (30 minuuttia). Pidennä aikatoivetta tai lyhennä hakemuksen edellisessä vaiheessa valittua varauksen vähimmäiskestoa.";
// The form: its selects, its button, and the first word of its status message for an added time
export const RECURRING_BOOKING_FORM_DAY = "Päivä";
export const RECURRING_BOOKING_FORM_FROM = "Alkaa";
export const RECURRING_BOOKING_FORM_TO = "Päättyy";
export const RECURRING_BOOKING_FORM_ADD = "Lisää aika";
export const RECURRING_BOOKING_FORM_ADDED = "Lisätty";
// The form's list of the selected times. For screen readers, an item names its time, its type and its problem, e.g.
// "Torstai 13:00–13:15, ensisijainen, liian lyhyt", and its × button is named "Poista", the time and the type.
export const RECURRING_BOOKING_SELECTED_TIMES = "Valitut ajat";
export const RECURRING_BOOKING_NO_SELECTED_TIMES = "Ei valittuja aikoja.";
export const RECURRING_BOOKING_REMOVE_TIME = "Poista";
export const RECURRING_BOOKING_LIST_PRIMARY = "ensisijainen";
export const RECURRING_BOOKING_LIST_SECONDARY = "vaihtoehtoinen";
export const RECURRING_BOOKING_LIST_TOO_SHORT = "liian lyhyt";
// The weekdays, shortened as the preview page writes them, and in full as the calendar, the form and the lists do
export const RECURRING_BOOKING_WEEKDAYS = [
  ["Ma", "Maanantai"],
  ["Ti", "Tiistai"],
  ["Ke", "Keskiviikko"],
  ["To", "Torstai"],
  ["Pe", "Perjantai"],
  ["La", "Lauantai"],
  ["Su", "Sunnuntai"],
] as const;
// The error summary under the sections that tells why page 2 can't be continued. A section's error is a link with the
// error's title, then the error's text, and under the too short error's text, the times it is about.
export const RECURRING_BOOKING_ERROR_SUMMARY = "Varaustoiveissa on virheitä";
export const RECURRING_BOOKING_NO_TIMES_TITLE = "Ei valittuja aikatoiveita";
export const RECURRING_BOOKING_NO_TIMES_ERROR = "Valitse hakemukseen aikatoiveita";
export const RECURRING_BOOKING_TOO_SHORT_TITLE = "Liian lyhyt aikatoive";
export const RECURRING_BOOKING_TOO_SHORT_TIMES = "Liian lyhyet aikatoiveet:";
export const RECURRING_BOOKING_UNIT_NAME_KESKUSTA =
  "Harakka, piilokoju: KAUSIVARAUS yksikkö Keskusta (AUTOMAATIOTESTI ÄLÄ POISTA)";
export const RECURRING_BOOKING_UNIT_NAME_MALMI =
  "Harakka, piilokoju: KAUSIVARAUS yksikkö Malmi (AUTOMAATIOTESTI ÄLÄ POISTA)";
export const RECURRING_BOOKING_SIZE_OF_GROUP = "5";
export const RECURRING_BOOKING_FIRST_NAME = "Matti";
export const RECURRING_BOOKING_LAST_NAME = "Meikäläinen";
export const RECURRING_BOOKING_STREET_ADDRESS = "Testikatu 123";
export const RECURRING_BOOKING_POST_CODE = "00100";
export const RECURRING_BOOKING_CITY = "Helsinki";
export const RECURRING_BOOKING_PHONE_NUMBER = "+358401234567";
export const RECURRING_BOOKING_EMAIL = "qfaksi@gmail.com";
export const RECURRING_BOOKING_ADDITIONAL_INFO = "Kausivaraus automaatiotestiin";
export const EMPTY_STATE_MESSAGE_RECURRING_APPLICATIONS = "Hakemuksia ei ole.";
// An application whose round's results are sent: the status label of its card in "Omat hakemukset", the card's link to
// the application's page, and the page's tabs of the approved reservations and of the application
export const APPLICATION_STATUS_HANDLED = "Käsitelty";
export const APPLICATION_VIEW = "Näytä";
export const APPLICATION_RESERVATIONS_TAB = "Hyväksytyt varaukset";
export const APPLICATION_TAB = "Hakemus";
// A section of the approved reservations: the end of its count of reservations, the column and the labels of a
// reservation's date and time, the status labels of a reservation that the round couldn't make or the admin denied,
// that the customer cancelled, and that the admin moved to other hours, and a reservation's cancel button
export const APPLICATION_RESERVATION_COUNT = "varausta";
export const APPLICATION_DATE = "Päivämäärä";
export const APPLICATION_TIME = "Kellonaika";
export const APPLICATION_RESERVATION_REJECTED = "Hylätty";
export const APPLICATION_RESERVATION_CANCELLED = "Peruttu";
export const APPLICATION_RESERVATION_MOVED = "Muokattu";
export const APPLICATION_CANCEL_RESERVATION = "Peru";
// Cancelling a section's reservations: the heading of the page that cancels one, the link to the page that cancels all,
// which is that page's heading too, the heading and the accept button of that page's dialog, and the toasts of the
// application's page after a cancel. The count of the cancelled reservations follows the start of the toast of all.
export const APPLICATION_CANCEL_H1 = "Peru varaus";
export const APPLICATION_CANCEL_ALL = "Peru kaikki varaukset";
export const APPLICATION_CANCEL_ALL_DIALOG = "Haluatko varmasti perua kaikki varaukset?";
export const APPLICATION_CANCEL_ALL_ACCEPT = "Peru varaukset";
export const APPLICATION_TOAST_CANCELLED = "Varaus peruttu.";
export const APPLICATION_TOAST_CANCELLED_ALL_START = "Peruttu kaikki";
export const REQUESTED_RESERVATIONS_FI = "Varaustoiveet";
export const SINGLEBOOKING_SUBVENTED_PRICE_ADMIN_SIDE = "30,00 €, hakee subventiota";
export const SINGLEBOOKING_NO_PAYMENT_ADMIN_SIDE = "maksuton, hakee subventiota";
export const SINGLEBOOKING_SUBVENTED_ADMIN_SIDE_AGE_GROUP = "18-24 vuotiaat";
export const DEFAULT_PRICE_ALWAYS_REQUESTED_UNIT = "40,00 €";
// The button of a reservation's calendar, and of a date in the list of its series' dates
export const CALENDAR_CHANGE_TIME_FI = "Muuta aikaa";
export const RESERVATIONS_BY_UNITS_FI = "Varausyksiköittäin";
export const PREFIX_RESERVATIONS_BY_ADMIN_BEHALF_FI = "Puolesta|";
export const ADMIN_BEHALF_FIRSTNAME_FI = "Puolesta";
export const ADMIN_BEHALF_PHONE_FI = "9876543210";
export const ADMIN_REASON_REJECTED = "Varaus on peruttu pyynnöstäsi";
// The deny dialog's refund choice, with the always requested unit's price as a plain number
export const ADMIN_REFUND_CHOICE_ALWAYS_REQUESTED_UNIT = "Palauta maksu 40 €";
export const RESERVATION_TIME_NOT_FREE = "Valitsemasi aika ei ole enää vapaana. Ole hyvä ja valitse uusi aika.";
export const RESERVATION_STATUS_DIALOG = "Palauta käsiteltäväksi";
// The toasts that the admin UI shows after an action
export const ADMIN_TOAST_APPROVED = "Varaus hyväksytty.";
export const ADMIN_TOAST_REJECTED = "Varaus hylätty";
export const ADMIN_TOAST_REJECTED_AND_REFUNDED = "Varaus hylätty ja rahat palautetaan.";
export const ADMIN_TOAST_RETURNED_TO_HANDLING = "Varaus palautettu käsiteltäväksi";
export const ADMIN_TOAST_NEW_TIME_SAVED = "Uusi aika tallennettu";
export const ADMIN_TOAST_ACCESS_CODE_CHANGED = "Ovikoodi vaihdettu";
// The toasts of the reservation unit editor's saves: the first save of a new unit, with the unit's name between the
// start and the end, and a later save. The warning replaces them when the unit is saved but the opening hours service
// (Hauki) isn't updated.
export const ADMIN_TOAST_RESERVATION_UNIT_CREATED_START = "Varausyksikkö";
export const ADMIN_TOAST_RESERVATION_UNIT_CREATED_END = "luotu";
export const ADMIN_TOAST_RESERVATION_UNIT_UPDATED = "Varausyksikön muutokset tallennettu.";
export const ADMIN_TOAST_RESERVATION_UNIT_HAUKI_FAILED =
  "Varausyksikkö tallennettiin, mutta tietoja ei voitu päivittää Aukiolosovellukseen. Tallenna varausyksikkö uudelleen myöhemmin.";
// The button of a unit's page that opens the editor of a new reservation unit, and the editor's heading for it
export const ADMIN_UNIT_CREATE_RESERVATION_UNIT = "Luo uusi varausyksikkö";
export const ADMIN_EDITOR_NEW_HEADING = "Uusi varausyksikkö";
// A section's toggle button is named by its action and the section's heading, e.g. Avaa sisältö "Hinnoittelu"
export const ADMIN_EDITOR_OPEN_SECTION = "Avaa sisältö";
export const ADMIN_EDITOR_CLOSE_SECTION = "Sulje sisältö";
export const ADMIN_EDITOR_SECTION_DESCRIPTION = "Varustelu ja kuvaus";
export const ADMIN_EDITOR_SECTION_SETTINGS = "Varausasetukset";
export const ADMIN_EDITOR_SECTION_PRICING = "Hinnoittelu";
export const ADMIN_EDITOR_SECTION_OPENING_HOURS = "Aukioloajat";
// The link of the opening hours section, which opens the opening hours service (Aukiolosovellus) in a new tab
export const ADMIN_EDITOR_OPENING_HOURS_LINK = "Siirry aukiolosovellukseen";
// The labels of the editor's fields. The access type's section and its select have the same name.
export const ADMIN_EDITOR_KIND = "Varaustyyppi";
export const ADMIN_EDITOR_SPACES = "Tilat";
export const ADMIN_EDITOR_TYPE = "Tilatyyppi";
export const ADMIN_EDITOR_MIN_DURATION = "Varauksen kesto vähintään";
export const ADMIN_EDITOR_MAX_DURATION = "Varauksen kesto enintään";
export const ADMIN_EDITOR_RESERVABLE_FROM = "Varattavissa alkaen";
export const ADMIN_EDITOR_FORM = "Varauslomake";
export const ADMIN_EDITOR_START_INTERVAL = "Varauksen aloitukset";
export const ADMIN_EDITOR_PRICING_TYPE = "Varausyksikön maksullisuus";
export const ADMIN_EDITOR_ACCESS_TYPE = "Pääsy tilaan";
export const ADMIN_EDITOR_ADD_ACCESS_TYPE = "Lisää uusi kulkutapa";
export const ADMIN_EDITOR_SAVE_DRAFT = "Tallenna luonnos";
export const ADMIN_EDITOR_PUBLISH = "Julkaise";
// The status labels of a draft and a published reservation unit
export const ADMIN_EDITOR_DRAFT = "Luonnos";
export const ADMIN_EDITOR_PUBLISHED = "Julkaistu";
// The pricing section of a reservation unit whose price is saved: the checkbox that shows the fields of a new price, the
// group of those fields, the labels of the fields, and the label of the payment type's select
export const ADMIN_EDITOR_CHANGE_PRICING = "Muuta hinnoittelua";
export const ADMIN_EDITOR_NEW_PRICING = "Uusi hinnoittelu";
export const ADMIN_EDITOR_PRICE_BEGINS = "Voimassa alkaen";
export const ADMIN_EDITOR_PRICE = "Verollinen hinta (€)";
export const ADMIN_EDITOR_PRICE_UNIT = "Hinnan yksikkö";
export const ADMIN_EDITOR_TAX_LEVEL = "Alv-kanta";
export const ADMIN_EDITOR_PAYMENT_TYPE = "Maksutapa";
// The material fee of a price: the checkbox that shows the fields of the fee's details, and the labels of the details in
// Finnish, Swedish and English
export const ADMIN_EDITOR_HAS_MATERIAL_FEE = "Varaukseen liittyy materiaalimaksu";
export const ADMIN_EDITOR_MATERIAL_FEE_FI = "Materiaalimaksun tiedot suomeksi";
export const ADMIN_EDITOR_MATERIAL_FEE_SV = "Materiaalimaksun tiedot ruotsiksi";
export const ADMIN_EDITOR_MATERIAL_FEE_EN = "Materiaalimaksun tiedot englanniksi";
// A seasonal application round: the view link of its card on the list of rounds, the list's section of the rounds whose
// results are sent, which has a table instead of cards, and on its page the link to its allocation view, the buttons
// that end its handling and send its results, their dialogs' headings and accept buttons, the button that replaces
// them when the reservations can't be made, and the tab of the made reservations. The send dialog's heading and accept
// button have the send button's name. The round's status shows on its card and its page.
export const ADMIN_ROUND_VIEW = "Näytä";
export const ADMIN_ROUNDS_PREVIOUS = "Edelliset hakukierrokset";
export const ADMIN_ROUND_ALLOCATE = "Jaa vuoroja";
export const ADMIN_ROUND_END_HANDLING = "Päätä käsittely";
export const ADMIN_ROUND_END_HANDLING_DIALOG = "Oletko varma, että haluat päättää käsittelyn";
export const ADMIN_ROUND_END_HANDLING_ACCEPT = "Päätä käsittely ja luo varaukset";
export const ADMIN_ROUND_SEND_RESULTS = "Lähetä varausvahvistukset";
export const ADMIN_ROUND_CREATION_FAILED = "Varausten luonti epäonnistui";
export const ADMIN_ROUND_MADE_RESERVATIONS_TAB = "Varatut vuorot";
export const ADMIN_ROUND_STATUS_IN_ALLOCATION = "Käsittelyssä";
export const ADMIN_ROUND_STATUS_RESULTS_SENT = "Lähetetty";
// The page of a round in allocation: the tabs of the sections that the applicants ask for and of the allocated times,
// and the words after the counts of the lists, e.g. "7 hakemusta". The round's card counts its applications too.
export const ADMIN_ROUND_APPLIED_SECTIONS_TAB = "Haetut vuorot";
export const ADMIN_ROUND_ALLOCATED_TIMES_TAB = "Jaetut vuorot";
export const ADMIN_ROUND_APPLICATION_COUNT = "hakemusta";
export const ADMIN_ROUND_SECTION_COUNT = "vuoroa";
// The status of a section in the tab "Haetut vuorot" while it waits for a time, and when all the reservation units that
// it asks for are rejected
export const ADMIN_SECTION_STATUS_IN_ALLOCATION = "Käsittelyssä";
export const ADMIN_SECTION_STATUS_REJECTED = "Hylätty";
// An application's page: its status while a section waits for a time, and when none does, the buttons that reject the
// whole application and one section, and the buttons that replace them and return a rejected one to handling. Each
// reservation unit that a section asks for has such a button too, and a label when it is rejected.
export const ADMIN_APPLICATION_STATUS_IN_ALLOCATION = "Käsittelyssä";
export const ADMIN_APPLICATION_STATUS_HANDLED = "Käsitelty";
export const ADMIN_APPLICATION_REJECT = "Hylkää koko hakemus";
export const ADMIN_APPLICATION_RETURN = "Palauta koko hakemus";
export const ADMIN_APPLICATION_REJECT_SECTION = "Hylkää kaikki";
export const ADMIN_APPLICATION_RETURN_SECTION = "Palauta kaikki";
export const ADMIN_APPLICATION_REJECT_UNIT = "Hylkää";
export const ADMIN_APPLICATION_RETURN_UNIT = "Palauta";
export const ADMIN_APPLICATION_UNIT_REJECTED = "Hylätty";
// The filters of a round's page and its allocation view, each as the filter's label and an option of it, the button that
// clears the filters, and the button that shows the rest of the allocation view's filters
export const ADMIN_FILTER_NONPROFITS = ["Asiakastyyppi", "Yhdistys"] as const;
export const ADMIN_FILTER_IN_ALLOCATION = ["Käsittelyn vaihe", "Käsittelyssä"] as const;
export const ADMIN_FILTER_REJECTED = ["Käsittelyn vaihe", "Hylätty"] as const;
export const ADMIN_FILTER_TUESDAY = ["Viikonpäivä", "Tiistai"] as const;
export const ADMIN_FILTER_AGES_9_TO_12 = ["Ikäryhmä", "9 - 12"] as const;
export const ADMIN_FILTER_SECONDARY_TIMES = ["Aikatoive", "Muut aikatoiveet"] as const;
export const ADMIN_FILTERS_CLEAR = "Tyhjennä hakuehdot";
export const ADMIN_FILTERS_SHOW_MORE = "Näytä lisää suodattimia";
// The allocation view: the count above its sections when no filter leaves any out (its end, which is the same for every
// number, and two whole counts), the button that clears its filters, the lists of the sections that wait for a time and
// of the sections that have got all their times, the selects of the form that picks the time, the button that gives a
// 2-hour time to the section that asks for it, the button that removes a section's time, and the ends of the calendar
// cell names of a time that is allocated in the reservation unit and of a time that an allocation in a linked unit
// blocks. The toasts of an allocation and of its removal have the section's name in quotes between the start and the
// end.
export const ADMIN_ALLOCATION_ALL_SHOWN = "tulosta näytetty";
export const ADMIN_ALLOCATION_ALL_5_SHOWN = "Kaikki 5 tulosta näytetty";
export const ADMIN_ALLOCATION_ALL_1_SHOWN = "Kaikki 1 tulosta näytetty";
export const ADMIN_ALLOCATION_CLEAR_FILTERS = "Tyhjennä suodattimet";
export const ADMIN_ALLOCATION_LIST_IN_ALLOCATION = "Käsittelyssä";
export const ADMIN_ALLOCATION_LIST_ALLOCATED = "Vuoron saaneet";
export const ADMIN_ALLOCATION_WEEKDAY = "Viikonpäivä";
export const ADMIN_ALLOCATION_BEGINS = "Aloitusaika";
export const ADMIN_ALLOCATION_ENDS = "Päättymisaika";
export const ADMIN_ALLOCATION_ACCEPT_2_HOURS = "Jaa 2 t vuoro";
export const ADMIN_ALLOCATION_REMOVE = "Poista";
export const ADMIN_ALLOCATION_ALLOCATED = "Jaettu vuoro";
export const ADMIN_ALLOCATION_BLOCKED = "Estynyt, aika on jo jaettu";
export const ADMIN_TOAST_ALLOCATING_START = "Vuoroa varaukselle";
export const ADMIN_TOAST_ALLOCATING_END = "jaetaan.";
export const ADMIN_TOAST_ALLOCATION_REMOVED_START = "Vuoro";
export const ADMIN_TOAST_ALLOCATION_REMOVED_END = "poistettu";
// A handled round's tab of the dates that the round couldn't reserve, and the reason of a date that another reservation
// had. A reservation's page lists the dates of its series, with the same label for such a date, and labels for a denied
// and a cancelled reservation.
export const ADMIN_ROUND_REJECTED_DATES_TAB = "Hylätyt ajankohdat";
export const ADMIN_ROUND_DATE_NOT_AVAILABLE = "Ei saatavilla";
export const ADMIN_SERIES_DATE_DENIED = "Hylätty";
export const ADMIN_SERIES_DATE_CANCELLED = "Peruttu";
// The changes to a series on a reservation's page: the button that denies a date, the button above the list that adds
// one, and the link to the page that changes the time of the whole series, with that page's save button and the start
// of its toast. The toast ends with the unit's name.
export const ADMIN_SERIES_DENY_DATE = "Hylkää";
export const ADMIN_SERIES_ADD_DATE = "Lisää uusi varaus";
export const ADMIN_SERIES_CHANGE_TIME = "Muokkaa ajankohtaa";
export const ADMIN_SERIES_CHANGE_TIME_ACCEPT = "Luo varaukset";
export const ADMIN_TOAST_SERIES_CHANGED_START = "Varaus tehty kohteeseen";
// The opening hours service (Aukiolosovellus): the name of a new opening period's group of weekdays (ma–pe), the labels
// of its fields, the labels of a time field's hours and minutes, and the toast after a save
export const OPENING_HOURS_WEEKDAYS = "Maanantai-Perjantai aukioloajat";
export const OPENING_HOURS_TYPE = "Aukiolon tyyppi";
export const OPENING_HOURS_START = "Alkaa klo";
export const OPENING_HOURS_END = "Päättyy klo";
export const OPENING_HOURS_HOURS = "tunnit";
export const OPENING_HOURS_MINUTES = "minuutit";
export const OPENING_HOURS_SAVED = "Aukiolon tallennus onnistui";
// The opening hours service: the label of a closed exception day's radio when the end date isn't after the start date,
// and the toast after an exception day is saved
export const OPENING_HOURS_CLOSED_WHOLE_DAY = "Suljettu koko päivän";
export const OPENING_HOURS_EXCEPTION_SAVED = "Poikkeavan päivän aukiolon lisääminen onnistui";
// The reservation unit that the admin creates. Its name has a time stamp and a random letter and number between the
// start and the end.
export const NEW_RESERVATION_UNIT_NAME = "Uusi yksikkö";
export const NEW_RESERVATION_UNIT_NAME_END = "(AUTOMAATIOTESTI ÄLÄ POISTA)";
export const NEW_RESERVATION_UNIT_KIND = "Vain yksittäisvaraus";
export const NEW_RESERVATION_UNIT_TYPE = "Kokoustila";
export const NEW_RESERVATION_UNIT_DESCRIPTION = "Ylläpitäjän luoma varausyksikkö.";
export const NEW_RESERVATION_UNIT_MIN_DURATION = "60 minuuttia";
export const NEW_RESERVATION_UNIT_MAX_DURATION = "2 tuntia";
export const NEW_RESERVATION_UNIT_RESERVABLE_FROM = "3 kk";
export const NEW_RESERVATION_UNIT_FORM = "Lomake 1: Vain yhteystiedot";
export const NEW_RESERVATION_UNIT_PRICING = "Maksuton";
export const NEW_RESERVATION_UNIT_ACCESS_TYPE = "Suora pääsy";
// The new reservation unit's opening hours on weekdays. Varaamo makes free times only from the types of opening hours
// that allow bookings, like Varauksella, and not from Auki.
export const NEW_RESERVATION_UNIT_OPENING_HOURS_TYPE = "Varauksella";
export const NEW_RESERVATION_UNIT_OPENS = "09:00";
export const NEW_RESERVATION_UNIT_CLOSES = "22:00";
// The persons of the new reservation unit, which are its space's
export const NEW_RESERVATION_UNIT_PERSONS = "10 henkilöä";
// The changed reservation settings: the durations, how often a booking can start, how far ahead a booking can be made,
// the days before the start when booking ends, and the bookings a customer can have
export const CHANGED_SETTINGS_MIN_DURATION = "30 minuuttia";
export const CHANGED_SETTINGS_MAX_DURATION = "90 minuuttia";
export const CHANGED_SETTINGS_START_INTERVAL = "30 min välein";
export const CHANGED_SETTINGS_RESERVABLE_FROM = "2 vko";
export const CHANGED_SETTINGS_DAYS_BEFORE = "2";
export const CHANGED_SETTINGS_MAX_RESERVATIONS = "2";
// What the customer sees of the changed settings: the durations in the unit page's header, the sentences of "Varauksen
// tiedot", and the durations of the quick reservation
export const CHANGED_SETTINGS_HEADER_DURATION = "30 min - 1 t 30 min varaus";
export const CHANGED_SETTINGS_RESERVATION_INFO = [
  "Voit tehdä varauksen aikaisintaan 2 viikkoa etukäteen ja viimeistään 2 päivää etukäteen.",
  "Varauksen keston tulee olla välillä 30 min–1 t 30 min.",
  "Sinulla voi olla samanaikaisesti enintään 2 varausta.",
];
export const CHANGED_SETTINGS_DURATIONS = ["30 min", "60 min", "90 min"];
// The new price that begins on a later day: paid, 20 € an hour with the general tax rate, and paid on site
export const FUTURE_PRICE_PRICING = "Maksullinen";
export const FUTURE_PRICE_AMOUNT = "20";
export const FUTURE_PRICE_UNIT = "Per tunti";
export const FUTURE_PRICE_TAX_LEVEL = "Yleinen (25,5 %)";
export const FUTURE_PRICE_PAYMENT_TYPE = "Maksu paikan päällä";
// What the customer sees of the new price from its first day on: the search card's price, and the price of a free time
// of 60 minutes, the shortest booking, in the quick reservation and under the calendar
export const FUTURE_PRICE_SEARCH_CARD = "20,00 €/tunti";
export const FUTURE_PRICE_OF_A_FREE_TIME = "Hinta: 20,00 €";
// The new price with changes: 40 € an hour with the reduced tax rate, and a material fee with its details. The pricing
// type, the unit and the payment type are the new price's.
export const CHANGED_FUTURE_PRICE_AMOUNT = "40";
export const CHANGED_FUTURE_PRICE_TAX_LEVEL = "Alennettu (13,5 %)";
export const CHANGED_FUTURE_PRICE_MATERIAL_FEE = "Materiaalit 10 € / varaus";
// What the customer sees of the changed price from its first day on, in the same places as the new price's. A price with
// a material fee ends with "+ materiaalimaksu".
export const CHANGED_FUTURE_PRICE_SEARCH_CARD = "40,00 €/tunti + materiaalimaksu";
export const CHANGED_FUTURE_PRICE_OF_A_FREE_TIME = "Hinta: 40,00 € + materiaalimaksu";
// The price of the free time on the booking page, with the tax rate of the booking's price before the material fee
export const CHANGED_FUTURE_PRICE_VAT_INCL = "Hinta: 40,00 € (sis. alv 13,5 %) + materiaalimaksu";
// The search: the tag of a result card whose unit is closed on all the searched days, and the text when nothing is found
export const SEARCH_CARD_CLOSED = "Suljettu";
export const SEARCH_NO_RESULTS = "Ei hakutuloksia";
export const CONFIRMATION_AND_RECEIPT_TEXT_IN_MAIL = "Tilausvahvistus ja kuitti";
export const CONFIRMATION_TEXT_IN_MAIL = "Olet tehnyt uuden varauksen.";
export const CANCELLATION_TEXT_IN_MAIL = "Varauksesi on peruttu";
export const CANCELLATION_AND_REFUND_TEXT_IN_MAIL = "Vahvistus ja kuitti maksun palautuksesta";
// The emails about a booking that requires handling: sent for handling, denied, and approved with a price to pay
export const REQUIRES_HANDLING_SUBJECT_IN_MAIL = "Varauksesi odottaa käsittelyä";
export const REQUIRES_HANDLING_TEXT_IN_MAIL = "Olet tehnyt alustavan varauksen.";
export const DENIED_SUBJECT_IN_MAIL = "Valitettavasti varaustasi ei voida vahvistaa";
export const DENIED_REASON_IN_MAIL = `Syy: ${ADMIN_REASON_REJECTED}`;
export const REQUIRES_PAYMENT_SUBJECT_IN_MAIL = "Varauksesi on vahvistettu, maksa varaus verkossa";
export const PAYMENT_DUE_DATE_IN_MAIL = "Määräaika:";
export const PAY_LINK_TEXT_IN_MAIL = "Maksa varaus Varaamossa:";
// The price without its tax rate, so the check doesn't depend on how an email writes the rate
export const ALWAYS_REQUESTED_UNIT_PRICE_IN_MAIL = "Hinta: 40,00 €";
// An email about a company's booking greets the company
export const COMPANY_GREETING_IN_MAIL = `Hei ${SINGLEBOOKING_COMPANY_NAME},`;
export const COOKIETEXT = "Hyväksy vain välttämättömät evästeet";
