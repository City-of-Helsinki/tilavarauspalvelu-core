import { addDays, addMonths, addYears } from "date-fns";
import { createNodeId } from "ui/src/modules/helpers";
import {
  ApplicationFormType,
  ApplicationRoundReservationCreationStatusChoice,
  ApplicationRoundStatusChoice,
  ApplicationSectionStatusChoice,
  ApplicationStatusChoice,
  CreateApplicationDocument,
  MunicipalityChoice,
  Priority,
  ReserveeType,
  TermsOfUseTypeChoices,
  UpdateApplicationDocument,
  Weekday,
} from "@gql/gql-types";
import type {
  AgeGroupNode,
  ApplicationPage2Query,
  ApplicationRoundNode,
  ApplicationViewFragment,
  CreateApplicationMutation,
  CreateApplicationMutationVariables,
  IntendedUseNode,
  ReservationUnitNode,
  UpdateApplicationMutation,
} from "@gql/gql-types";
import { createMockReservationUnit } from "./reservation-unit.mocks";
import { generateNameFragment, generateTextFragment } from "./test.gql.utils";
import type { CreateGraphQLMocksReturn } from "./test.gql.utils";

export function createApplicationMutationMocks(): CreateGraphQLMocksReturn {
  const createVariables: CreateApplicationMutationVariables = {
    input: {
      applicationRound: 1,
    },
  };
  const updateMutation: UpdateApplicationMutation = {
    updateApplication: {
      pk: 1,
    },
  };
  const createMutation: CreateApplicationMutation = {
    createApplication: {
      pk: 1,
    },
  };

  return [
    {
      request: {
        query: UpdateApplicationDocument,
      },
      variableMatcher: () => true,
      result: {
        data: updateMutation,
      },
    },
    {
      request: {
        query: CreateApplicationDocument,
        variables: createVariables,
      },
      result: {
        data: createMutation,
      },
    },
  ];
}

function createMockReservationUnits({ nReservationUnits = 1 }: { nReservationUnits?: number }): ReservationUnitNode[] {
  return Array.from({ length: nReservationUnits }, (_, i) => createMockReservationUnit({ pk: i + 1 }));
}

// Create a stable "now" date with zeroed time for deterministic tests
function getTestBaseDate(): Date {
  const now = new Date();
  now.setHours(0, 0, 0, 0);
  return now;
}

type ApplicationMockType = NonNullable<ApplicationPage2Query["application"]>;
type ApplicationSectionMockType = NonNullable<ApplicationMockType["applicationSections"]>[number];

/// @param page which page is valid (page0 => nothing is valid), preview => it's sent
function createMockApplicationSection({
  page = "page0",
  pk = 1,
  nReservationUnitOptions = 1,
}: {
  page?: PageOptions;
  pk?: number;
  nReservationUnitOptions?: number;
} = {}): ApplicationSectionMockType {
  const reservationUnitOptions: ApplicationSectionMockType["reservationUnitOptions"] =
    page !== "page0"
      ? Array.from({ length: nReservationUnitOptions }).map((_, i) => createReservationUnitOption({ order: i + 1 }))
      : [];

  const page2Data = {
    suitableTimeRanges:
      page === "page0" || page === "page1"
        ? []
        : [
            {
              id: "SuitableTimeRangeNode:1",
              pk: 1,
              beginTime: "08:00",
              endTime: "16:00",
              dayOfTheWeek: Weekday.Wednesday,
              priority: Priority.Primary,
            },
          ],
  };

  if (page !== "page0" && page !== "page1" && page2Data.suitableTimeRanges.length === 0) {
    throw new Error("SuitableTimeRanges must be filled for page2");
  }

  // Reservation dates must fall within the application round's reservation period
  // The round's reservationPeriodBeginDate is 1 month from now, so we use dates relative to that
  const reservationPeriodStart = addMonths(getTestBaseDate(), 1);

  return {
    id: createNodeId("ApplicationSectionNode", pk),
    pk,
    status: ApplicationSectionStatusChoice.Unallocated,
    // page 1 data
    name: "foobar",
    reservationMinDuration: 2 * 60 * 60,
    reservationMaxDuration: 4 * 60 * 60,
    numPersons: 1,
    reservationsBeginDate: addDays(reservationPeriodStart, 1).toISOString(),
    reservationsEndDate: addDays(reservationPeriodStart, 30 + 1).toISOString(),
    appliedReservationsPerWeek: 1,
    ageGroup: createMockAgeGroupNode(),
    purpose: createMockIntendedUseNode(),
    priceOption: null,
    sport: null,
    sportOther: "",
    participantGender: null,
    leagueLevel: "",
    multipleReservationsPerDayWish: "",
    reservationUnitOptions,
    ...page2Data,
  };
}

