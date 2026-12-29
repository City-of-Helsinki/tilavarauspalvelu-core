import { subDays } from "date-fns";
import { z } from "zod";
import { parseUIDate } from "../modules/date-utils";

const THREE_YEARS_MS = 3 * 365 * 24 * 60 * 60 * 1000;
const TIME_PATTERN = /^[0-2][0-9]:[0-5][0-9]$/;

export const emailField = z.email({ error: "invalidEmail" }).max(254);
// The backend rejects an invalid email, but accepts an empty one.
export const optionalEmailField = z.union([emailField, z.string().length(0)]).optional();

export function checkDateNotInPast(date: Date | null, context: z.RefinementCtx, path: string): void {
  if (date && date < subDays(new Date(), 1)) {
    context.addIssue({
      code: "custom",
      path: [path],
      message: "Date can't be in the past",
    });
  }
}

export function checkDateWithinThreeYears(date: Date | null, context: z.RefinementCtx, path: string): void {
  if (date && Math.abs(Date.now() - date.getTime()) > THREE_YEARS_MS) {
    context.addIssue({
      code: "custom",
      path: [path],
      message: "Date needs to be within three years.",
    });
  }
}

export function checkValidDateOnly(date: Date | null, context: z.RefinementCtx, path: string) {
  // The date parsers return null for an invalid date, so null is the usual case.
  if (date == null || Number.isNaN(date.getTime())) {
    context.addIssue({
      code: "custom",
      path: [path],
      message: "Invalid date",
    });
  }
}

export function checkValidDate(date: Date | null, context: z.RefinementCtx, path: string): void {
  checkValidDateOnly(date, context, path);
  checkDateWithinThreeYears(date, context, path);
}

export function checkValidFutureDate(date: Date | null, context: z.RefinementCtx, path: string): void {
  // Check the past first, so that the past error shows before the three year error.
  checkValidDateOnly(date, context, path);
  checkDateNotInPast(date, context, path);
  checkDateWithinThreeYears(date, context, path);
}

export function checkTimeStringFormat(
  data: string | undefined,
  context: z.RefinementCtx,
  path: ReadonlyArray<string | number>,
  errorKey?: string
) {
  if (!data) {
    context.addIssue({
      code: "custom",
      path: [...path],
      message: `Required`,
    });
  } else if (!TIME_PATTERN.test(data)) {
    context.addIssue({
      code: "custom",
      path: [...path],
      message: `${errorKey ?? path.join(".")} is not in time format.`,
    });
  } else if (Number(data.replace(":", ".")) >= 24) {
    context.addIssue({
      code: "custom",
      path: [...path],
      message: `${errorKey ?? path.join(".")} can't be more than 24 hours.`,
    });
  }
}

export function isLessThanMaybeDate(a?: string | null, b?: string | null): boolean {
  if (a == null || b == null) {
    return false;
  }
  const aDate = parseUIDate(a);
  const bDate = parseUIDate(b);
  if (aDate == null || bDate == null) {
    return false;
  }
  return aDate < bDate;
}
