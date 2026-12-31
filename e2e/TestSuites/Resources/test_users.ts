/**
 * The test users of the parallel runs. A test's data set tag picks its set (TestSuites/test-data.ts), and one test at a
 * time uses a set. In sequential mode (FORCE_SINGLE_USER=True or one worker, like the notification suite's run) and in
 * tests without a data set tag, the tests use the shared users of serial_users.ts instead. A test tagged
 * `@own-users-in-sequential-mode` keeps its set's users in sequential mode too, because its data belongs to them or it
 * checks what their role shows.
 */
import { ROBOT_EMAIL } from "./variables";

/** The device of a customer project: it picks the user of a customer data set and the copies of the units */
export const PLATFORMS = ["desktop", "android", "iphone"] as const;
export type Platform = (typeof PLATFORMS)[number];

export interface Person {
  email: string;
  firstName: string;
  lastName: string;
  fullName: string;
  hetu: string;
}

/** The customer who books */
export interface User extends Person {
  phone: string;
  password: string;
}

/** The admin of the admin UI */
export interface Admin extends Person {
  password: string;
}

/** The Django admin of the permission tests, and the admin whose permissions they change */
export interface DjangoUser extends Person {
  djangoUsername: string;
}

/** An admin test's users: the admin, or in a permission test the Django admin and the admin whose permissions change */
export interface AdminDataSet {
  admin?: Admin;
  djangoAdmin?: DjangoUser;
  permissionTarget?: DjangoUser;
}

/**
 * A test where a customer books and an admin handles the booking, where an admin changes what a customer sees, or where
 * a customer cancels and an admin sees it
 */
export interface CombinedDataSet {
  /** The customer who logs in. A test whose customer doesn't log in has none */
  user?: User;
  admin: Admin;
}

/**
 * The customer data sets. A test has a `@user-data-set-N` tag, and the platform of the project that runs it picks the
 * set's user, so one test serves the desktop and the phones, each with a user of its own. A test that runs on a
 * platform the set has no user for fails.
 */
