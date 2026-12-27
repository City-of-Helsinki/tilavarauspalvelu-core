import { addYears, isBefore, startOfDay } from "date-fns";
import { z } from "zod";
import { parseUIDate, timeToMinutes } from "ui/src/modules/date-utils";

export function getSearchDateLimits() {
  const today = startOfDay(new Date());
  return { min: today, max: addYears(today, 2) };
}

// Returns a translation key if the date is not valid
function checkDate(value: string): string | null {
  const date = parseUIDate(value);
  const { min, max } = getSearchDateLimits();
  if (date == null) {
    return "dateSelector:errors.dateInvalid";
  }
  if (date < min) {
    return "dateSelector:errors.dateIsTooSmall";
  }
  if (date > max) {
    return "dateSelector:errors.dateIsTooBig";
  }
  return null;
}

export const SingleSearchFormSchema = z
  .object({
    intendedUses: z.array(z.number()),
    units: z.array(z.number()),
    equipments: z.array(z.number()),
    reservationUnitTypes: z.array(z.number()),
    accessTypes: z.array(z.string()),
    timeBegin: z.string().nullable(),
    timeEnd: z.string().nullable(),
    startDate: z.string().nullable(),
    endDate: z.string().nullable(),
    duration: z.number().nullable(),
    personsAllowed: z
      .number()
      .int({ error: "forms:integerNumPersons" })
      .min(1, { error: "forms:minNumPersons" })
      .nullable(),
    showOnlyReservable: z.boolean(),
    textSearch: z.string(),
  })
  .superRefine((val, ctx) => {
    // The message is not displayed. TimeRangePicker shows its own error.
    if (val.timeBegin && val.timeEnd && timeToMinutes(val.timeBegin) >= timeToMinutes(val.timeEnd)) {
      ctx.addIssue({
        code: "custom",
        path: ["timeEnd"],
        message: "searchForm:beginTimeIsBeforeEndTime",
      });
    }
    const startDateError = val.startDate ? checkDate(val.startDate) : null;
    if (startDateError != null) {
      ctx.addIssue({ code: "custom", path: ["startDate"], message: startDateError });
    }
    const endDateError = val.endDate ? checkDate(val.endDate) : null;
    if (endDateError != null) {
      ctx.addIssue({ code: "custom", path: ["endDate"], message: endDateError });
    }
    const startDate = parseUIDate(val.startDate ?? "");
    const endDate = parseUIDate(val.endDate ?? "");
    if (startDate != null && endDate != null && isBefore(endDate, startDate)) {
      ctx.addIssue({
        code: "custom",
        path: ["endDate"],
        message: "dateSelector:errors.endDateBeforeStartDate",
      });
    }
  });

export type SingleSearchFormValues = z.infer<typeof SingleSearchFormSchema>;
