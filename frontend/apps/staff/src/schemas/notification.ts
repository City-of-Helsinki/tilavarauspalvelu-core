import { z } from "zod";
import { fromUIDateTime, parseUIDate } from "ui/src/modules/date-utils";
import { cleanHtmlContent, formatWhitespace, stripHtml } from "ui/src/modules/helpers";
import { checkValidDate, checkValidFutureDate, checkTimeStringFormat } from "ui/src/schemas/schemaCommon";
import { BannerNotificationLevel, BannerNotificationTarget } from "@gql/gql-types";

export const NOTIFICATION_MAX_MESSAGE_LENGTH = 500;

function checkStartIsBeforeEnd(
  data: {
    activeFrom: string;
    activeUntil: string;
    activeFromTime: string;
    activeUntilTime: string;
  },
  ctx: z.RefinementCtx
) {
  const start = fromUIDateTime(data.activeFrom, data.activeFromTime);
  const end = fromUIDateTime(data.activeUntil, data.activeUntilTime);
  if (start && end && start > end) {
    ctx.addIssue({
      code: "custom",
      // NOTE Don't add to multiple paths, it hides the error message
      path: ["activeUntil"],
      message: "End time needs to be after start time.",
    });
  }
}

function getHTMLMessageSchema(minLength: number, maxLength: number) {
  return z
    .string()
    .refine((x) => stripHtml(x).length >= minLength, {
      error: `Required`,
    })
    .refine((x) => stripHtml(x).length <= maxLength, {
      error: `Message cannot be longer than ${maxLength} characters`,
    })
    .transform(formatWhitespace)
    .transform(cleanHtmlContent);
}

export const NotificationFormSchema = z
  .object({
    name: z.string().min(1, { error: "Required" }).max(100),
    inFuture: z.boolean(),
    isDraft: z.boolean(),
    activeFrom: z.string(),
    activeFromTime: z.string(),
    activeUntil: z.string(),
    activeUntilTime: z.string(),
    // NOTE max length is because backend doesn't allow over 1000 characters
    // strip HTML when validating string length
    // for now only finnish is mandatory but all have max length
    messageFi: getHTMLMessageSchema(1, NOTIFICATION_MAX_MESSAGE_LENGTH),
    messageEn: getHTMLMessageSchema(0, NOTIFICATION_MAX_MESSAGE_LENGTH),
    messageSv: getHTMLMessageSchema(0, NOTIFICATION_MAX_MESSAGE_LENGTH),
    // refinement is not empty for these two (not having empty as an option forces a default value)
    targetGroup: z.enum(BannerNotificationTarget, { error: "Required" }),
    level: z.enum(BannerNotificationLevel, { error: "Required" }),
    pk: z.number(),
  })
  // skip date time validation for drafts if both fields are empty
  // if draft and time or date input validate both (can't construct date without both)
  // published requires a DateTime (past is fine)
  .superRefine((x, ctx) => {
    if (!x.isDraft && (x.activeFrom !== "" || x.activeFromTime !== "")) {
      checkTimeStringFormat(x.activeFromTime, ctx, ["activeFromTime"]);
      checkValidDate(parseUIDate(x.activeFrom), ctx, "activeFrom");
    }
  })
  // End time can't be in the past unless it's a draft
  .superRefine((x, ctx) => {
    if (!x.isDraft && (x.activeUntil !== "" || x.activeUntilTime !== "")) {
      checkTimeStringFormat(x.activeUntilTime, ctx, ["activeUntilTime"]);
      if (!x.isDraft) {
        checkValidFutureDate(parseUIDate(x.activeUntil), ctx, "activeUntil");
      } else {
        checkValidDate(parseUIDate(x.activeUntil), ctx, "activeUntil");
      }
    }
  })
  .superRefine((val, ctx) => checkStartIsBeforeEnd(val, ctx));

export type NotificationFormType = z.infer<typeof NotificationFormSchema>;