function createMockAgeGroupNode({ pk = 1 }: { pk?: number } = {}): AgeGroupNode {
  return {
    id: createNodeId("AgeGroupNode", 1),
    pk,
    minimum: 1,
    maximum: null,
  };
}

function createMockIntendedUseNode({ pk = 1 }: { pk?: number } = {}): IntendedUseNode {
  return {
    id: createNodeId("IntendedUseNode", 1),
    pk,
    rank: pk,
    ...generateNameFragment("IntendedUseNode"),
    imageUrl: null,
    smallUrl: null,
  };
}

type CreateReservationUnitOption = ApplicationSectionMockType["reservationUnitOptions"][0];

function createReservationUnitOption({ order }: { order: number }): CreateReservationUnitOption {
  const reservationUnit: CreateReservationUnitOption["reservationUnit"] = createMockReservationUnit({ pk: order });
  return {
    id: createNodeId("ReservationUnitOptionNode", 1),
    pk: order,
    preferredOrder: order,
    reservationUnit,
  };
}

type PageOptions = "page0" | "page1" | "page2" | "page3" | "page4";
export type CreateMockApplicationFragmentProps = {
  pk?: number;
  // completed page
  page?: PageOptions;
  notesWhenApplying?: string | null;
  status?: ApplicationStatusChoice;
  nReservationUnitOptions?: number;
  nSections?: number;
  applicationForm?: ApplicationFormType;
};

export function createMockApplicationFragment({
  pk = 1,
  page = "page0",
  notesWhenApplying = "Notes when applying",
  status = ApplicationStatusChoice.Draft,
  nReservationUnitOptions = 1,
  nSections = 1,
  applicationForm = ApplicationFormType.DefaultForm,
}: CreateMockApplicationFragmentProps = {}): ApplicationMockType {
  const page3Data = {
    applicantType: ReserveeType.Nonprofit,
    additionalInformation: "",
    contactPersonFirstName: "Test",
    contactPersonLastName: "User",
    contactPersonEmail: "test@user.fi",
    contactPersonPhoneNumber: "123456789",
    organisationName: "Organisation FI",
    organisationIdentifier: "1234567-8",
    organisationCoreBusiness: "Core business FI",
    organisationYearEstablished: 2020,
    organisationActiveMembers: null,
    organisationPostCode: "00000",
    organisationStreetAddress: "Street address FI",
    organisationCity: "City FI",
    municipality: MunicipalityChoice.Helsinki,
    billingPostCode: "00000",
    billingStreetAddress: "Street address FI",
    billingCity: "City FI",
  };

  const MockApplicationForm = {
    id: createNodeId("ApplicationNode", pk),
    pk,
    status: page === "page4" ? ApplicationStatusChoice.Received : status,
    applicationSections:
      page === "page0"
        ? []
        : Array.from({ length: nSections }, (_, i) =>
            createMockApplicationSection({
              pk: i + 1,
              page,
              nReservationUnitOptions,
            })
          ),
    ...(page === "page3" || page === "page4"
      ? page3Data
      : {
          applicantType: null,
          additionalInformation: "",
          billingStreetAddress: "",
          billingPostCode: "",
          billingCity: "",
          contactPersonFirstName: "",
          contactPersonLastName: "",
          contactPersonEmail: "",
          contactPersonPhoneNumber: "",
          organisationName: "",
          organisationIdentifier: "",
          organisationCoreBusiness: "",
          organisationStreetAddress: "",
          organisationCity: "",
          organisationPostCode: "",
          organisationYearEstablished: null,
          organisationActiveMembers: null,
          municipality: null,
        }),
  };
  return {
    ...MockApplicationForm,
    applicationRound: createMockApplicationRound({ pk, notesWhenApplying, applicationForm }),
  };
}

