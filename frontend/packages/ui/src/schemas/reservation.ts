import { z } from "zod";
import { formatWhitespace } from "@ui/modules/helpers";
import { MunicipalityChoice, ReservationFormType, ReservationTypeChoice, ReserveeType } from "../../gql/gql-types";
import type { ReservationStartInterval, ReservationUnitNode } from "../../gql/gql-types";
import { getIntervalMinutes } from "../modules/conversion";
import { parseUIDate } from "../modules/date-utils";
import { checkTimeStringFormat, checkValidFutureDate, emailField, optionalEmailField } from "./schemaCommon";

export const ReservationTypes = Object.values(ReservationTypeChoice);
export const ReservationTypeSchema = z.enum(ReservationTypeChoice, { error: "Required" });

export type ReservationType = z.infer<typeof ReservationTypeSchema>;

function getTimeStringSchema(key: string) {
  return z
    .string({ error: "Required" })
    .min(1, { error: "Required" })
    .superRefine((val, ctx) => checkTimeStringFormat(val, ctx, [""], key));
}

export const TimeFormSchema = z.object({
  pk: z.number().optional(),
  // A string, not a coerced date, because the value is in the Finnish format.
  date: z
    .string({ error: "Required" })
    .min(1, { error: "Required" })
    .superRefine((d, ctx) => {
      checkValidFutureDate(parseUIDate(d), ctx, "");
    }),
  startTime: getTimeStringSchema("startTime"),
  endTime: getTimeStringSchema("endTime"),
  enableBufferTimeAfter: z.boolean(),
  enableBufferTimeBefore: z.boolean(),
  type: ReservationTypeSchema,
});

const CreateStaffReservationFormSchema = z
  .object({
    comments: z.string(),
    reserveeEmail: optionalEmailField,
  })
  .extend(TimeFormSchema.shape);

export type CreateReservationFormType = z.infer<typeof CreateStaffReservationFormSchema>;

export type CreateStaffReservationFormSchema = z.infer<typeof CreateStaffReservationFormSchema>;
type TimeFormValuesT = z.infer<typeof TimeFormSchema>;

// Only used for admin forms
export const ReservationFormMetaSchema = z.object({
  name: z.string().optional(),
  description: z.string().optional(),
  ageGroup: z.number().optional(),
  applyingForFreeOfCharge: z.boolean().optional(),
  freeOfChargeReason: z.string().optional(),
  municipality: z.enum(MunicipalityChoice).optional(),
  numPersons: z.number().int({ error: "integer" }).optional(),
  purpose: z.number().optional(),
  reserveeEmail: optionalEmailField,
  reserveeFirstName: z.string().optional(),
  reserveeIdentifier: z.string().optional(),
  reserveeIsUnregisteredAssociation: z.boolean().optional(),
  reserveeLastName: z.string().optional(),
  reserveeOrganisationName: z.string().optional(),
  reserveePhone: z.string().optional(),
  reserveeType: z.enum(ReserveeType).optional(),
});

export function checkStartEndTime(
  data: Pick<TimeFormValuesT, "startTime" | "endTime">,
  context: z.RefinementCtx
): undefined {
  if (
    data.startTime &&
    data.endTime &&
    Number(data.startTime.replace(":", ".")) >= Number(data.endTime.replace(":", "."))
  ) {
    context.addIssue({
      code: "custom",
      path: ["endTime"],
      message: "End time needs to be after start time.",
    });
  }
}

export function checkReservationInterval(
  time: string | undefined,
  context: z.RefinementCtx,
  path: string,
  interval: number
): undefined {
  if (time && Number(time.slice(3)) % interval !== 0) {
    context.addIssue({
      code: "custom",
      path: [path],
      message: `${path} has to be in ${interval} minutes increments.`,
    });
  }
}

/// A separate schema for staff, because the form fields are not mandatory.
/// The date cannot be in the past, but the time can. For example, staff can reserve 10:00 today when it is 10:30.
export function getCreateStaffReservationFormSchema(interval: ReservationStartInterval) {
  return CreateStaffReservationFormSchema.extend(ReservationFormMetaSchema.shape)
    .superRefine((val, ctx) => checkStartEndTime(val, ctx))
    .superRefine((val, ctx) => checkReservationInterval(val.startTime, ctx, "startTime", getIntervalMinutes(interval)))
    .superRefine((val, ctx) => checkReservationInterval(val.endTime, ctx, "endTime", 15))
    .refine((s) => s.type, {
      path: ["type"],
      message: "Required",
    });
}

// The same time refinements as above, because a schema must be refined after the merge.
export function getTimeChangeFormSchemaRefined(interval: ReservationStartInterval) {
  return TimeFormSchema.superRefine((val, ctx) => checkStartEndTime(val, ctx))
    .superRefine((val, ctx) => checkReservationInterval(val.startTime, ctx, "startTime", getIntervalMinutes(interval)))
    .superRefine((val, ctx) => checkReservationInterval(val.endTime, ctx, "endTime", 15))
    .refine((s) => s.type, {
      path: ["type"],
      message: "Required",
    });
}

export type CreateStaffReservationFormValues = z.infer<ReturnType<typeof getCreateStaffReservationFormSchema>>;

export const ReservationChangeFormSchema = z
  .object({
    type: ReservationTypeSchema,
    seriesName: z.string(),
    comments: z.string(),
  })
  .extend(ReservationFormMetaSchema.shape);

export type ReservationChangeFormType = z.infer<typeof ReservationChangeFormSchema>;

