import { startOfDay } from "date-fns";
import { z } from "zod";
import { parseUIDate } from "ui/src/modules/date-utils";
import { formatWhitespace } from "ui/src/modules/helpers";
import { countFittingReservations, hasTooShortTimes, isInsideOpeningHours } from "ui/src/modules/suitableTimes";
import type { ReservableTimeSlots } from "ui/src/modules/suitableTimes";
import { checkValidDateOnly, emailField, lessThanMaybeDate } from "ui/src/schemas/schemaCommon";
import { MunicipalityChoice, Priority, ReserveeType, Weekday } from "@gql/gql-types";

const SuitableTimeRangeFormTypeSchema = z.object({
  pk: z.number().optional(),
  priority: z.enum(Priority),
  beginTime: z.string(),
  endTime: z.string(),
  dayOfTheWeek: z.enum(Weekday),
});
export type SuitableTimeRangeFormValues = z.infer<typeof SuitableTimeRangeFormTypeSchema>;

/** The value of the "other sport" option of the sport select. It is not a sport in the database. */
export const SPORT_OTHER_OPTION_VALUE = -1;

const ApplicationSectionPage1Schema = z
  .object({
    pk: z.number().optional(),
    name: z.string().min(1, { message: "Required" }).max(100),
    numPersons: z
      .number({ error: "Required" })
      .int({ error: "integer" })
      .min(1, { error: "gte_1" })
      // don't preselect a value for the user
      .optional()
      .refine((s) => s != null, { message: "Required" }),
    ageGroup: z.number().refine((s) => s, { path: [""], message: "Required" }),
    purpose: z.number().refine((s) => s, { path: [""], message: "Required" }),
    // The sports form fields. The round decides if they are used, see ApplicationPage1SchemaRefined.
    // The sport is 0 when it is not selected and SPORT_OTHER_OPTION_VALUE when the applicant writes the sport.
    sport: z.number(),
    sportOther: z.string().max(255),
    participantGender: z.number().nullable(),
    leagueLevel: z.string().max(255),
    minDuration: z.number().min(1, { message: "Required" }),
    maxDuration: z.number().min(1, { message: "Required" }),
    appliedReservationsPerWeek: z.number({ error: "Required" }).int({ error: "integer" }).min(1, { error: "gte_1" }),
    begin: z.string().min(1, { message: "Required" }),
    end: z.string().min(1, { message: "Required" }),
    reservationUnits: z.array(z.number()).min(1, { message: "Required" }),
    // frontend only props
    isAccordionOpen: z.boolean(),
    // form specific: new events don't have pks and we need a unique identifier
    formKey: z.string(),
    // required only when the application round has price options (checked in ApplicationPage1SchemaRefined)
    priceOption: z.number().optional(),
  })
  .refine((s) => s.maxDuration >= s.minDuration, {
    path: ["maxDuration"],
    message: "Maximum duration must be greater than minimum duration",
  })
  .superRefine((val, ctx) => {
    checkValidDateOnly(parseUIDate(val.begin ?? ""), ctx, `begin`);
  })
  .superRefine((val, ctx) => {
    checkValidDateOnly(parseUIDate(val.end ?? ""), ctx, `end`);
  })
  .superRefine((val, ctx) => {
    if (lessThanMaybeDate(val.end, val.begin)) {
      ctx.addIssue({
        code: "custom",
        path: ["end"],
        message: "End date must be after begin date",
      });
      ctx.addIssue({
        code: "custom",
        path: ["begin"],
        message: "Begin date must be before end date",
      });
    }
  });

export type ApplicationSectionPage1FormValues = z.infer<typeof ApplicationSectionPage1Schema>;

export type ApplicationSectionPage2FormValues = z.infer<typeof ApplicationSectionPage2Schema>;

// The error messages of the suitable times, which are also their translation keys under validation.calendar.
export const TOO_SHORT_ERROR = "Suitable time range must be at least as long as the minimum duration";
export const PER_WEEK_ERROR = "At least as many suitable time ranges as applied reservations per week";
export const OUTSIDE_OPENING_HOURS_ERROR = "Suitable time range must be inside the opening hours";