export const USER_DATA_SETS: Record<string, Partial<Record<Platform, User>>> = {
  // TEST: "User logs in and out with suomi_fi"
  // DESCRIPTION: Basic login/logout smoke test
  "user-data-set-0": {
    desktop: {
      // Old email: qfaksi+ande@gmail.com
      // Django username: u-5ubvcxgrxzdf5nj7y4sbjnvyeq
      email: ROBOT_EMAIL,
      hetu: "180674-907T",
      phone: "+35840123654",
      firstName: "Ande",
      lastName: "AutomaatioTesteri",
      fullName: "Ande AutomaatioTesteri",
      password: "AutomaatioTesteri",
    },
    android: {
      // Old email: qfaksi+anna@gmail.com
      // Django username: u-ie2b7oqmcvdhjd456rcm7x7tuy
      email: ROBOT_EMAIL,
      hetu: "050576-932R",
      phone: "+35840123673",
      firstName: "Anna",
      lastName: "Korhonen",
      fullName: "Anna Korhonen",
      password: "Korhonen",
    },
    iphone: {
      // Old email: qfaksi+tuula@gmail.com
      // Django username: u-buahccmtg5dedcvalbogbmiktq
      email: ROBOT_EMAIL,
      hetu: "180685-934T",
      phone: "+35840123679",
      firstName: "Tuula",
      lastName: "Aaltonen",
      fullName: "Tuula Aaltonen",
      password: "Aaltonen",
    },
  },
  // TEST: "User can make free single booking and modifies it"
  // DESCRIPTION: Free booking creation, modification, and cancellation
  "user-data-set-1": {
    desktop: {
      // Old email: qfaksi+mikael@gmail.com
      // Django username: u-os5gt6upb5echkmmocu6g2ujr4
      email: ROBOT_EMAIL,
      hetu: "150382-901W",
      phone: "+35840123655",
      firstName: "Mikael",
      lastName: "Virtanen",
      fullName: "Mikael Virtanen",
      password: "Virtanen",
    },
    android: {
      // Old email: qfaksi+mari@gmail.com
      // Django username: u-ggoljyfcwbf27i53qwzjq55rya
      email: ROBOT_EMAIL,
      hetu: "240189-938D",
      phone: "+35840123674",
      firstName: "Mari",
      lastName: "Leppänen",
      fullName: "Mari Leppänen",
      password: "Leppänen",
    },
    iphone: {
      // Old email: qfaksi+merja@gmail.com
      // Django username: u-d7wshr3wqrfsdjcyprfvklq3lu
      email: ROBOT_EMAIL,
      hetu: "250792-936H",
      phone: "+35840123680",
      firstName: "Merja",
      lastName: "Kangas",
      fullName: "Merja Kangas",
      password: "Kangas",
    },
  },
  // TEST: "User can create non-cancelable booking"
  // DESCRIPTION: Non-cancelable booking test
  "user-data-set-2": {
    desktop: {
      // Old email: qfaksi+jukka@gmail.com
      // Django username: u-3fvnhmmwe5hg7alebt4caji7zi
      email: ROBOT_EMAIL,
      hetu: "220990-903Y",
      phone: "+35840123656",
      firstName: "Jukka",
      lastName: "Korhonen",
      fullName: "Jukka Korhonen",
      password: "Korhonen",
    },
  },
  // TEST: "User can make paid single booking with interrupted checkout"
  // DESCRIPTION: Paid booking with payment interruption
  "user-data-set-3": {
    desktop: {
      // Old email: qfaksi+petri@gmail.com
      // Django username: u-754c5vvdzzbk5jgsjfh5hcfzc4
      email: ROBOT_EMAIL,
      hetu: "070785-905A",
      phone: "+35840123657",
      firstName: "Petri",
      lastName: "Makinen",
      fullName: "Petri Makinen",
      password: "Makinen",
    },
    android: {
      // Old email: qfaksi+kaisa@gmail.com
      // Django username: u-xabra2s6gbgf5nh7ss46gbsblq
      email: ROBOT_EMAIL,
      hetu: "121287-938M",
      phone: "+35840123676",
      firstName: "Kaisa",
      lastName: "Rantanen",
      fullName: "Kaisa Rantanen",
      password: "Rantanen",
    },
    iphone: {
      // Old email: qfaksi+seija@gmail.com
      // Django username: u-a73qe2rmajavvmpb2kvwdcjajq
      email: ROBOT_EMAIL,
      hetu: "141279-932S",
      phone: "+35840123682",
      firstName: "Seija",
      lastName: "Mäenpää",
      fullName: "Seija Mäenpää",
      password: "Mäenpää",
    },
  },
  // TEST: "User can make paid single booking"
  // DESCRIPTION: Standard paid booking with email verification
  "user-data-set-4": {
    desktop: {
      // Old email: qfaksi+antti@gmail.com
      // Django username: u-4ghz53zzivd4bnpo6x7ef57q4q
      email: ROBOT_EMAIL,
      hetu: "111276-907U",
      phone: "+35840123658",
      firstName: "Antti",
      lastName: "Nieminen",
      fullName: "Antti Nieminen",
      password: "Nieminen",
    },
    android: {
      // Old email: qfaksi+elina@gmail.com
      // Django username: u-3ubdbnexc5cotcl623jagjbzni
      email: ROBOT_EMAIL,
      hetu: "131188-936A",
      phone: "+35840123661",
      firstName: "Elina",
      lastName: "Laine",
      fullName: "Elina Laine",
      password: "Laine",
    },
    iphone: {
      // Old email: qfaksi+helena@gmail.com
      // Django username: u-b6phfq5wmbcjljuqoveb3mqsni
      email: ROBOT_EMAIL,
      hetu: "081184-938K",
      phone: "+35840123681",
      firstName: "Helena",
      lastName: "Hiltunen",
      fullName: "Helena Hiltunen",
      password: "Hiltunen",
    },
  },
  // TEST: "User can make subvented single booking that requires handling"
  // DESCRIPTION: Subvented booking requiring manual handling
  "user-data-set-5": {
    desktop: {
      // Old email: qfaksi+matti@gmail.com
      // Django username: u-crag6mljcfgtthi4y2eflvmk4i
      email: ROBOT_EMAIL,
      hetu: "040689-907H",
      phone: "+35840123659",
      firstName: "Matti",
      lastName: "Mäkelä",
      fullName: "Matti Mäkelä",
      password: "Mäkelä",
    },
    android: {
      // Old email: qfaksi+riitta@gmail.com
      // Django username: u-lj6ejffcxbcn3j6lnpjjz2x5oe
      email: ROBOT_EMAIL,
      hetu: "300474-932P",
      phone: "+35840123678",
      firstName: "Riitta",
      lastName: "Lindström",
      fullName: "Riitta Lindström",
      password: "Lindström",
    },
    iphone: {
      // Old email: qfaksi+liisa@gmail.com
      // Django username: u-jtvjms5shnhpbplyknv7jcac4q
      email: ROBOT_EMAIL,
      hetu: "070591-934B",
      phone: "+35840123684",
      firstName: "Liisa",
      lastName: "Koivisto",
      fullName: "Liisa Koivisto",
      password: "Koivisto",
    },
  },
  // TEST: "User can make booking that requires handling"
  // DESCRIPTION: Mobile Android booking requiring handling
  "user-data-set-6": {
    android: {
      // Old email: qfaksi+ulla@gmail.com
      // Django username: u-fxwut2vtubfuxpnmbqdjpqmwou
      email: ROBOT_EMAIL,
      hetu: "030888-932N",
      phone: "+35840123677",
      firstName: "Ulla",
      lastName: "Hakala",
      fullName: "Ulla Hakala",
      password: "Hakala",
    },
    iphone: {
      // Old email: qfaksi+maija@gmail.com
      // Django username: u-bqawevrs2vbhniuprp3wdfv2gu
      email: ROBOT_EMAIL,
      hetu: "230986-934L",
      phone: "+35840123683",
      firstName: "Maija",
      lastName: "Peltonen",
      fullName: "Maija Peltonen",
      password: "Peltonen",
    },
  },
  // TEST: "User checks that reserved time is not available anymore"
  // DESCRIPTION: Time availability verification test
  "user-data-set-7": {
    desktop: {
      // Old email: qfaksi+sanna@gmail.com
      // Django username: u-eplnxl7s3baungvx4cvjsjb6ge
      email: ROBOT_EMAIL,
      hetu: "250592-934X",
      phone: "+35840123660",
      firstName: "Sanna",
      lastName: "Hämäläinen",
      fullName: "Sanna Hämäläinen",
      password: "Hämäläinen",
    },
  },
  // TEST: "User checks that there are not current dates in the past bookings"
  // DESCRIPTION: Past bookings validation
  "user-data-set-8": {
    desktop: {
      // Old email: qfaksi+paivi@gmail.com
      // Django username: u-uslsa3ewcvcmbcfyub5b26lfmu
      email: ROBOT_EMAIL,
      hetu: "160691-936L",
      phone: "+35840123675",
      firstName: "Päivi",
      lastName: "Mustonen",
      fullName: "Päivi Mustonen",
      password: "Mustonen",
    },
  },
  // TEST: "User can make free single booking and check info from downloaded calendar file"
  // DESCRIPTION: Calendar file download and verification
  "user-data-set-9": {
    desktop: {
      // Old email: qfaksi+kirsi@gmail.com
      // Django username: u-3zqtvhpzhbevrdcej7prbobe2i
      email: ROBOT_EMAIL,
      hetu: "030679-938F",
      phone: "+35840123662",
      firstName: "Kirsi",
      lastName: "Heikkinen",
      fullName: "Kirsi Heikkinen",
      password: "Heikkinen",
    },
  },
  // TEST: "Check emails from reservations"
  // DESCRIPTION: Email verification for reservation workflows
  "user-data-set-10": {
    desktop: {
      // Old email: qfaksi+marja@gmail.com
      // Django username: u-lelgrutpxffxra7r6z7cmc5ksu
      email: ROBOT_EMAIL,
      hetu: "290384-932W",
      phone: "+35840123663",
      firstName: "Marja",
      lastName: "Koskinen",
      fullName: "Marja Koskinen",
      password: "Koskinen",
    },
  },
  // TEST: "User makes recurring reservation"
  // DESCRIPTION: Recurring reservation application
  "user-data-set-11": {
    desktop: {
      // Old email: qfaksi+tiina@gmail.com
      // Django username: u-n76joq6monajzlqxzoff4ore4i
      email: ROBOT_EMAIL,
      hetu: "180293-934P",
      phone: "+35840123664",
      firstName: "Tiina",
      lastName: "Järvinen",
      fullName: "Tiina Järvinen",
      password: "Järvinen",
    },
    android: {
      // Old email: qfaksi+koskinen@gmail.com
      // Django username: u-xdw4u565yrhephhjenlzibbffi
      email: ROBOT_EMAIL,
      hetu: "180892-936M",
      phone: "+35840123688",
      firstName: "Antti",
      lastName: "Koskinen",
      fullName: "Antti Koskinen",
      password: "Koskinen",
    },
    iphone: {
      // Old email: qfaksi+sarilehtonen@gmail.com
      // Django username: u-zi5plspzfbhs3oyv2as6bu5fqa
      email: ROBOT_EMAIL,
      hetu: "140395-936K",
      phone: "+35840123689",
      firstName: "Sari",
      lastName: "Lehtonen",
      fullName: "Sari Lehtonen",
      password: "Lehtonen",
    },
  },
  // TEST: "User checks that a booking blocks the same time in the linked unit"
  // DESCRIPTION: Time blocking between linked units
  "user-data-set-12": {
    desktop: {
      // Old email: qfaksi+lauraheinonen@gmail.com
      // Django username: u-zr35aouiz5fs3guh4g3apqcwvq
      email: ROBOT_EMAIL,
      hetu: "170791-938B",
      phone: "+35840123690",
      firstName: "Laura",
      lastName: "Heinonen",
      fullName: "Laura Heinonen",
      password: "Heinonen",
    },
  },
  // TEST: "User checks the seasonal reservations of a handled application"
  // DESCRIPTION: The approved seasonal reservations of an application whose results are sent, with a rejected date
  // NOTE: The applications of the handled seasonal application round are his (set in data setup phase)
  "user-data-set-13": {
    desktop: {
      // Old email: qfaksi+juha@gmail.com
      // Django username: u-inuxeh7p4jaohbnbfzmpqxrpxy
      email: ROBOT_EMAIL,
      hetu: "220978-907U",
      phone: "+35840123691",
      firstName: "Juha",
      lastName: "Heikkinen",
      fullName: "Juha Heikkinen",
      password: "Heikkinen",
    },
  },
};

