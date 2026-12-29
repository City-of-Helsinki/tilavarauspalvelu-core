import { parseApiDate, parseUIDate, formatApiDate, formatDate } from "ui/src/modules/date-utils";
import { filterNonNullable } from "ui/src/modules/helpers";
import type { ReadonlyDeep } from "ui/src/modules/helpers";
import type { ReservableTimeSlots } from "ui/src/modules/suitableTimes";
import { ApplicationFormType, Priority, ReserveeType } from "@gql/gql-types";
import type {
  ApplicantFieldsFragment,
  ApplicationFormFragment,
  ApplicationPage2FieldsFragment,
  ApplicationUpdateMutationInput,
  Maybe,
  SuitableTimeRangeSerializerInput,
  UpdateApplicationSectionForApplicationSerializerInput,
} from "@gql/gql-types";
import {
  ApplicationPage1SchemaRefined,
  ApplicationPage2Schema,
  ApplicationPage3Schema,
  SPORT_OTHER_OPTION_VALUE,
} from "@/modules/schemas/application";
import type {
  ApplicationPage1FormValues,
  ApplicationPage2FormValues,
  ApplicationPage3FormValues,
  ApplicationSectionPage1FormValues,
  ApplicationSectionPage2FormValues,
  SuitableTimeRangeFormValues,
} from "@/modules/schemas/application";

type SectionType = NonNullable<ApplicationFormFragment["applicationSections"]>[0];

type SectionTypePage2 = NonNullable<ApplicationPage2FieldsFragment["applicationSections"]>[0];

function transformApplicationSectionPage2(
  values: ApplicationSectionPage2FormValues
): UpdateApplicationSectionForApplicationSerializerInput {
  // pk can be a string at runtime, although its type is number
  return {
    pk: Number(values.pk),
    suitableTimeRanges: values.suitableTimeRanges.map((timeRange) => transformSuitableTimeRange(timeRange)),
    multipleReservationsPerDayWish: values.multipleReservationsPerDayWish.trim(),
  };
}

function convertApplicationSectionPage2(section: ReadonlyDeep<SectionTypePage2>): ApplicationSectionPage2FormValues {
  const reservationUnitPk = section.reservationUnitOptions.find(() => true)?.reservationUnit.pk ?? 0;
  const { name, appliedReservationsPerWeek, multipleReservationsPerDayWish } = section;
  return {
    // The mutation output can have pk as a string at runtime
    pk: Number(section.pk ?? 0),
    name,
    suitableTimeRanges: filterNonNullable(section.suitableTimeRanges).map((timeRanges) => convertTimeRange(timeRanges)),
    minDuration: section.reservationMinDuration,
    appliedReservationsPerWeek,
    reservationUnitPk,
    priority: Priority.Primary,
    multipleReservationsPerDayWish,
  };
}

/** Each section's opening hours, by section index: those of all of its reservation units. */
export function getSectionsOpeningHours<TSlot extends ReservableTimeSlots[number]>(
  sectionList: ReadonlyArray<{
    reservationUnitOptions: ReadonlyArray<{ reservationUnit: { applicationRoundTimeSlots: ReadonlyArray<TSlot> } }>;
  }>
): TSlot[][] {
  return sectionList.map((section) =>
    section.reservationUnitOptions.flatMap((ruo) => ruo.reservationUnit.applicationRoundTimeSlots)
  );
}

export function convertApplicationSectionPage1(section: SectionType): ApplicationSectionPage1FormValues {
  const reservationUnitList = filterNonNullable(
    section.reservationUnitOptions?.map(({ reservationUnit, preferredOrder }) => ({
      pk: reservationUnit.pk,
      preferredOrder,
    }))
  )
    .sort((a, b) => (a.preferredOrder && b.preferredOrder ? a.preferredOrder - b.preferredOrder : 0))
    .map((eru) => eru.pk ?? 0)
    .filter((pk) => pk > 0);

  return {
    pk: section.pk ?? undefined,
    formKey: section.pk ? `event-${section.pk}` : "event-NEW",
    name: section.name,
    numPersons: section.numPersons,
    ageGroup: section.ageGroup?.pk ?? 0,
    purpose: section.purpose?.pk ?? 0,
    minDuration: section.reservationMinDuration ?? 0,
    maxDuration: section.reservationMaxDuration ?? 0,
    appliedReservationsPerWeek: section.appliedReservationsPerWeek,
    sport: convertSport(section),
    sportOther: section.sportOther,
    participantGender: section.participantGender?.pk ?? null,
    leagueLevel: section.leagueLevel,
    reservationUnits: reservationUnitList,
    begin: convertDate(section.reservationsBeginDate) ?? "",
    end: convertDate(section.reservationsEndDate) ?? "",
    priceOption: section.priceOption?.pk ?? undefined,
    isAccordionOpen: false,
  };
}

