import { startOfToday } from "date-fns";
import { createNodeId } from "ui/src/modules/helpers";
import {
  ApplicationStatusChoice,
  CreateApplicationDocument,
  MunicipalityChoice,
  ReserveeType,
  UpdateApplicationDocument,
} from "@gql/gql-types";
import type {
  ApplicationPage1Query,
  ApplicationPage2Query,
  ApplicationPage3Query,
  ApplicationPage4Query,
  ApplicationRoundNode,
  ApplicationViewFragment,
  CreateApplicationMutation,
  CreateApplicationMutationVariables,
  ReservationUnitNode,
  UpdateApplicationMutation,
} from "@gql/gql-types";
import { createMockApplicationRound } from "./application-round.mocks";
import type { ApplicationRoundMockOptions } from "./application-round.mocks";
import { createMockApplicationSection } from "./application-section.mocks";
import type { ApplicationSectionMockOptions } from "./application-section.mocks";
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

type ApplicationPage1 = NonNullable<ApplicationPage1Query["application"]>;
type ApplicationPage2 = NonNullable<ApplicationPage2Query["application"]>;
type ApplicationPage3 = NonNullable<ApplicationPage3Query["application"]>;
type ApplicationPage4 = NonNullable<ApplicationPage4Query["application"]>;
type SectionOf<T extends { readonly applicationSections: ReadonlyArray<unknown> | null }> = NonNullable<
  T["applicationSections"]
>[number];

type SectionIntersection = SectionOf<ApplicationPage1> &
  SectionOf<ApplicationPage2> &
  SectionOf<ApplicationPage3> &
  SectionOf<ApplicationPage4> &
  SectionOf<ApplicationViewFragment>;
// An intersection of array types takes `map` and the other array methods from the first array type only.
// So the mock types intersect the item types and use a single array type.
type ItemOf<K extends "reservationUnitOptions" | "suitableTimeRanges"> = SectionOf<ApplicationPage1>[K][number] &
  SectionOf<ApplicationPage2>[K][number] &
  SectionOf<ApplicationPage3>[K][number] &
  SectionOf<ApplicationPage4>[K][number] &
  SectionOf<ApplicationViewFragment>[K][number];

/// The full reservation unit node is wider than every fragment that reads it.
export type ReservationUnitOptionMock = Omit<ItemOf<"reservationUnitOptions">, "reservationUnit"> & {
  readonly reservationUnit: ReservationUnitNode;
};
export type SuitableTimeRangeMock = ItemOf<"suitableTimeRanges">;

/// The widest section that any funnel page or the application view reads.
export type ApplicationSectionMock = Omit<SectionIntersection, "reservationUnitOptions" | "suitableTimeRanges"> & {
  readonly reservationUnitOptions: ReadonlyArray<ReservationUnitOptionMock>;
  readonly suitableTimeRanges: ReadonlyArray<SuitableTimeRangeMock>;
};

/// The widest application that any funnel page or the application view reads.
/// A page or a component takes it as its own narrower query or fragment type.
export type ApplicationMock = Omit<
  ApplicationPage1 & ApplicationPage2 & ApplicationPage3 & ApplicationPage4 & ApplicationViewFragment,
  "applicationSections" | "applicationRound"
> & {
  readonly applicationSections: ReadonlyArray<ApplicationSectionMock>;
  readonly applicationRound: ApplicationRoundNode;
};

type ApplicationFields = Omit<ApplicationMock, "applicationSections" | "applicationRound">;
type ApplicantFields = Omit<ApplicationFields, "id" | "pk" | "status">;

const EMPTY_APPLICANT: ApplicantFields = {
  applicantType: null,
  additionalInformation: "",
  contactPersonFirstName: "",
  contactPersonLastName: "",
  contactPersonEmail: "",
  contactPersonPhoneNumber: "",
  organisationName: "",
  organisationIdentifier: "",
  organisationCoreBusiness: "",
  organisationYearEstablished: null,
  organisationActiveMembers: null,
  organisationStreetAddress: "",
  organisationPostCode: "",
  organisationCity: "",
  municipality: null,
  billingStreetAddress: "",
  billingPostCode: "",
  billingCity: "",
};

const NONPROFIT_APPLICANT: ApplicantFields = {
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
  organisationStreetAddress: "Street address FI",
  organisationPostCode: "00000",
  organisationCity: "City FI",
  municipality: MunicipalityChoice.Helsinki,
  billingStreetAddress: "Street address FI",
  billingPostCode: "00000",
  billingCity: "City FI",
};

type ApplicationMockOptions = Partial<Omit<ApplicationFields, "pk">> &
  Readonly<{
    pk?: number;
    /// The base date of the round and the section dates. The default is the start of today.
    now?: Date;
    /// One section with valid page 1 data for each item. The section pks are 1, 2, 3 and so on, in this order.
    sectionList?: ReadonlyArray<ApplicationSectionMockOptions>;
    /// Fills the applicant with valid page 3 data for a nonprofit. The fields given here change single fields.
    applicant?: Partial<ApplicantFields>;
    round?: Omit<ApplicationRoundMockOptions, "now">;
  }>;

/// Creates an application. By default it is an empty draft: no sections and no applicant.
/// This is what page 1 shows for a new application.
/// An option exists only for a change that touches more than one field, or a change that must keep fields in step.
/// Give the field itself for a change to one field.
///
/// @example
/// createMockApplication({
///   sectionList: [{ reservationUnitOptionCount: 2, suitableTimeRangeList: [{}] }],
///   applicant: { applicantType: ReserveeType.Individual },
///   round: { applicationForm: ApplicationFormType.SportsForm },
/// });
export function createMockApplication({
  pk = 1,
  now = startOfToday(),
  sectionList = [],
  applicant,
  round = {},
  ...overrides
}: ApplicationMockOptions = {}): ApplicationMock {
  return {
    id: createNodeId("ApplicationNode", pk),
    pk,
    status: ApplicationStatusChoice.Draft,
    ...(applicant == null ? EMPTY_APPLICANT : { ...NONPROFIT_APPLICANT, ...applicant }),
    ...overrides,
    applicationSections: sectionList.map((section, i) => createMockApplicationSection({ ...section, pk: i + 1, now })),
    applicationRound: createMockApplicationRound({ ...round, now }),
  };
}

/// An application with valid data on every page up to and including `page`. Each section gets the same data.
/// Page 4 has no data of its own. Give `status: ApplicationStatusChoice.Received` for an application that the user
/// has sent.
///
/// @param section changes every section. Page 2 and later add one suitable time range, unless the section gives its own.
/// @param applicant changes single fields of the applicant. Page 3 fills the applicant also without it.
export function applicationFilledUpTo({
  page,
  sectionCount = 1,
  section = {},
  applicant,
  ...options
}: Omit<ApplicationMockOptions, "sectionList" | "applicant"> &
  Readonly<{
    page: "page1" | "page2" | "page3";
    sectionCount?: number;
    section?: ApplicationSectionMockOptions;
    applicant?: Partial<ApplicantFields>;
  }>): ApplicationMock {
  const filledSection: ApplicationSectionMockOptions =
    page === "page1" ? section : { suitableTimeRangeList: [{}], ...section };
  return createMockApplication({
    ...options,
    sectionList: Array.from({ length: sectionCount }, () => filledSection),
    applicant: page === "page3" ? (applicant ?? {}) : applicant,
  });
}