/** The admin data sets, by their `@admin-test-data-set-N` tag */
export const ADMIN_DATA_SETS: Record<string, AdminDataSet> = {
  // TEST: "Admin logs in with suomi_fi"
  // DESCRIPTION: Admin login verification
  "admin-test-data-set-0": {
    admin: {
      // Old email: qfaksi+tirehtoori@gmail.com
      // Django username: u-j7tps34mlvhzhkr4zgq5hltxhu
      email: ROBOT_EMAIL,
      hetu: "120869-9332",
      firstName: "Tirehtoori",
      lastName: "Tötterstrom",
      fullName: "Tirehtoori Tötterstrom",
      password: "Tötterstrom",
    },
  },
  // TEST: "Admin verifies all reservation types and verifies no unavailable reservations exist"
  // DESCRIPTION: Admin reservation verification
  "admin-test-data-set-1": {
    admin: {
      // Old email: qfaksi+pekka@gmail.com
      // Django username: u-smv3dohm6jhf5dt2fpvpqvsitu
      email: ROBOT_EMAIL,
      hetu: "220685-934K",
      firstName: "Pekka",
      lastName: "Virtanen",
      fullName: "Pekka Virtanen",
      password: "Virtanen",
    },
  },
  // TEST: "Admin checks permissions" (Tests_admin_desktop_FI.spec.ts)
  // DESCRIPTION: Django admin modifies admin user's permissions to notification manager role
  "admin-test-data-set-2": {
    // Django admin who performs the permission changes
    // NOTE: Password is read from DJANGO_ADMIN_PASSWORD environment variable
    djangoAdmin: {
      // Old email: qfaksi+kari@gmail.com
      email: ROBOT_EMAIL,
      hetu: "150875-9345",
      firstName: "Kari",
      lastName: "Kekkonen",
      fullName: "Kari Kekkonen",
      djangoUsername: "u-synoynteknhu5f4oky5komlxz4",
    },
    // Permission target admin - the admin whose permissions are being modified
    permissionTarget: {
      email: "qfaksi+marika@gmail.com",
      hetu: "140785-932R",
      firstName: "Marika",
      lastName: "Salminen",
      fullName: "Marika Salminen",
      djangoUsername: "u-ftm3qi35knfdxoysmn24qpz3ce",
    },
  },
  // TEST: "Admin checks unit permissions" (Tests_admin_desktop_FI.spec.ts)
  // DESCRIPTION: Django admin modifies admin user's unit permissions
  "admin-test-data-set-3": {
    // Django admin who performs the permission changes
    // NOTE: Password is read from DJANGO_ADMIN_PASSWORD environment variable
    djangoAdmin: {
      // Old email: qfaksi+ari@gmail.com
      email: ROBOT_EMAIL,
      hetu: "190684-907F",
      firstName: "Ari",
      lastName: "Laine",
      fullName: "Ari Laine",
      djangoUsername: "u-6gyudis5vrex7eoyoofsyg7e7m",
    },
    // Permission target admin - the admin whose permissions are being modified
    // NOTE: This user must have unit permissions set by default (set in data setup phase)
    permissionTarget: {
      email: "qfaksi+niko@gmail.com",
      hetu: "150785-907H",
      firstName: "Niko",
      lastName: "Selänne",
      fullName: "Niko Selänne",
      djangoUsername: "u-hzt64qcjsbb2lnmk7li7tqc4ve",
    },
  },
  // TEST: "Admin checks group unit permissions" (Tests_admin_desktop_FI.spec.ts)
  // DESCRIPTION: Django admin modifies admin user's unit group permissions
  "admin-test-data-set-4": {
    // Django admin who performs the permission changes
    // NOTE: Password is read from DJANGO_ADMIN_PASSWORD environment variable
    djangoAdmin: {
      // Old email: qfaksi+nieminen@gmail.com
      email: ROBOT_EMAIL,
      hetu: "160776-934M",
      firstName: "Timo",
      lastName: "Nieminen",
      fullName: "Timo Nieminen",
      djangoUsername: "u-ztjwmkfnabdghga73muxgh7bua",
    },
    // Permission target admin - the admin whose permissions are being modified
    // NOTE: This user must have unit permissions set by default (set in data setup phase)
    permissionTarget: {
      email: "qfaksi+mikko@gmail.com",
      hetu: "200685-907K",
      firstName: "Mikko",
      lastName: "Mäkinen",
      fullName: "Mikko Mäkinen",
      djangoUsername: "u-lloau4zl65c3lpbpgamxa3edoa",
    },
  },
  // TEST: "Admin allocates a paid seasonal application round, ends its handling and sends the results"
  // DESCRIPTION: Handling of a paid seasonal application round
  // NOTE: The admin's only permission is a handler role in the unit "Harakka, piilokoju" (set in data setup phase)
  "admin-test-data-set-5": {
    admin: {
      // Old email: qfaksi+johanna@gmail.com
      // Django username: u-g4he4jzpobhzrfulqgxslzph2m
      email: ROBOT_EMAIL,
      hetu: "140381-936J",
      firstName: "Johanna",
      lastName: "Laaksonen",
      fullName: "Johanna Laaksonen",
      password: "Laaksonen",
    },
  },
  // TEST: "Admin checks the made reservations and the rejected dates of a handled application round"
  // DESCRIPTION: The made reservations and the rejected dates of a seasonal application round whose results are sent
  // NOTE: The admin's only permission is a handler role in the unit "Harakka, piilokoju" (set in data setup phase)
  "admin-test-data-set-6": {
    admin: {
      // Old email: qfaksi+johanna@gmail.com
      // Django username: u-g4he4jzpobhzrfulqgxslzph2m
      // NOTE: Also the admin of admin-test-data-set-5. That test handles another round and this one only reads, so the
      // two tests can run at the same time.
      email: ROBOT_EMAIL,
      hetu: "140381-936J",
      firstName: "Johanna",
      lastName: "Laaksonen",
      fullName: "Johanna Laaksonen",
      password: "Laaksonen",
    },
  },
  // TEST: "Admin of one unit sees and filters only the applications of that unit in a seasonal application round"
  // DESCRIPTION: The lists and the filters of a seasonal application round in allocation, for a handler of one unit
  // NOTE: The admin's only permission is a handler role in the unit "Harakka, piilokoju" (set in data setup phase)
  "admin-test-data-set-7": {
    admin: {
      // Old email: qfaksi+johanna@gmail.com
      // Django username: u-g4he4jzpobhzrfulqgxslzph2m
      // NOTE: Also the admin of admin-test-data-set-5, admin-test-data-set-6 and combined-test-data-set-6 to
      // combined-test-data-set-9. No test changes this test's round, so the tests can run at the same time.
      email: ROBOT_EMAIL,
      hetu: "140381-936J",
      firstName: "Johanna",
      lastName: "Laaksonen",
      fullName: "Johanna Laaksonen",
      password: "Laaksonen",
    },
  },
  // TEST: "Admin filters the sections in the allocation view of a seasonal application round"
  // DESCRIPTION: The filters of the allocation view of a seasonal application round
  // NOTE: The admin's only permission is a handler role in the unit "Harakka, piilokoju" (set in data setup phase)
  "admin-test-data-set-8": {
    admin: {
      // Old email: qfaksi+johanna@gmail.com
      // Django username: u-g4he4jzpobhzrfulqgxslzph2m
      // NOTE: Also the admin of admin-test-data-set-5 to admin-test-data-set-7 and combined-test-data-set-6 to
      // combined-test-data-set-9. No test changes this test's round, so the tests can run at the same time.
      email: ROBOT_EMAIL,
      hetu: "140381-936J",
      firstName: "Johanna",
      lastName: "Laaksonen",
      fullName: "Johanna Laaksonen",
      password: "Laaksonen",
    },
  },
  // TEST: "Admin cannot allocate a time that is already allocated in the same or a linked reservation unit"
  // DESCRIPTION: Allocated and blocked times in the allocation view of a seasonal application round
  // NOTE: The admin's only permission is a handler role in the unit "Harakka, piilokoju" (set in data setup phase)
  "admin-test-data-set-9": {
    admin: {
      // Old email: qfaksi+johanna@gmail.com
      // Django username: u-g4he4jzpobhzrfulqgxslzph2m
      // NOTE: Also the admin of admin-test-data-set-5 to admin-test-data-set-8 and combined-test-data-set-6 to
      // combined-test-data-set-9. No test changes this test's round, so the tests can run at the same time.
      email: ROBOT_EMAIL,
      hetu: "140381-936J",
      firstName: "Johanna",
      lastName: "Laaksonen",
      fullName: "Johanna Laaksonen",
      password: "Laaksonen",
    },
  },
  // TEST: "Admin rejects a section and a whole seasonal application, and returns them to handling"
  // DESCRIPTION: Rejecting and returning on the page of an application whose round is in allocation
  // NOTE: The admin's only permission is a handler role in the unit "Harakka, piilokoju" (set in data setup phase)
  "admin-test-data-set-10": {
    admin: {
      // Old email: qfaksi+johanna@gmail.com
      // Django username: u-g4he4jzpobhzrfulqgxslzph2m
      // NOTE: Also the admin of admin-test-data-set-5 to admin-test-data-set-9 and combined-test-data-set-6 to
      // combined-test-data-set-9. No other test changes this test's application, so the tests can run at the same time.
      email: ROBOT_EMAIL,
      hetu: "140381-936J",
      firstName: "Johanna",
      lastName: "Laaksonen",
      fullName: "Johanna Laaksonen",
      password: "Laaksonen",
    },
  },
  // TEST: "Admin removes an allocated time of a seasonal application round and allocates it again"
  // DESCRIPTION: Removing and making an allocation in the allocation view of a seasonal application round
  // NOTE: The admin's only permission is a handler role in the unit "Harakka, piilokoju" (set in data setup phase)
  "admin-test-data-set-11": {
    admin: {
      // Old email: qfaksi+johanna@gmail.com
      // Django username: u-g4he4jzpobhzrfulqgxslzph2m
      // NOTE: Also the admin of admin-test-data-set-5 to admin-test-data-set-10 and combined-test-data-set-6 to
      // combined-test-data-set-9. No other test changes this test's section, so the tests can run at the same time.
      email: ROBOT_EMAIL,
      hetu: "140381-936J",
      firstName: "Johanna",
      lastName: "Laaksonen",
      fullName: "Johanna Laaksonen",
      password: "Laaksonen",
    },
  },
};