function convertSport(section: Pick<SectionType, "sport" | "sportOther">): number {
  if (section.sport?.pk != null) {
    return section.sport.pk;
  }
  if (section.sportOther !== "") {
    return SPORT_OTHER_OPTION_VALUE;
  }
  return 0;
}

function convertTimeRange(timeRange: NonNullable<SectionType["suitableTimeRanges"][0]>): SuitableTimeRangeFormValues {
  return {
    pk: timeRange.pk ?? undefined,
    beginTime: timeRange.beginTime ?? "",
    dayOfTheWeek: timeRange.dayOfTheWeek ?? 0,
    endTime: timeRange.endTime ?? "",
    priority: timeRange.priority ?? 50,
  };
}

function convertDate(date: string | null | undefined): string | undefined {
  if (date == null) {
    return undefined;
  }
  return formatDate(parseApiDate(date)) || undefined;
}

/// A round that offers no price options has no price option select, so a saved option
/// could not be seen nor changed. Clear it instead (saving sends null, which clears it in the backend).
export function clearPriceOptionsIfNoneOffered(
  values: ApplicationPage1FormValues,
  offeredPriceOptionPkList: ReadonlyArray<number>
): ApplicationPage1FormValues {
  if (offeredPriceOptionPkList.length > 0) {
    return values;
  }
  return {
    ...values,
    applicationSections: values.applicationSections?.map((section) =>
      section == null ? section : { ...section, priceOption: undefined }
    ),
  };
}

function transformDateString(date?: string | null): string | null {
  if (date == null) {
    return null;
  }
  const parsedDate = parseUIDate(date);
  if (parsedDate != null) {
    return formatApiDate(parsedDate);
  }
  return null;
}

// Not typed as a create or update input, on purpose
const transformEventReservationUnit = (pk: number, priority: number) => ({
  preferredOrder: priority,
  reservationUnit: pk,
});

function transformSuitableTimeRange(timeRange: SuitableTimeRangeFormValues): SuitableTimeRangeSerializerInput {
  return timeRange;
}

// Works only for the sections inside an application mutation. A section mutation of its own needs a different input type.
function transformApplicationSection(
  applicationSection: ApplicationSectionPage1FormValues
): UpdateApplicationSectionForApplicationSerializerInput {
  const begin = transformDateString(applicationSection.begin);
  const end = transformDateString(applicationSection.end);

  const commonData: UpdateApplicationSectionForApplicationSerializerInput = {
    ...(begin != null ? { reservationsBeginDate: begin } : {}),
    ...(end != null ? { reservationsEndDate: end } : {}),
    name: applicationSection.name,
    numPersons: applicationSection.numPersons,
    ageGroup: applicationSection.ageGroup,
    purpose: applicationSection.purpose,
    reservationMinDuration: applicationSection.minDuration ?? 0, // "3600" == 1h
    reservationMaxDuration: applicationSection.maxDuration ?? 0, // "7200" == 2h
    appliedReservationsPerWeek: applicationSection.appliedReservationsPerWeek,
    // Exactly one of the sport and the other sport is saved. Empty values are not sports data for the backend,
    // so the default form can send them too.
    sport: applicationSection.sport > 0 ? applicationSection.sport : null,
    sportOther: applicationSection.sport === SPORT_OTHER_OPTION_VALUE ? applicationSection.sportOther.trim() : "",
    participantGender: applicationSection.participantGender,
    leagueLevel: applicationSection.leagueLevel.trim(),
    reservationUnitOptions: applicationSection.reservationUnits.map((ruo, i) => transformEventReservationUnit(ruo, i)),
    // Always sent, so that null clears a saved option
    priceOption: applicationSection.priceOption ?? null,
  };
  if (applicationSection.pk != null) {
    return {
      ...commonData,
      pk: applicationSection.pk,
    };
  }

  return commonData;
}

export function transformApplicationPage2(values: ApplicationPage2FormValues): ApplicationUpdateMutationInput {
  const { pk } = values;
  const applicationSectionList = values.applicationSections;
  return {
    pk,
    applicationSections: applicationSectionList.map((ae) => transformApplicationSectionPage2(ae)),
  };
}