// Without the checks of the times, which ApplicationPage2SchemaRefined runs in its own order (see checkSuitableTimes).
const ApplicationSectionPage2BaseSchema = z.object({
  pk: z.number(),
  suitableTimeRanges: z.array(SuitableTimeRangeFormTypeSchema).min(1, { message: "Required" }),
  minDuration: z.number().min(1, { message: "Required" }),
  name: z.string().min(1, { message: "Required" }).max(100),
  reservationUnitPk: z.number(),
  priority: z.enum(Priority),
  // NOTE: not sent or modified here, but required for validation
  appliedReservationsPerWeek: z.number({ error: "Required" }).int({ error: "integer" }).min(1, { error: "gte_1" }),
  // Only the sports form shows this field. It is empty on the default form.
  multipleReservationsPerDayWish: z.string(),
});

/**
 * Add an issue for each problem with the times of a section, most important first: the form shows only the first
 * error of a field, so a time that can't be applied for at all must not be hidden behind the other errors.
 * @param openingHours of the section, or undefined to not check them
 */
function checkSuitableTimes(
  section: z.infer<typeof ApplicationSectionPage2BaseSchema>,
  ctx: z.RefinementCtx,
  path: ReadonlyArray<string | number>,
  openingHours: ReservableTimeSlots | undefined
): void {
  const addIssue = (message: string) =>
    ctx.addIssue({ code: "custom", path: [...path, "suitableTimeRanges"], message });

  if (openingHours != null && !isInsideOpeningHours(section.suitableTimeRanges, openingHours)) {
    addIssue(OUTSIDE_OPENING_HOURS_ERROR);
  }
  // No too short times allowed. A primary time must be long enough by itself, a secondary one can be a buffer that
  // counts together with the times it touches, unless it touches a too short primary time (see findTooShortRuns).
  // minDuration is in seconds.
  if (section.minDuration <= 0 || hasTooShortTimes(section.suitableTimeRanges, section.minDuration)) {
    addIssue(TOO_SHORT_ERROR);
  }
  // The times must fit the applied reservations per week. They can be on separate days or on the same day, in one
  // long enough time or in several (see countFittingReservations).
  if (countFittingReservations(section.suitableTimeRanges, section.minDuration) < section.appliedReservationsPerWeek) {
    addIssue(PER_WEEK_ERROR);
  }
}

const ApplicationSectionPage2Schema = ApplicationSectionPage2BaseSchema.superRefine((section, ctx) =>
  checkSuitableTimes(section, ctx, [], undefined)
);

export const ApplicationPage2Schema = z.object({
  pk: z.number(),
  applicationSections: z.array(ApplicationSectionPage2Schema),
});

export type ApplicationPage2FormValues = z.infer<typeof ApplicationPage2Schema>;

/**
 * Page 2 with the times checked against each section's opening hours (by section index): every reservation unit's of
 * the section, as a time any of them opens can be applied for. The hours aren't form values, so they're given here.
 */
export function ApplicationPage2SchemaRefined(sectionsOpeningHours: ReadonlyArray<ReservableTimeSlots>) {
  // The sections' own schema can't know their opening hours, so all the checks of the times are run here, in order.
  return z
    .object({
      pk: z.number(),
      applicationSections: z.array(ApplicationSectionPage2BaseSchema),
    })
    .superRefine(
      (val, ctx) => {
        // Zod skips this refinement when any section has an invalid field, unless `when` allows it. So it runs always,
        // and checks each section that parses, so that one invalid section does not hide the errors of the others.
        for (const [i, section] of val.applicationSections.entries()) {
          const parsed = ApplicationSectionPage2BaseSchema.safeParse(section);
          if (parsed.success) {
            checkSuitableTimes(parsed.data, ctx, ["applicationSections", i], sectionsOpeningHours[i]);
          }
        }
      },
      { when: ({ value }) => hasSectionList(value) }
    );
}

