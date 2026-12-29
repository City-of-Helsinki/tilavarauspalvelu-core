import { z } from "zod";
import { getIntervalMinutes } from "ui/src/modules/conversion";
import { parseUIDate } from "ui/src/modules/date-utils";
import {
  checkReservationInterval,
  checkStartEndTime,
  checkDateNotInPast,
  checkTimeStringFormat,
  ReservationTypeSchema,
  ReservationFormMetaSchema,
} from "ui/src/schemas";
import { Weekday } from "@gql/gql-types";
import type { ReservationStartInterval } from "@gql/gql-types";

// Zod cannot merge a schema after a refinement. So validate with the refined schema and use the merged ones only for types.

// Zod runs the refinements only after the base schema passes. To check a part early, use a partial or a split schema.

const TimeSelectionSchemaBase = z.object({
  startingDate: z.string(),
  endingDate: z.string(),
  startTime: z.string(),
  endTime: z.string(),
  repeatOnDays: z.array(z.enum(Weekday)).min(1, { error: "Array must contain at least 1 element(s)" }).max(7),
  repeatPattern: z.literal("weekly").or(z.literal("biweekly")),
});

export type TimeSelectionFormValues = z.infer<typeof TimeSelectionSchemaBase>;

const ReservationSeriesFormSchema = z
  .object({
    type: ReservationTypeSchema,
    seriesName: z.string().max(255),
    comments: z.string().max(500),
    enableBufferTimeBefore: z.boolean(),
    enableBufferTimeAfter: z.boolean(),
  })
  .extend(TimeSelectionSchemaBase.shape);

const convertToDate = (date?: string): Date | null => (date ? parseUIDate(date) : null);

const dateIsBefore = (date: Date | null, other: Date | null) => date && other && date.getTime() < other.getTime();

export function getReservationSeriesSchema(interval: ReservationStartInterval) {
  return (
    ReservationSeriesFormSchema.extend(ReservationFormMetaSchema.shape)
      .superRefine((val, ctx) => checkDateNotInPast(convertToDate(val.startingDate), ctx, "startingDate"))
      .superRefine((val, ctx) => checkDateNotInPast(convertToDate(val.endingDate), ctx, "endingDate"))
      .refine((s) => dateIsBefore(convertToDate(s.startingDate), convertToDate(s.endingDate)), {
        path: ["endingDate"],
        message: "Start date can't be after end date.",
      })
      .superRefine((val, ctx) => checkTimeStringFormat(val.startTime, ctx, ["startTime"]))
      .superRefine((val, ctx) => checkTimeStringFormat(val.endTime, ctx, ["endTime"]))
      .superRefine((val, ctx) =>
        checkReservationInterval(val.startTime, ctx, "startTime", getIntervalMinutes(interval))
      )
      .superRefine((val, ctx) => checkReservationInterval(val.endTime, ctx, "endTime", 15))
      .superRefine((val, ctx) => checkStartEndTime(val, ctx))
      // Our own email check that also accepts an empty string. The base schema does not work for a series.
      .superRefine((val, ctx) => {
        const emailValidator = z.union([z.email(), z.string().length(0)]).optional();
        const result = emailValidator.safeParse(val.reserveeEmail);
        if (!result.success) {
          ctx.addIssue({
            code: "custom",
            validation: "email",
            path: ["reserveeEmail"],
          });
        }
      })
  );
}

export type ReservationSeriesFormValues = z.infer<ReturnType<typeof getReservationSeriesSchema>>;

const RescheduleReservationSeriesFormSchema = z
  .object({
    enableBufferTimeBefore: z.boolean(),
    enableBufferTimeAfter: z.boolean(),
    type: ReservationTypeSchema,
  })
  .extend(TimeSelectionSchemaBase.shape);

export type RescheduleReservationSeriesForm = z.infer<typeof RescheduleReservationSeriesFormSchema>;

export function getRescheduleReservationSeriesSchema(interval: ReservationStartInterval) {
  return (
    RescheduleReservationSeriesFormSchema
      // The start date cannot change, so it is not checked for the past.
      .superRefine((val, ctx) => checkDateNotInPast(convertToDate(val.endingDate), ctx, "endingDate"))
      .refine((s) => dateIsBefore(convertToDate(s.startingDate), convertToDate(s.endingDate)), {
        path: ["endingDate"],
        message: "Start date can't be after end date.",
      })
      .superRefine((val, ctx) => checkTimeStringFormat(val.startTime, ctx, ["startTime"]))
      .superRefine((val, ctx) => checkTimeStringFormat(val.endTime, ctx, ["endTime"]))
      .superRefine((val, ctx) =>
        checkReservationInterval(val.startTime, ctx, "startTime", getIntervalMinutes(interval))
      )
      .superRefine((val, ctx) => checkReservationInterval(val.endTime, ctx, "endTime", 15))
      .superRefine((val, ctx) => checkStartEndTime(val, ctx))
  );
}