const ContactInfoFormSchema = z.object({
  reserveeFirstName: z.string().min(2, "Required"),
  reserveeLastName: z.string().min(2, "Required"),
  reserveePhone: z.string().min(3, "Required"),
  reserveeEmail: emailField,
  // A reservation unit setting controls these fields, so they are optional in all forms.
  applyingForFreeOfCharge: z.boolean().optional(),
  freeOfChargeReason: z.string().optional(),
});

type SchemaParams = {
  minPersons: number;
  maxPersons: number;
  numPersonsRequired: boolean;
};

const ReserveeInfoFormSchema = (params: SchemaParams) =>
  z
    .object({
      reserveeType: z.enum(ReserveeType, { error: "Required" }),
      description: z
        .string()
        .transform(formatWhitespace)
        .refine((x) => x.length >= 3, { message: "Required" }),
      numPersons: z
        .number()
        .int({ error: "integer" })
        .min(params.minPersons, "Too small")
        .max(params.maxPersons, "Too large")
        .optional()
        .refine((x) => x != null || !params.numPersonsRequired, { message: "Required" }),
      // these are only required for organisations
      reserveeIdentifier: z.string(),
      reserveeIsUnregisteredAssociation: z.boolean(),
      reserveeOrganisationName: z.string(),
    })
    .extend(ContactInfoFormSchema.shape);

const PurposeFormSchema = (params: SchemaParams) =>
  z
    .object({
      purpose: z.number().min(1),
      municipality: z.enum(MunicipalityChoice, { error: "Required" }),
      name: z.string(), // not mandatory
    })
    .extend(ReserveeInfoFormSchema(params).shape);

const AgeGroupFormSchema = (params: SchemaParams) =>
  z
    .object({
      ageGroup: z.number().min(1),
    })
    .extend(PurposeFormSchema(params).shape);

const PkSchema = z.object({
  pk: z.number(),
});
// The min and max values do not change the type.
const PartialFormSchema = AgeGroupFormSchema({ minPersons: 1, maxPersons: 2, numPersonsRequired: false })
  .partial()
  .extend(PkSchema.shape);
export type ReservationFormValueT = z.infer<typeof PartialFormSchema>;

export function getReservationSchemaBase(formType: ReservationFormType) {
  switch (formType) {
    case ReservationFormType.ContactInfoForm:
      return () => ContactInfoFormSchema;
    case ReservationFormType.ReserveeInfoForm:
      return ReserveeInfoFormSchema;
    case ReservationFormType.PurposeForm:
      return PurposeFormSchema;
    case ReservationFormType.AgeGroupForm:
      return AgeGroupFormSchema;
  }
}

export function isNumPersonsRequired(reservationForm: ReservationFormType): boolean {
  switch (reservationForm) {
    case ReservationFormType.ContactInfoForm:
    case ReservationFormType.ReserveeInfoForm:
      return false;
    case ReservationFormType.PurposeForm:
    case ReservationFormType.AgeGroupForm:
      return true;
  }
}

/// The form fields of a form type, without refinements.
/// For ContactInfoForm it returns the ReserveeInfoForm schema, so that the refinements below type check.
function getReservationSchemaUnrefined(reservationUnit: ReservationUnitForRefinement) {
  const maxPersons = reservationUnit.maxPersons ?? Infinity;
  const minPersons = reservationUnit.minPersons ?? 1;
  const numPersonsRequired = isNumPersonsRequired(reservationUnit.reservationForm);
  switch (reservationUnit.reservationForm) {
    case ReservationFormType.ContactInfoForm:
    case ReservationFormType.ReserveeInfoForm:
      return ReserveeInfoFormSchema({ maxPersons, minPersons, numPersonsRequired });
    case ReservationFormType.PurposeForm:
      return PurposeFormSchema({ maxPersons, minPersons, numPersonsRequired });
    case ReservationFormType.AgeGroupForm:
      return AgeGroupFormSchema({ maxPersons, minPersons, numPersonsRequired });
  }
}

type ReservationUnitForRefinement = Pick<ReservationUnitNode, "reservationForm" | "minPersons" | "maxPersons">;

// The inferred type does not have a separate member for each of the four form types.
type ReservationSchemaT = ReturnType<typeof getReservationSchemaUnrefined> | typeof ContactInfoFormSchema;

function getReservationFormSchemaImpl(reservationUnit: ReservationUnitForRefinement): ReservationSchemaT {
  if (reservationUnit.reservationForm === ReservationFormType.ContactInfoForm) {
    return ContactInfoFormSchema.refine(
      (val) => !val.applyingForFreeOfCharge || (val.freeOfChargeReason != null && val.freeOfChargeReason.length > 0),
      {
        path: ["freeOfChargeReason"],
        message: "Required",
      }
    );
  }
  return getReservationSchemaUnrefined(reservationUnit)
    .refine((val) => val.reserveeType === ReserveeType.Individual || val.reserveeOrganisationName.length > 0, {
      path: ["reserveeOrganisationName"],
      message: "Required",
    })
    .refine(
      (val) =>
        val.reserveeType === ReserveeType.Individual ||
        (val.reserveeIsUnregisteredAssociation && val.reserveeType === ReserveeType.Nonprofit) ||
        val.reserveeIdentifier.length > 0,
      {
        path: ["reserveeIdentifier"],
        message: "Required",
      }
    )
    .refine(
      (val) => !val.applyingForFreeOfCharge || (val.freeOfChargeReason != null && val.freeOfChargeReason.length > 0),
      {
        path: ["freeOfChargeReason"],
        message: "Required",
      }
    );
}

export function getReservationFormSchema(reservationUnit: ReservationUnitForRefinement): ReservationSchemaT {
  return getReservationFormSchemaImpl(reservationUnit);
}

export type ReservationFormValues = z.infer<ReservationSchemaT>;
