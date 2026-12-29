import { z } from "zod";
import { parseUIDate } from "ui/src/modules/date-utils";
import {
  OrderStatusWithFree,
  ReservationStateChoice,
  ReservationTypeChoice,
  ReservationUnitPublishingState,
} from "@gql/gql-types";

// The error messages are keys in forms:errors
const INVALID_DATE = "Invalid date";
const INVALID_DATE_RANGE = "End date can't be before begin date";
const INVALID_NUMBER_RANGE = "Max can't be less than min";

// A search filter can be empty. An empty number input gives null.
const optionalNumber = z.number().min(0, { error: "Number must be greater than or equal to 0" }).nullish();
const optionalInteger = z
  .number()
  .int({ error: "integer" })
  .min(0, { error: "Number must be greater than or equal to 0" })
  .nullish();
const optionalUIDate = z
  .string()
  .nullish()
  .refine((value) => value == null || value === "" || parseUIDate(value) != null, { error: INVALID_DATE });

function checkNumberRange(
  min: number | null | undefined,
  max: number | null | undefined,
  context: z.RefinementCtx,
  path: string
): void {
  if (min != null && max != null && min > max) {
    context.addIssue({ code: "custom", path: [path], message: INVALID_NUMBER_RANGE });
  }
}

function checkDateRange(
  begin: string | null | undefined,
  end: string | null | undefined,
  context: z.RefinementCtx,
  path: string
): void {
  // An invalid date has its own error
  const beginDate = begin ? parseUIDate(begin) : null;
  const endDate = end ? parseUIDate(end) : null;
  if (beginDate != null && endDate != null && endDate < beginDate) {
    context.addIssue({ code: "custom", path: [path], message: INVALID_DATE_RANGE });
  }
}

export const ReservationSearchFormSchema = z
  .object({
    reservationType: z.array(z.enum(ReservationTypeChoice)),
    state: z.array(z.enum(ReservationStateChoice)),
    reservationUnit: z.array(z.number()),
    search: z.string().nullish(),
    dateGte: optionalUIDate,
    dateLte: optionalUIDate,
    unit: z.array(z.number()),
    reservationUnitType: z.array(z.number()),
    minPrice: optionalNumber,
    maxPrice: optionalNumber,
    orderStatus: z.array(z.enum(OrderStatusWithFree)),
    createdAtGte: optionalUIDate,
    createdAtLte: optionalUIDate,
    recurring: z.enum(["only", "onlyNot"]).nullish(),
    freeOfCharge: z.boolean().nullish(),
  })
  .superRefine((val, ctx) => checkDateRange(val.dateGte, val.dateLte, ctx, "dateLte"))
  .superRefine((val, ctx) => checkDateRange(val.createdAtGte, val.createdAtLte, ctx, "createdAtLte"))
  .superRefine((val, ctx) => checkNumberRange(val.minPrice, val.maxPrice, ctx, "maxPrice"));

export type ReservationSearchFormValues = z.infer<typeof ReservationSearchFormSchema>;

export const ReservationUnitSearchFormSchema = z
  .object({
    search: z.string(),
    unit: z.array(z.number()),
    reservationUnitType: z.array(z.number()),
    reservationUnitState: z.array(z.enum(ReservationUnitPublishingState)),
    unitGroup: z.array(z.number()),
    maxPersonsGte: optionalInteger,
    maxPersonsLte: optionalInteger,
    surfaceAreaGte: optionalInteger,
    surfaceAreaLte: optionalInteger,
  })
  .superRefine((val, ctx) => checkNumberRange(val.maxPersonsGte, val.maxPersonsLte, ctx, "maxPersonsLte"))
  .superRefine((val, ctx) => checkNumberRange(val.surfaceAreaGte, val.surfaceAreaLte, ctx, "surfaceAreaLte"));

export type ReservationUnitSearchFormValues = z.infer<typeof ReservationUnitSearchFormSchema>;
