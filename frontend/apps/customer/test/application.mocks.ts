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
import { ApplicationRoundBuilder } from "./application-round.mocks";
import { ApplicationSectionBuilder } from "./application-section.mocks";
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
type SectionConfigure = (section: ApplicationSectionBuilder) => ApplicationSectionBuilder;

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

/// Builds an application. By default it is an empty draft: no sections and no applicant.
/// This is what page 1 shows for a new application.
/// A method exists only for a change that touches more than one field, or a change that must keep fields in step.
/// Use `with` for a change to one field.
///
/// @example
/// new ApplicationBuilder()
///   .withSection((section) => section.withReservationUnitOptions({ count: 2 }).withSuitableTimeRange())
///   .withApplicant({ applicantType: ReserveeType.Individual })
///   .withRound((round) => round.with({ applicationForm: ApplicationFormType.SportsForm }))
///   .build();
export class ApplicationBuilder {
  private readonly now: Date;
  private application: ApplicationFields;
  private readonly sectionList: ApplicationSectionBuilder[] = [];
  private readonly round: ApplicationRoundBuilder;

  /// @param now the base date of the round and the section dates. The default is the start of today.
  constructor({ pk = 1, now = startOfToday() }: { pk?: number; now?: Date } = {}) {
    this.now = now;
    this.application = {
      id: createNodeId("ApplicationNode", pk),
      pk,
      status: ApplicationStatusChoice.Draft,
      ...EMPTY_APPLICANT,
    };
    this.round = new ApplicationRoundBuilder({ now });
  }

  /// Adds a section with valid page 1 data. The section pks are 1, 2, 3 and so on, in the order they are added.
  withSection(configure: SectionConfigure = (section) => section): this {
    const section = new ApplicationSectionBuilder({ pk: this.sectionList.length + 1, now: this.now });
    configure(section);
    this.sectionList.push(section);
    return this;
  }

  /// Changes every section that is already added.
  withEverySection(configure: SectionConfigure): this {
    for (const section of this.sectionList) {
      configure(section);
    }
    return this;
  }

  /// Fills the applicant with valid page 3 data for a nonprofit. The overrides change single fields.
  withApplicant(overrides: Partial<ApplicantFields> = {}): this {
    return this.with({ ...NONPROFIT_APPLICANT, ...overrides });
  }

  withRound(configure: (round: ApplicationRoundBuilder) => ApplicationRoundBuilder): this {
    configure(this.round);
    return this;
  }

  /// Marks the application as sent, as after page 4.
  sent(): this {
    return this.with({ status: ApplicationStatusChoice.Received });
  }

  with(overrides: Partial<ApplicationFields>): this {
    this.application = { ...this.application, ...overrides };
    return this;
  }

  /// Returns a new object on each call. A later change to the builder does not change an object that is already built.
  build(): ApplicationMock {
    return {
      ...this.application,
      applicationSections: this.sectionList.map((section) => section.build()),
      applicationRound: this.round.build(),
    };
  }
}

/// An application with valid data on every page up to and including `page`. Each section gets the same data.
/// Page 4 has no data of its own. Call `sent()` on the result for an application that the user has sent.
export function applicationFilledUpTo({
  page,
  sectionCount = 1,
  now,
}: {
  page: "page1" | "page2" | "page3";
  sectionCount?: number;
  now?: Date;
}): ApplicationBuilder {
  const builder = new ApplicationBuilder({ now });
  for (let i = 0; i < sectionCount; i++) {
    builder.withSection((section) => (page === "page1" ? section : section.withSuitableTimeRange()));
  }
  if (page === "page3") {
    builder.withApplicant();
  }
  return builder;
}