function hasSectionList(value: unknown): boolean {
  return (
    typeof value === "object" &&
    value != null &&
    "applicationSections" in value &&
    Array.isArray(value.applicationSections)
  );
}

const ApplicantTypeSchema = z.enum([ReserveeType.Individual, ReserveeType.Company, ReserveeType.Nonprofit]);
const ApplicationPage1Schema = z.object({
  pk: z.number(),
  applicantType: ApplicantTypeSchema.optional(),
  applicationSections: z.array(ApplicationSectionPage1Schema.optional()).optional(),
});

export type ApplicationPage1FormValues = z.infer<typeof ApplicationPage1Schema>;

function checkDateRange(props: {
  date: Date;
  pathRoot: ReadonlyArray<string | number>;
  part: "begin" | "end";
  range: { begin: Date; end: Date };
  ctx: z.RefinementCtx;
}) {
  const { date, pathRoot, part, range, ctx } = props;

  const path = [...pathRoot, part];
  if (startOfDay(date).getTime() < startOfDay(range.begin).getTime()) {
    const message = `${part} date must be after application round begin date`;
    ctx.addIssue({
      code: "custom",
      path,
      message,
    });
  }
  if (startOfDay(date).getTime() > startOfDay(range.end).getTime()) {
    const message = `${part} date must be before application round end date`;
    ctx.addIssue({
      code: "custom",
      path,
      message,
    });
  }
}

/// check that the given time is inside a DateRange
/// Assumes that date validity has already been checked (adds a range error if the date is invalid)
/// but that's implementation specific and could change in the future (depending on the parseUIDate implementation)
function checkApplicationRoundDates(
  round: {
    begin: Date;
    end: Date;
  },
  val: ApplicationSectionPage1FormValues,
  pathRoot: ReadonlyArray<string | number>,
  ctx: z.RefinementCtx
) {
  const { begin, end } = val;
  if (begin == null || end == null) {
    return;
  }
  const b = parseUIDate(begin);
  const e = parseUIDate(end);

  if (b != null) {
    checkDateRange({
      date: b,
      pathRoot,
      part: "begin",
      range: { begin: round.begin, end: round.end },
      ctx,
    });
  }

  if (e != null) {
    checkDateRange({
      date: e,
      pathRoot,
      part: "end",
      range: { begin: round.begin, end: round.end },
      ctx,
    });
  }
}

/// Same rules as the backend's send validation (APPLICATION_SECTION_PRICE_OPTION_MISSING / _NOT_OFFERED).
/// A saved option can stop being offered after the draft was saved (e.g. the round's pricing changes).
function getPriceOptionError(
  priceOption: number | undefined,
  offeredPriceOptionPkList: ReadonlyArray<number>
): "Required" | "priceOptionNotOffered" | null {
  if (priceOption != null && !offeredPriceOptionPkList.includes(priceOption)) {
    return "priceOptionNotOffered";
  }
  if (priceOption == null && offeredPriceOptionPkList.length > 0) {
    return "Required";
  }
  return null;
}

function checkSportsData(section: ApplicationSectionPage1FormValues, index: number, ctx: z.RefinementCtx): void {
  if (section.sport === 0) {
    ctx.addIssue({
      code: "custom",
      path: ["applicationSections", index, "sport"],
      message: "Required",
    });
  }
  if (section.sport === SPORT_OTHER_OPTION_VALUE && section.sportOther.trim() === "") {
    ctx.addIssue({
      code: "custom",
      path: ["applicationSections", index, "sportOther"],
      message: "Required",
    });
  }
}