export function transformApplicationPage1(values: ApplicationPage1FormValues): ApplicationUpdateMutationInput {
  const { pk, applicantType } = values;
  const applicationSectionList = filterNonNullable(values.applicationSections);
  return {
    pk,
    ...(applicantType != null ? { applicantType } : {}),
    applicationSections: applicationSectionList.map((ae) => transformApplicationSection(ae)),
  };
}

export function convertApplicationPage2(
  application: ReadonlyDeep<Pick<ApplicationPage2FieldsFragment, "pk" | "applicationSections">>
): ApplicationPage2FormValues {
  return {
    pk: application?.pk ?? 0,
    applicationSections:
      application.applicationSections?.map((section) => convertApplicationSectionPage2(section)) ?? [],
  };
}

/// reservationUnits and defaultParticipantGender are the defaults for a new application section.
export function convertApplicationPage1(
  application: ReadonlyDeep<ApplicationFormFragment>,
  reservationUnitList: number[],
  defaultParticipantGender: number | null
): ApplicationPage1FormValues {
  const formApplicationSectionList = filterNonNullable(application?.applicationSections).map((ae) =>
    convertApplicationSectionPage1(ae)
  );
  const defaultApplicationSection = createDefaultPage1Section(reservationUnitList, defaultParticipantGender);
  return {
    pk: application?.pk ?? 0,
    applicantType: application?.applicantType ?? undefined,
    applicationSections:
      formApplicationSectionList.length > 0 ? formApplicationSectionList : [defaultApplicationSection],
  };
}

export function createDefaultPage1Section(
  reservationUnitList: number[],
  participantGender: number | null
): NonNullable<ApplicationPage1FormValues["applicationSections"]>[0] {
  return {
    name: "",
    formKey: "event-NEW",
    numPersons: undefined,
    ageGroup: 0,
    purpose: 0,
    minDuration: 0,
    maxDuration: 0,
    begin: "",
    end: "",
    appliedReservationsPerWeek: 1,
    sport: 0,
    sportOther: "",
    participantGender,
    leagueLevel: "",
    reservationUnits: reservationUnitList,
    isAccordionOpen: true,
  };
}

function isAnyOrganisationField(application: ApplicantFieldsFragment): boolean {
  return (
    application.organisationName !== "" ||
    application.organisationIdentifier !== "" ||
    application.organisationCoreBusiness !== "" ||
    application.organisationStreetAddress !== "" ||
    application.organisationCity !== "" ||
    application.organisationPostCode !== ""
  );
}

export function convertApplicationPage3(
  application: Maybe<ApplicantFieldsFragment>,
  { isSportsForm }: Readonly<{ isSportsForm: boolean }>
): ApplicationPage3FormValues {
  const isOrganisation = application?.applicantType !== ReserveeType.Individual;

  const hasBillingAddress =
    application?.applicantType === ReserveeType.Individual ||
    (application?.billingStreetAddress != null && application?.billingStreetAddress !== "");

  // False by default, also for a Nonprofit. A saved Nonprofit application with organisation data but no identifier is unregistered.
  const isUnregisteredAssociation =
    application != null &&
    application.applicantType === ReserveeType.Nonprofit &&
    isAnyOrganisationField(application) &&
    application.organisationIdentifier === "";

  return {
    pk: application?.pk ?? 0,
    applicantType: application?.applicantType ?? undefined,

    organisationName: isOrganisation ? application?.organisationName : undefined,
    organisationIdentifier: isOrganisation ? application?.organisationIdentifier : undefined,
    organisationCoreBusiness: isOrganisation ? application?.organisationCoreBusiness : undefined,
    organisationStreetAddress: isOrganisation ? application?.organisationStreetAddress : undefined,
    organisationCity: isOrganisation ? application?.organisationCity : undefined,
    organisationPostCode: isOrganisation ? application?.organisationPostCode : undefined,
    // Old applications of the default form can have a value. The backend accepts it only on the sports form.
    organisationActiveMembers:
      isOrganisation && isSportsForm ? (application?.organisationActiveMembers ?? null) : undefined,

    contactPersonFirstName: application?.contactPersonFirstName ?? "",
    contactPersonLastName: application?.contactPersonLastName ?? "",
    contactPersonEmail: application?.contactPersonEmail ?? "",
    contactPersonPhoneNumber: application?.contactPersonPhoneNumber ?? "",

    hasBillingAddress,
    isRegisteredAssociation: !isUnregisteredAssociation,

    billingStreetAddress: hasBillingAddress ? application?.billingStreetAddress : undefined,
    billingCity: hasBillingAddress ? application?.billingCity : undefined,
    billingPostCode: hasBillingAddress ? application?.billingPostCode : undefined,

    additionalInformation: application?.additionalInformation || undefined,
    municipality: application?.municipality ?? undefined,
  };
}