/** The data sets of the combined tests, by their `@combined-test-data-set-N` tag */
export const COMBINED_DATA_SETS: Record<string, CombinedDataSet> = {
  // TEST: "User creates and Admin accepts single booking that requires handling"
  // DESCRIPTION: User-admin booking acceptance workflow
  "combined-test-data-set-0": {
    user: {
      // Old email: qfaksi+hannu@gmail.com
      // Django username: u-ueeszbvcujh6tehct5qobqdv44
      email: ROBOT_EMAIL,
      hetu: "101281-907D",
      phone: "+35840123667",
      firstName: "Hannu",
      lastName: "Rantala",
      fullName: "Hannu Rantala",
      password: "Rantala",
    },
    admin: {
      // Old email: qfaksi+seppo@gmail.com
      // Django username: u-k36o5lcn5rg6db23hqlb6jhxn4
      email: ROBOT_EMAIL,
      hetu: "280677-905Y",
      firstName: "Seppo",
      lastName: "Korhonen",
      fullName: "Seppo Korhonen",
      password: "Korhonen",
    },
  },
  // TEST: "User books as a company, Admin declines and approves it, User pays it, and Admin denies it with a refund"
  // DESCRIPTION: User-admin company booking decline, approval, payment and refund workflow
  "combined-test-data-set-1": {
    user: {
      // Old email: qfaksi+risto@gmail.com
      // Django username: u-sdgkcz427jgyxg2gawa7qcy74q
      email: ROBOT_EMAIL,
      hetu: "051093-905L",
      phone: "+35840123668",
      firstName: "Risto",
      lastName: "Hakkarainen",
      fullName: "Risto Hakkarainen",
      password: "Hakkarainen",
    },
    admin: {
      // Old email: qfaksi+erkki@gmail.com
      // Django username: u-khucobukjjh67huofgq4xmcopi
      email: ROBOT_EMAIL,
      hetu: "141082-907K",
      firstName: "Erkki",
      lastName: "Nieminen",
      fullName: "Erkki Nieminen",
      password: "Nieminen",
    },
  },
  // TEST: "User can make reservation with access code and admin changes the code"
  // DESCRIPTION: User creates reservation with access code, admin modifies the code
  "combined-test-data-set-2": {
    user: {
      // Old email: qfaksi+tabitah@gmail.com
      // Django username: u-u6rsbwp6hfedrjz4ttdgk36sz4
      email: ROBOT_EMAIL,
      hetu: "090481-9386",
      phone: "+35840123653",
      firstName: "Tabitah",
      lastName: "Testitar",
      fullName: "Tabitah Testitar",
      password: "Testitar",
    },
    admin: {
      // Old email: qfaksi+antero@gmail.com
      // Django username: u-5l6cnmgeandejout7uktzsqgim
      email: ROBOT_EMAIL,
      hetu: "221175-907B",
      firstName: "Antero",
      lastName: "Salonen",
      fullName: "Antero Salonen",
      password: "Salonen",
    },
  },
  // TEST: "Admin creates reservation unit with opening hours and User finds it"
  // DESCRIPTION: Admin creates a reservation unit under Harakka and opens it on weekdays, customer finds it in the search
  "combined-test-data-set-3": {
    admin: {
      // Old email: qfaksi+pertti@gmail.com
      // Django username: u-j7q3jatunrf2rdria5cjgpcv4u
      email: ROBOT_EMAIL,
      hetu: "120885-934A",
      firstName: "Pertti",
      lastName: "Kallio",
      fullName: "Pertti Kallio",
      password: "Kallio",
    },
  },
  // TEST: "Admin closes a day and changes reservation settings and User sees them"
  // DESCRIPTION: Admin creates a reservation unit, closes next week's Wednesday and changes the reservation settings,
  // customer sees them in the search and on the unit's page
  "combined-test-data-set-4": {
    admin: {
      // Old email: qfaksi+ari@gmail.com
      // Django username: u-6gyudis5vrex7eoyoofsyg7e7m
      // NOTE: Also the Django admin of admin-test-data-set-3. That test changes only Niko Selänne's roles, so the two
      // tests can run at the same time.
      email: ROBOT_EMAIL,
      hetu: "190684-907F",
      firstName: "Ari",
      lastName: "Laine",
      fullName: "Ari Laine",
      password: "Laine",
    },
  },
  // TEST: "Admin adds and changes a future price and User sees them"
  // DESCRIPTION: Admin creates a free reservation unit and adds a price that begins next week's Wednesday, customer sees
  // the free price on Tuesday and the new price on Wednesday in the search and on the unit's page. Admin changes the
  // new price's amount and tax level and adds a material fee, and customer sees the changed price on Wednesday. Customer
  // logs in, books a time on Wednesday, sees the changed price with its tax rate on the booking page and cancels.
  "combined-test-data-set-5": {
    user: {
      // Old email: qfaksi+pertti@gmail.com
      // Django username: u-j7q3jatunrf2rdria5cjgpcv4u
      // NOTE: Also the admin of this set and of combined-test-data-set-3. The test of set 3 logs in only in the admin
      // UI, so the two tests can run at the same time.
      email: ROBOT_EMAIL,
      hetu: "120885-934A",
      phone: "+35840123665",
      firstName: "Pertti",
      lastName: "Kallio",
      fullName: "Pertti Kallio",
      password: "Kallio",
    },
    admin: {
      // Old email: qfaksi+pertti@gmail.com
      // Django username: u-j7q3jatunrf2rdria5cjgpcv4u
      // NOTE: Also the admin of combined-test-data-set-3. Both tests change only the reservation units that they create,
      // so the two tests can run at the same time.
      email: ROBOT_EMAIL,
      hetu: "120885-934A",
      firstName: "Pertti",
      lastName: "Kallio",
      fullName: "Pertti Kallio",
      password: "Kallio",
    },
  },
  // TEST: "User cancels one seasonal reservation and Admin sees it cancelled"
  // DESCRIPTION: Customer cancels the first of the four reservations of a handled application, admin sees it cancelled
  // and the other three on
  // NOTE: The applications of the handled seasonal application round are the customer's, and the admin's only permission
  // is a handler role in the unit "Harakka, piilokoju" (set in data setup phase)
  "combined-test-data-set-6": {
    user: {
      // Old email: qfaksi+juha@gmail.com
      // Django username: u-inuxeh7p4jaohbnbfzmpqxrpxy
      // NOTE: Also the user of user-data-set-13. Each test opens an application of its own, so the tests can run at the
      // same time.
      email: ROBOT_EMAIL,
      hetu: "220978-907U",
      phone: "+35840123691",
      firstName: "Juha",
      lastName: "Heikkinen",
      fullName: "Juha Heikkinen",
      password: "Heikkinen",
    },
    admin: {
      // Old email: qfaksi+johanna@gmail.com
      // Django username: u-g4he4jzpobhzrfulqgxslzph2m
      // NOTE: Also the admin of admin-test-data-set-5 and admin-test-data-set-6. The test of set 5 handles another round
      // and the others only read, so the tests can run at the same time.
      email: ROBOT_EMAIL,
      hetu: "140381-936J",
      firstName: "Johanna",
      lastName: "Laaksonen",
      fullName: "Johanna Laaksonen",
      password: "Laaksonen",
    },
  },
  // TEST: "User cancels all the seasonal reservations of an application and Admin sees them cancelled"
  // DESCRIPTION: Customer cancels all four reservations of a handled application, admin sees them cancelled
  // NOTE: The applications of the handled seasonal application round are the customer's, and the admin's only permission
  // is a handler role in the unit "Harakka, piilokoju" (set in data setup phase)
  "combined-test-data-set-7": {
    user: {
      // Old email: qfaksi+juha@gmail.com
      // Django username: u-inuxeh7p4jaohbnbfzmpqxrpxy
      // NOTE: Also the user of user-data-set-13 and combined-test-data-set-6. Each test opens an application of its own,
      // so the tests can run at the same time.
      email: ROBOT_EMAIL,
      hetu: "220978-907U",
      phone: "+35840123691",
      firstName: "Juha",
      lastName: "Heikkinen",
      fullName: "Juha Heikkinen",
      password: "Heikkinen",
    },
    admin: {
      // Old email: qfaksi+johanna@gmail.com
      // Django username: u-g4he4jzpobhzrfulqgxslzph2m
      // NOTE: Also the admin of admin-test-data-set-5, admin-test-data-set-6 and combined-test-data-set-6. The test of
      // set 5 handles another round and the others only read, so the tests can run at the same time.
      email: ROBOT_EMAIL,
      hetu: "140381-936J",
      firstName: "Johanna",
      lastName: "Laaksonen",
      fullName: "Johanna Laaksonen",
      password: "Laaksonen",
    },
  },
  // TEST: "Admin changes the times of a seasonal series and adds a date to it, and User sees the changes"
  // DESCRIPTION: Admin moves one reservation of a handled application, changes the time of the whole series and adds a
  // reservation to it, customer sees each change
  // NOTE: The applications of the handled seasonal application round are the customer's, and the admin's only permission
  // is a handler role in the unit "Harakka, piilokoju" (set in data setup phase)
  "combined-test-data-set-8": {
    user: {
      // Old email: qfaksi+juha@gmail.com
      // Django username: u-inuxeh7p4jaohbnbfzmpqxrpxy
      // NOTE: Also the user of user-data-set-13, combined-test-data-set-6 and combined-test-data-set-7. Each test opens
      // an application of its own, so the tests can run at the same time.
      email: ROBOT_EMAIL,
      hetu: "220978-907U",
      phone: "+35840123691",
      firstName: "Juha",
      lastName: "Heikkinen",
      fullName: "Juha Heikkinen",
      password: "Heikkinen",
    },
    admin: {
      // Old email: qfaksi+johanna@gmail.com
      // Django username: u-g4he4jzpobhzrfulqgxslzph2m
      // NOTE: Also the admin of admin-test-data-set-5, admin-test-data-set-6, combined-test-data-set-6 and
      // combined-test-data-set-7. The test of set 5 handles another round, and this one changes only its own
      // application's reservations, so the tests can run at the same time.
      email: ROBOT_EMAIL,
      hetu: "140381-936J",
      firstName: "Johanna",
      lastName: "Laaksonen",
      fullName: "Johanna Laaksonen",
      password: "Laaksonen",
    },
  },
  // TEST: "Admin denies a seasonal reservation and the rest of its series, and User sees them denied"
  // DESCRIPTION: Admin denies the first of the four reservations of a handled application and then the others, customer
  // sees them denied
  // NOTE: The applications of the handled seasonal application round are the customer's, and the admin's only permission
  // is a handler role in the unit "Harakka, piilokoju" (set in data setup phase)
  "combined-test-data-set-9": {
    user: {
      // Old email: qfaksi+juha@gmail.com
      // Django username: u-inuxeh7p4jaohbnbfzmpqxrpxy
      // NOTE: Also the user of user-data-set-13 and combined-test-data-set-6 to combined-test-data-set-8. Each test opens
      // an application of its own, so the tests can run at the same time.
      email: ROBOT_EMAIL,
      hetu: "220978-907U",
      phone: "+35840123691",
      firstName: "Juha",
      lastName: "Heikkinen",
      fullName: "Juha Heikkinen",
      password: "Heikkinen",
    },
    admin: {
      // Old email: qfaksi+johanna@gmail.com
      // Django username: u-g4he4jzpobhzrfulqgxslzph2m
      // NOTE: Also the admin of admin-test-data-set-5, admin-test-data-set-6 and combined-test-data-set-6 to
      // combined-test-data-set-8. The test of set 5 handles another round, and this one changes only its own
      // application's reservations, so the tests can run at the same time.
      email: ROBOT_EMAIL,
      hetu: "140381-936J",
      firstName: "Johanna",
      lastName: "Laaksonen",
      fullName: "Johanna Laaksonen",
      password: "Laaksonen",
    },
  },
};

/** Users that no test uses yet, kept for new tests */
export const RESERVE_USERS: Record<string, { user?: User; admin?: Admin }> = {};
