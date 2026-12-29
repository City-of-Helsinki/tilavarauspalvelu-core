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
  context: z.RefinementCtx
) {
  const start = fromUIDateTime(data.activeFrom, data.activeFromTime);
  const end = fromUIDateTime(data.activeUntil, data.activeUntilTime);
  if (start && end && start > end) {
    context.addIssue({
      code: "custom",
      // Use one path only. More paths hide the error message.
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
    // The backend limits the length. The checks strip the HTML first. Only the Finnish message is required.
    messageFi: getHTMLMessageSchema(1, NOTIFICATION_MAX_MESSAGE_LENGTH),
    messageEn: getHTMLMessageSchema(0, NOTIFICATION_MAX_MESSAGE_LENGTH),
    messageSv: getHTMLMessageSchema(0, NOTIFICATION_MAX_MESSAGE_LENGTH),
    // These enums have no empty value, so the user must choose one.
    targetGroup: z.enum(BannerNotificationTarget, { error: "Required" }),
    level: z.enum(BannerNotificationLevel, { error: "Required" }),
    pk: z.number(),
  })
  // A published notification needs both dates. A draft can leave a date empty. The form fills in the times.
  .superRefine((x, ctx) => {
    if (!x.isDraft || x.activeFrom !== "") {
      checkTimeStringFormat(x.activeFromTime, ctx, ["activeFromTime"]);
      checkValidDate(parseUIDate(x.activeFrom), ctx, "activeFrom");
    }
  })
  // Only a draft can end in the past.
  .superRefine((x, ctx) => {
    if (!x.isDraft || x.activeUntil !== "") {
      checkTimeStringFormat(x.activeUntilTime, ctx, ["activeUntilTime"]);
      if (x.isDraft) {
        checkValidDate(parseUIDate(x.activeUntil), ctx, "activeUntil");
      } else {
        checkValidFutureDate(parseUIDate(x.activeUntil), ctx, "activeUntil");
      }
    }
  })
  .superRefine((val, ctx) => checkStartIsBeforeEnd(val, ctx));

export type NotificationFormType = z.infer<typeof NotificationFormSchema>;