function isAddressValid(streetAddress?: string, postCode?: string, city?: string): boolean {
  return (
    streetAddress != null && streetAddress !== "" && postCode != null && postCode !== "" && city != null && city !== ""
  );
}

export function transformPage3Application(values: ApplicationPage3FormValues): ApplicationUpdateMutationInput {
  const shouldSaveBillingAddress = values.applicantType === ReserveeType.Individual || values.hasBillingAddress;

  const isOrganisation = values.organisationName != null && values.applicantType !== ReserveeType.Individual;
  const isOrganisationAddressValid = isAddressValid(
    values.organisationStreetAddress,
    values.organisationPostCode,
    values.organisationCity
  );

  const isBillingAddressValid = isAddressValid(values.billingStreetAddress, values.billingPostCode, values.billingCity);
  const shouldSaveIdentifier = values.isRegisteredAssociation || values.applicantType !== ReserveeType.Nonprofit;

  return {
    pk: values.pk,
    applicantType: values.applicantType,

    contactPersonFirstName: values?.contactPersonFirstName || undefined,
    contactPersonLastName: values?.contactPersonLastName || undefined,
    contactPersonEmail: values?.contactPersonEmail || undefined,
    contactPersonPhoneNumber: values?.contactPersonPhoneNumber || undefined,

    ...(isOrganisation
      ? {
          organisationName: values.organisationName || undefined,
          // An empty string clears a saved identifier
          organisationIdentifier: shouldSaveIdentifier ? (values.organisationIdentifier ?? "") : "",
          organisationCoreBusiness: values.organisationCoreBusiness || undefined,
          organisationStreetAddress: isOrganisationAddressValid ? values.organisationStreetAddress : undefined,
          organisationPostCode: isOrganisationAddressValid ? values.organisationPostCode : undefined,
          organisationCity: isOrganisationAddressValid ? values.organisationCity : undefined,
          organisationActiveMembers: values.organisationActiveMembers ?? null,
        }
      : {
          organisationName: "",
          organisationIdentifier: "",
          organisationCoreBusiness: "",
          organisationStreetAddress: "",
          organisationPostCode: "",
          organisationCity: "",
          organisationActiveMembers: null,
        }),

    ...(shouldSaveBillingAddress
      ? {
          billingStreetAddress: isBillingAddressValid ? values.billingStreetAddress : undefined,
          billingPostCode: isBillingAddressValid ? values.billingPostCode : undefined,
          billingCity: isBillingAddressValid ? values.billingCity : undefined,
        }
      : {
          billingStreetAddress: "",
          billingPostCode: "",
          billingCity: "",
        }),

    ...(values.additionalInformation != null ? { additionalInformation: values.additionalInformation } : {}),
    ...(values.municipality != null ? { municipality: values.municipality } : {}),
  };
}

export function validateApplication(
  application: ApplicationFormFragment,
  { offeredPriceOptionPkList }: { offeredPriceOptionPkList: ReadonlyArray<number> }
): { valid: true } | { valid: false; page: 1 | 2 | 3 } {
  const { applicationRound } = application;
  const begin = parseApiDate(applicationRound.reservationPeriodBeginDate);
  const end = parseApiDate(applicationRound.reservationPeriodEndDate);
  if (begin == null || end == null) {
    return { valid: false, page: 1 };
  }
  const isSportsForm = applicationRound.applicationForm === ApplicationFormType.SportsForm;
  const schema = ApplicationPage1SchemaRefined({ begin, end, isSportsForm }, { offeredPriceOptionPkList });
  const page1 = schema.safeParse(convertApplicationPage1(application, [], null));
  if (!page1.success) {
    return { valid: false, page: 1 };
  }
  // @ts-expect-error -- don't need to use convertApplicationPage2 here (we don't need the reservationUnitOptions for validation)
  const form2 = convertApplicationPage2(application);
  const page2 = ApplicationPage2Schema.safeParse(form2);
  if (!page2.success) {
    return { valid: false, page: 2 };
  }
  const page3 = ApplicationPage3Schema.safeParse(convertApplicationPage3(application, { isSportsForm }));
  if (!page3.success) {
    return { valid: false, page: 3 };
  }
  return { valid: true };
}