/// @param offeredPriceOptionPkList the price options of the application round (applicationRoundPriceOptions).
/// A section must select one of them if there are any, and must not have an option the round does not offer.
export function ApplicationPage1SchemaRefined(
  round: { begin: Date; end: Date; isSportsForm: boolean },
  { offeredPriceOptionPkList }: { offeredPriceOptionPkList: ReadonlyArray<number> }
) {
  return ApplicationPage1Schema.superRefine((val, ctx) => {
    if (val.applicationSections == null || val.applicationSections.length === 0) {
      ctx.addIssue({
        code: "custom",
        path: ["applicationSections"],
        message: "Required",
      });
      return;
    }
    for (let i = 0; i < val.applicationSections.length; i++) {
      const section = val.applicationSections[i];
      if (section == null) {
        continue;
      }
      const pathRoot = ["applicationSections", i] as const;
      checkApplicationRoundDates(round, section, pathRoot, ctx);
      const priceOptionError = getPriceOptionError(section.priceOption, offeredPriceOptionPkList);
      if (priceOptionError != null) {
        ctx.addIssue({
          code: "custom",
          path: [...pathRoot, "priceOption"],
          message: priceOptionError,
        });
      }
      if (round.isSportsForm) {
        checkSportsData(section, i, ctx);
      }
    }
  });
}

// use optionals for unregistering fields that are only required for some Applicant types (doesn't require superRefine)
export const ApplicationPage3Schema = z
  .object({
    pk: z.number(),
    // use a refine to allow undefined initialisation
    applicantType: ApplicantTypeSchema.optional().refine((val) => val != null, { message: "Required" }),
    organisationName: z.string().min(1, { error: "Required" }).max(255).optional(),
    organisationIdentifier: z.string().max(255).optional(),
    organisationCoreBusiness: z.string().min(1, { error: "Required" }).max(255).optional(),
    organisationStreetAddress: z.string().min(1, { error: "Required" }).max(80).optional(),
    organisationCity: z.string().min(1, { error: "Required" }).max(80).optional(),
    organisationPostCode: z.string().min(1, { error: "Required" }).max(32).optional(),
    // Only the sports form asks this, and it is optional there.
    organisationActiveMembers: z.number().int({ error: "integer" }).min(1, { error: "gte_1" }).nullable().optional(),

    contactPersonFirstName: z.string().min(1, { error: "Required" }).max(255),
    contactPersonLastName: z.string().min(1, { error: "Required" }).max(255),
    contactPersonEmail: emailField,
    contactPersonPhoneNumber: z.string().min(1, { error: "Required" }).max(255),

    billingStreetAddress: z.string().min(1, { error: "Required" }).max(80).optional(),
    billingCity: z.string().min(1, { error: "Required" }).max(80).optional(),
    billingPostCode: z.string().min(1, { error: "Required" }).max(32).optional(),
    // not submitted, we use it to remove the billing address from submit without losing the frontend state
    hasBillingAddress: z.boolean(),
    // not submitted
    isRegisteredAssociation: z.boolean(),
    additionalInformation: z.string().transform(formatWhitespace).optional(),
    // municipality is only for Organisations
    municipality: z.enum([MunicipalityChoice.Helsinki, MunicipalityChoice.Other]).optional(),
  })
  .superRefine((val, ctx) => {
    if (val.applicantType === ReserveeType.Company || val.applicantType === ReserveeType.Nonprofit) {
      const requiredToHaveId = val.applicantType !== ReserveeType.Nonprofit;
      const { isRegisteredAssociation } = val;
      const hasId = val.organisationIdentifier != null && val.organisationIdentifier !== "";
      if ((requiredToHaveId || isRegisteredAssociation) && !hasId) {
        ctx.addIssue({
          code: "custom",
          path: ["organisationIdentifier"],
          message: "Required",
        });
      }
    }
    if (val.applicantType === ReserveeType.Nonprofit && !val.municipality) {
      ctx.addIssue({
        code: "custom",
        path: ["municipality"],
        message: "Required",
      });
    }
    if (val.applicantType === ReserveeType.Individual) {
      if (formatWhitespace(val.additionalInformation).length === 0)
        ctx.addIssue({
          code: "custom",
          path: ["additionalInformation"],
          message: "Required",
        });
      if (formatWhitespace(val.additionalInformation).length >= 255)
        ctx.addIssue({
          code: "custom",
          path: ["additionalInformation"],
          message: "Too big. expected string to have <=255 characters",
        });
    }
  });

export type ApplicationPage3FormValues = z.infer<typeof ApplicationPage3Schema>;