export function createMockApplicationRound({
  pk = 1,
  notesWhenApplying,
  status = ApplicationRoundStatusChoice.Open,
  applicationPeriodBeginsAt = getTestBaseDate(),
  applicationPeriodEndsAt = addYears(getTestBaseDate(), 1),
  applicationForm = ApplicationFormType.DefaultForm,
}: {
  pk?: number;
  applicationForm?: ApplicationFormType;
  status?: ApplicationRoundStatusChoice;
  notesWhenApplying?: string | null;
  applicationPeriodBeginsAt?: Date;
  applicationPeriodEndsAt?: Date;
} = {}): ApplicationRoundNode {
  // There is an implicit relation between reservationPeriodBeginDate and SearchQuery
  // so not mocking reservationPeriodBeginDate will break search query mock
  if (applicationPeriodBeginsAt.getMilliseconds() !== 0) {
    throw new Error("Application period millis should be 0. You most likely you forgot to set a mock date");
  }
  const reservationPeriodBeginDate = addMonths(applicationPeriodBeginsAt, 1);
  const reservationUnits = createMockReservationUnits({
    nReservationUnits: 10,
  });

  return {
    id: createNodeId("ApplicationRoundNode", pk),
    pk,
    ...generateNameFragment(`ApplicationRound ${pk}`),
    notesWhenApplyingFi: notesWhenApplying ? `${notesWhenApplying} FI` : null,
    notesWhenApplyingEn: notesWhenApplying ? `${notesWhenApplying} EN` : null,
    notesWhenApplyingSv: notesWhenApplying ? `${notesWhenApplying} SV` : null,
    reservationPeriodBeginDate: reservationPeriodBeginDate.toISOString(),
    reservationPeriodEndDate: addYears(reservationPeriodBeginDate, 1).toISOString(),
    publicDisplayBeginsAt: applicationPeriodBeginsAt.toISOString(),
    publicDisplayEndsAt: applicationPeriodEndsAt.toISOString(),
    applicationPeriodBeginsAt: applicationPeriodBeginsAt.toISOString(),
    applicationPeriodEndsAt: applicationPeriodEndsAt.toISOString(),
    status,
    applicationForm,
    reservationUnits,
    applicationsCount: 0, // Scalars["Int"]["output"];
    confirmationDeadline: null, // Maybe<Scalars["DateTime"]["output"]>;
    criteriaEn: null, // Maybe<Scalars["String"]["output"]>;
    criteriaFi: null, // Maybe<Scalars["String"]["output"]>;
    criteriaSv: null, // Maybe<Scalars["String"]["output"]>;
    handledAt: null, // Maybe<Scalars["DateTime"]["output"]>;
    isSettingHandledAllowed: false, // Scalars["Boolean"]["output"];
    purposes: [1, 2, 3, 4, 5].map((x) => ({
      id: createNodeId("PurposeNode", x),
      pk: x,
      rank: x,
      ...generateNameFragment(`ReservationPurposeNode ${x}`),
    })),
    reservationCreationStatus: ApplicationRoundReservationCreationStatusChoice.NotCompleted,
    reservationUnitCount: 10, // Scalars["Int"]["output"];
    sentAt: null, // Maybe<Scalars["DateTime"]["output"]>;
    statusTimestamp: null, // Maybe<Scalars["DateTime"]["output"]>;
    termsOfUse: null, // Maybe<TermsOfUseNode>;
  };
}

type ApplicationPage4 = ApplicationViewFragment;

export function createMockApplicationViewFragment(props: CreateMockApplicationFragmentProps = {}) {
  const applicationRoundMock = {
    sentAt: new Date().toISOString(),
    status: ApplicationRoundStatusChoice.Open,
    ...generateNameFragment("ApplicationRound"),
    termsOfUse: {
      id: createNodeId("TermsOfUseNode", 1),
      pk: "recurring",
      termsType: TermsOfUseTypeChoices.Recurring,
      ...generateNameFragment("TermsOfUse"),
      ...generateTextFragment("Recurring Terms of Use"),
    },
  };
  const baseFragment = createMockApplicationFragment(props);
  const application: ApplicationPage4 = {
    ...baseFragment,
    applicationRound: {
      ...baseFragment.applicationRound,
      ...applicationRoundMock,
    },
  };
  return application;
}
