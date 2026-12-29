import { endOfDay } from "date-fns";
import { z } from "zod";
import { getIntervalMinutes } from "ui/src/modules/conversion";
import { parseUIDate, fromUIDateTime, timeToMinutes } from "ui/src/modules/date-utils";
import { cleanHtmlContent, formatWhitespace, hasAtMostDecimals, stripHtml } from "ui/src/modules/helpers";
import { checkTimeStringFormat } from "ui/src/schemas/schemaCommon";
import {
  AccessType,
  AuthenticationType,
  ReservationUnitImageType,
  PaymentType,
  PriceUnit,
  ReservationFormType,
  ReservationKind,
  ReservationStartInterval,
  Weekday,
} from "@gql/gql-types";

const cleanHtmlWhitespace = (str: string) => {
  return cleanHtmlContent(formatWhitespace(str));
};

const PricingFormSchema = z.object({
  // pk <= 0 is a new pricing. Send it as undefined, because the backend ignores pk 0 without an error.
  pk: z.number(),
  // The saved price in effect today. The backend does not allow changes to it.
  isReadOnly: z.boolean(),
  taxLevel: z.number(),
  salesItem: z.number().nullable(),
  // The form can hide the price, so the paid price checks are in superRefine.
  // A check here would block the save with an error on a field that the handler does not see.
  price: z.number({ error: "Required" }),
  priceUnit: z.enum(PriceUnit).nullable(),
  canApplyForDiscount: z.boolean(),
  // A string in the UI format "d.M.yyyy" for the HDS date input.
  begins: z.string(),
  // Frontend only. A flag, because an invalid begin date cannot tell if the price is in the future.
  isFuture: z.boolean(),
  // Frontend only. It controls if the form shows the price. A new price has no value, so that it is not saved as free by accident.
  isPaid: z.boolean().nullable(),
  hasMaterialPrice: z.boolean(),
  materialPriceDescriptionFi: z
    .string()
    .transform(cleanHtmlWhitespace)
    .refine((x) => stripHtml(x).length <= 500, { message: "Too big. expected string to have <=500 characters" }),
  materialPriceDescriptionEn: z
    .string()
    .transform(cleanHtmlWhitespace)
    .refine((x) => stripHtml(x).length <= 500, { message: "Too big. expected string to have <=500 characters" }),
  materialPriceDescriptionSv: z
    .string()
    .transform(cleanHtmlWhitespace)
    .refine((x) => stripHtml(x).length <= 500, { message: "Too big. expected string to have <=500 characters" }),
});

export type PricingFormValues = z.infer<typeof PricingFormSchema>;

/// The price is paid and the form shows it. The form shows a future price only when the handler adds a price change.
/// The validation, the payment type and the pricing terms use this, so that they agree on which prices are paid.
export function isShownPaidPricing(
  pricing: Pick<PricingFormValues, "isPaid" | "isFuture">,
  { hasFuturePricing }: Readonly<{ hasFuturePricing: boolean }>
): boolean {
  return pricing.isPaid === true && (!pricing.isFuture || hasFuturePricing);
}

function validatePricing(
  data: PricingFormValues | undefined,
  context: z.RefinementCtx,
  path: ReadonlyArray<string | number>
) {
  if (data == null || data.isReadOnly) {
    return;
  }
  if (data.begins === "") {
    context.addIssue({
      message: "Required",
      path: [...path, "begins"],
      code: "custom",
    });
  }
  const date = parseUIDate(data.begins);
  if (date == null || Number.isNaN(date.getTime())) {
    context.addIssue({
      message: "Invalid date",
      path: [...path, "begins"],
      code: "custom",
    });
  }

  if (data.isFuture && date && date <= endOfDay(new Date())) {
    context.addIssue({
      message: "Begin needs to be in the future",
      path: [...path, "begins"],
      code: "custom",
    });
  }
  // A saved price can only begin in the future, so a new current price begins today or earlier
  if (!data.isFuture && date && date > endOfDay(new Date())) {
    context.addIssue({
      message: "Begin can't be in the future",
      path: [...path, "begins"],
      code: "custom",
    });
  }

  if (data.isPaid) {
    if (data.taxLevel <= 0) {
      context.addIssue({
        message: "taxLevel must be selected",
        path: [...path, "taxLevel"],
        code: "custom",
      });
    }
    if (data.priceUnit == null) {
      context.addIssue({
        message: "Required",
        path: [...path, "priceUnit"],
        code: "custom",
      });
    }

    if (data.hasMaterialPrice) {
      for (const fieldName of [
        "materialPriceDescriptionFi",
        "materialPriceDescriptionSv",
        "materialPriceDescriptionEn",
      ] as const) {
        if (stripHtml(data[fieldName]).length === 0) {
          context.addIssue({
            message: "Required",
            path: [...path, fieldName],
            code: "custom",
          });
        }
      }
    }
  }
}

const ImageFormSchema = z.object({
  pk: z.number().optional(),
  mediumUrl: z.string().optional(),
  imageUrl: z.string().optional(),
  imageType: z.enum(ReservationUnitImageType).optional(),
  originalImageType: z.enum(ReservationUnitImageType).optional(),
  bytes: z.instanceof(File).optional(),
  deleted: z.boolean().optional(),
});
export type ImageFormType = z.infer<typeof ImageFormSchema>;

// The backend saves times as "HH:mm:ss" and also accepts "HH:mm".
const ReservableTimeSchema = z.object({
  begin: z.string(),
  end: z.string(),
});

const SeasonalFormSchema = z.object({
  pk: z.number(),
  closed: z.boolean(),
  weekday: z.enum(Weekday),
  // unregister leaves undefined in the array. Undefined is not shown and not saved.
  // An empty time is shown but not saved. A valid time is shown and saved.
  reservableTimes: z.array(ReservableTimeSchema.optional()),
});
export type SeasonalFormType = z.infer<typeof SeasonalFormSchema>;

const AccessTypesFormSchema = z.object({
  pk: z.number().optional(),
  accessType: z.enum(AccessType),
  beginDate: z.string(),
});
export type AccessTypesFormType = z.infer<typeof AccessTypesFormSchema>;

function validateAccessTypes(accessTypeList: AccessTypesFormType[], context: z.RefinementCtx): void {
  const seenDateList: string[] = [];

  for (const accessType of accessTypeList) {
    const index = accessTypeList.indexOf(accessType);
    if (parseUIDate(accessType.beginDate) == null) {
      context.addIssue({
        code: "custom",
        message: "access type invalid beginDate",
        path: ["accessTypes", index, "beginDate"],
      });
    }

    if (seenDateList.includes(accessType.beginDate)) {
      context.addIssue({
        code: "custom",
        message: "access type duplicate beginDate",
        path: ["accessTypes", index, "beginDate"],
      });
    }
    seenDateList.push(accessType.beginDate);
  }
}

function validateSeasonalTimes(data: SeasonalFormType[], context: z.RefinementCtx): void {
  for (const season of data) {
    const index = data.indexOf(season);
    // A closed day saves no times, so skip it.
    if (season.closed) {
      continue;
    }
    // Skip empty times, because the form does not send them.
    let lastEnd: number | null = null;
    for (const reservableTime of season.reservableTimes) {
      const i = season.reservableTimes.indexOf(reservableTime);
      if (reservableTime == null) {
        continue;
      }
      if (reservableTime.begin == null && reservableTime.end == null) {
        continue;
      }
      if (reservableTime.begin === "" && reservableTime.end === "") {
        continue;
      }
      const path = ["seasons", index, "reservableTimes", i] as const;
      checkTimeStringFormat(reservableTime?.begin, context, [...path, "begin"], "time");
      checkTimeStringFormat(reservableTime?.end, context, [...path, "end"], "time");

      const beginTimeMinutes = timeToMinutes(reservableTime.begin);
      const endTimeMinutes = timeToMinutes(reservableTime.end);
      // this corresponds to the backend error: "Timeslot 1 begin and end time must be at 30 minute intervals."
      if (beginTimeMinutes % 30 !== 0) {
        context.addIssue({
          code: "custom",
          message: "time must be at 30 minute intervals",
          path: [...path, "begin"],
        });
      }
      if (endTimeMinutes % 30 !== 0) {
        context.addIssue({
          code: "custom",
          message: "time must be at 30 minute intervals",
          path: [...path, "end"],
        });
      }

      const beginMinutes = beginTimeMinutes;
      const endMinutes = endTimeMinutes;
      if (beginMinutes >= endMinutes && endMinutes !== 0) {
        context.addIssue({
          code: "custom",
          message: "Begin must be before end",
          path: [...path, "end"],
        });
      }

      if (i > 0) {
        if (lastEnd != null) {
          if (lastEnd === beginTimeMinutes) {
            context.addIssue({
              code: "custom",
              message: "Previous end can't be the same as next begin",
              // The design shows these errors on the previous end.
              path: [...path, "begin"],
            });
          }
          if (lastEnd === 0 || lastEnd > beginTimeMinutes) {
            context.addIssue({
              code: "custom",
              message: "Previous end must be before next begin",
              path: [...path, "begin"],
            });
          }
        }
        if (lastEnd == null) {
          context.addIssue({
            code: "custom",
            message: "Not allowed to add a second time without first",
            path: [...path, "begin"],
          });
        }
      }

      lastEnd = endTimeMinutes;
    }
  }
}

function validateDateTimeInterval({
  beginDate,
  beginTime,
  endDate,
  endTime,
  ctx,
  path,
}: {
  beginDate: string;
  beginTime: string;
  endDate: string;
  endTime: string;
  ctx: z.RefinementCtx;
  path: {
    beginDate: string;
    endDate: string;
    beginTime: string;
    endTime: string;
  };
}) {
  if (beginDate !== "" && beginTime === "") {
    ctx.addIssue({
      code: "custom",
      message: "Required",
      path: [path.beginTime],
    });
  }
  if (beginDate === "" && beginTime !== "") {
    ctx.addIssue({
      code: "custom",
      message: "Required",
      path: [path.beginDate],
    });
  }

  if (endDate !== "" && endTime === "") {
    ctx.addIssue({
      code: "custom",
      message: "Required",
      path: [path.endTime],
    });
  }
  if (endDate === "" && endTime !== "") {
    ctx.addIssue({
      code: "custom",
      message: "Required",
      path: [path.endDate],
    });
  }

  const begin = fromUIDateTime(beginDate, beginTime);
  const end = fromUIDateTime(endDate, endTime);
  if (beginDate !== "" && begin == null) {
    ctx.addIssue({
      code: "custom",
      message: "Invalid date",
      path: [path.beginDate],
    });
  }
  if (endDate !== "" && end == null) {
    ctx.addIssue({
      code: "custom",
      message: "Invalid date",
      path: [path.endDate],
    });
  }
  if (begin && end && begin >= end) {
    ctx.addIssue({
      code: "custom",
      message: `${path.beginDate} must be before end`,
      path: [path.beginDate],
    });
  }
}

const bufferTimeSchema = z.literal("noBuffer").or(z.literal("blocksWholeDay")).or(z.literal("bufferTimesSet"));

// blocksWholeDay is not an option, because the customer UI does not support it. The backend does.
export const BUFFER_TIME_OPTIONS = ["noBuffer", "bufferTimesSet"] as const;

export const ReservationUnitEditSchema = z
  .object({
    authentication: z.enum(AuthenticationType),
    bufferTimeAfter: z.number(),
    bufferTimeBefore: z.number(),
    bufferType: bufferTimeSchema,
    maxReservationsPerUser: z.number().int({ error: "integer" }).nullable(),
    maxPersons: z
      .number()
      .int({ error: "integer" })
      .min(0, { error: "Number must be greater than or equal to 0" })
      .nullable(),
    minPersons: z
      .number()
      .int({ error: "integer" })
      .min(0, { error: "Number must be greater than or equal to 0" })
      .nullable(),
    maxReservationDuration: z.number().nullable(),
    minReservationDuration: z.number().nullable(),
    pk: z.number(),
    publishBeginsDate: z.string(),
    publishBeginsTime: z.string(),
    publishEndsDate: z.string(),
    publishEndsTime: z.string(),
    reservationBeginsDate: z.string(),
    reservationBeginsTime: z.string(),
    reservationEndsDate: z.string(),
    reservationEndsTime: z.string(),
    requireAdultReservee: z.boolean(),
    requireReservationHandling: z.boolean(),
    reservationStartInterval: z.enum(ReservationStartInterval),
    reservationsMinDaysBefore: z.number({ error: "Required" }).int({ error: "integer" }),
    reservationsMaxDaysBefore: z.number(),
    reservationKind: z.enum(ReservationKind),
    contactInformation: z.string().max(500, { message: "Too big. expected string to have <=500 characters" }),
    reservationPendingInstructionsFi: z
      .string()
      .transform(cleanHtmlWhitespace)
      .refine((x) => stripHtml(x).length <= 4000, { message: "Too big. expected string to have <=4000 characters" }),
    reservationPendingInstructionsEn: z
      .string()
      .transform(cleanHtmlWhitespace)
      .refine((x) => stripHtml(x).length <= 4000, { message: "Too big. expected string to have <=4000 characters" }),
    reservationPendingInstructionsSv: z
      .string()
      .transform(cleanHtmlWhitespace)
      .refine((x) => stripHtml(x).length <= 4000, { message: "Too big. expected string to have <=4000 characters" }),
    reservationConfirmedInstructionsEn: z
      .string()
      .transform(cleanHtmlWhitespace)
      .refine((x) => stripHtml(x).length <= 4000, { message: "Too big. expected string to have <=4000 characters" }),
    reservationConfirmedInstructionsFi: z
      .string()
      .transform(cleanHtmlWhitespace)
      .refine((x) => stripHtml(x).length <= 4000, { message: "Too big. expected string to have <=4000 characters" }),
    reservationConfirmedInstructionsSv: z
      .string()
      .transform(cleanHtmlWhitespace)
      .refine((x) => stripHtml(x).length <= 4000, { message: "Too big. expected string to have <=4000 characters" }),
    reservationCancelledInstructionsFi: z
      .string()
      .transform(cleanHtmlWhitespace)
      .refine((x) => stripHtml(x).length <= 4000, { message: "Too big. expected string to have <=4000 characters" }),
    reservationCancelledInstructionsEn: z
      .string()
      .transform(cleanHtmlWhitespace)
      .refine((x) => stripHtml(x).length <= 4000, { message: "Too big. expected string to have <=4000 characters" }),
    reservationCancelledInstructionsSv: z
      .string()
      .transform(cleanHtmlWhitespace)
      .refine((x) => stripHtml(x).length <= 4000, { message: "Too big. expected string to have <=4000 characters" }),
    descriptionFi: z
      .string()
      .transform(cleanHtmlWhitespace)
      .refine((x) => stripHtml(x).length <= 4000, { message: "Too big. expected string to have <=4000 characters" }),
    descriptionEn: z
      .string()
      .transform(cleanHtmlWhitespace)
      .refine((x) => stripHtml(x).length <= 4000, { message: "Too big. expected string to have <=4000 characters" }),
    descriptionSv: z
      .string()
      .transform(cleanHtmlWhitespace)
      .refine((x) => stripHtml(x).length <= 4000, { message: "Too big. expected string to have <=4000 characters" }),
    nameFi: z.string().min(1, { message: "Required" }).max(80),
    nameEn: z.string().max(80),
    nameSv: z.string().max(80),
    // Not required. The backend accepts null but not an empty string.
    notesWhenApplyingFi: z
      .string()
      .transform(cleanHtmlWhitespace)
      .refine((x) => stripHtml(x).length <= 2000, { message: "Too big. expected string to have <=2000 characters" }),
    notesWhenApplyingEn: z
      .string()
      .transform(cleanHtmlWhitespace)
      .refine((x) => stripHtml(x).length <= 2000, { message: "Too big. expected string to have <=2000 characters" }),
    notesWhenApplyingSv: z
      .string()
      .transform(cleanHtmlWhitespace)
      .refine((x) => stripHtml(x).length <= 2000, { message: "Too big. expected string to have <=2000 characters" }),
    spaces: z.array(z.number()).refine((x) => x.length > 0, { message: "Required" }),
    resources: z.array(z.number()),
    equipments: z.array(z.number()),
    intendedUses: z.array(z.number()),
    pricings: z.array(PricingFormSchema),
    paymentType: z.enum(PaymentType).nullable(),
    seasons: z.array(SeasonalFormSchema),
    // The backend requires a type when the reservation unit is not a draft.
    reservationUnitType: z.number().nullable(),
    cancellationRule: z.number().nullable(),
    // Terms pks are actually slugs
    paymentTerms: z.string().prefault("").nonoptional(),
    pricingTerms: z.string().nullable(),
    cancellationTerms: z.string().prefault("").nonoptional(),
    serviceSpecificTerms: z.string().prefault("").nonoptional(),
    reservationForm: z.enum(ReservationFormType).optional(),
    surfaceArea: z.number({ error: "Required" }).int({ error: "integer" }),
    images: z.array(ImageFormSchema),
    isDraft: z.boolean(),
    // The prices of a shared pricing group are not edited in this form
    isSharedPricingGroup: z.boolean(),
    // Frontend only. These show the optional fields and decide if the form sends them.
    hasFuturePricing: z.boolean(),
    hasScheduledPublish: z.boolean(),
    hasPublishBegins: z.boolean(),
    hasPublishEnds: z.boolean(),
    hasScheduledReservation: z.boolean(),
    hasReservationBegins: z.boolean(),
    hasReservationEnds: z.boolean(),
    hasBufferTimeBefore: z.boolean(),
    hasBufferTimeAfter: z.boolean(),
    hasCancellationRule: z.boolean(),
    accessTypes: z.array(AccessTypesFormSchema),
  })
  .superRefine((v, ctx) => {
    validateAccessTypes(v.accessTypes, ctx);

    // Drafts also require seasonal times validation
    if (v.reservationKind !== ReservationKind.Direct) {
      validateSeasonalTimes(v.seasons, ctx);
    }

    // Drafts require this validation, but only if it's directly bookable
    if (v.reservationKind !== ReservationKind.Season) {
      if (
        v.minReservationDuration != null &&
        v.maxReservationDuration != null &&
        v.minReservationDuration > v.maxReservationDuration
      ) {
        ctx.addIssue({
          code: "custom",
          message: "Min reservation duration must be less than max duration",
          path: ["maxReservationDuration"],
        });
      }

      if (v.minReservationDuration != null) {
        const minDurationMinutes = Math.floor(v.minReservationDuration / 60);
        if (minDurationMinutes < getIntervalMinutes(v.reservationStartInterval)) {
          ctx.addIssue({
            code: "custom",
            message: "duration can't be less than reservation start interval",
            path: ["minReservationDuration"],
          });
        }
        if (minDurationMinutes % getIntervalMinutes(v.reservationStartInterval) !== 0) {
          ctx.addIssue({
            code: "custom",
            message: "duration must be a multiple of the reservation start interval",
            path: ["minReservationDuration"],
          });
        }
      }

      if (v.maxReservationDuration != null) {
        const maxDurationMinutes = Math.floor(v.maxReservationDuration / 60);
        if (maxDurationMinutes % getIntervalMinutes(v.reservationStartInterval) !== 0) {
          ctx.addIssue({
            code: "custom",
            message: "duration must be a multiple of the reservation start interval",
            path: ["maxReservationDuration"],
          });
        }
        if (maxDurationMinutes < getIntervalMinutes(v.reservationStartInterval)) {
          ctx.addIssue({
            code: "custom",
            message: "duration can't be less than reservation start interval",
            path: ["maxReservationDuration"],
          });
        }
      }
    }

    // A paid price must be above zero, also in a draft. Else the handler chooses paid and the price is saved as free.
    for (let i = 0; i < v.pricings.length; i++) {
      const pricing = v.pricings[i];
      if (
        pricing == null ||
        pricing.isReadOnly ||
        v.isSharedPricingGroup ||
        !isShownPaidPricing(pricing, { hasFuturePricing: v.hasFuturePricing })
      ) {
        continue;
      }
      if (Number.isNaN(pricing.price)) {
        ctx.addIssue({
          message: "must be a number",
          path: ["pricings", i, "price"],
          code: "custom",
        });
      } else if (pricing.price <= 0) {
        ctx.addIssue({
          message: "Number must be greater than 0",
          path: ["pricings", i, "price"],
          code: "custom",
        });
      } else if (!hasAtMostDecimals(pricing.price, 2)) {
        // the backend saves the price with 2 decimals
        ctx.addIssue({
          message: "At most 2 decimals",
          path: ["pricings", i, "price"],
          code: "custom",
        });
      }
    }

    if (v.isDraft) {
      return;
    }

    const isOnlinePayment = v.paymentType === PaymentType.Online || v.paymentType === PaymentType.OnlineOrInvoice;
    for (let i = 0; i < v.pricings.length; i++) {
      const pricing = v.pricings[i];
      // The prices of a shared pricing group are not edited or sent, so the form has only placeholders for them
      if (pricing == null || v.isSharedPricingGroup || (pricing.isFuture && !v.hasFuturePricing)) {
        continue;
      }
      validatePricing(pricing, ctx, ["pricings", i]);
      if (pricing.isPaid == null) {
        ctx.addIssue({
          message: "Required",
          path: ["pricings", i, "isPaid"],
          code: "custom",
        });
      }
      // The webshop needs the sales item for the accounting of a paid price
      if (!pricing.isReadOnly && pricing.isPaid && isOnlinePayment && pricing.salesItem == null) {
        ctx.addIssue({
          message: "Required",
          path: ["pricings", i, "salesItem"],
          code: "custom",
        });
      }
    }

    if (v.accessTypes.length === 0) {
      ctx.addIssue({
        code: "custom",
        message: "access types are required for publish",
        path: ["accessTypes"],
      });
    }

    if (v.reservationKind !== ReservationKind.Season) {
      if (v.minReservationDuration == null) {
        ctx.addIssue({
          code: "custom",
          message: "Required",
          path: ["minReservationDuration"],
        });
      }
      if (v.maxReservationDuration == null) {
        ctx.addIssue({
          code: "custom",
          message: "Required",
          path: ["maxReservationDuration"],
        });
      }
      if (v.reservationsMinDaysBefore == null) {
        ctx.addIssue({
          code: "custom",
          message: "Required",
          path: ["reservationsMinDaysBefore"],
        });
      }
      if (v.reservationsMaxDaysBefore == null || v.reservationsMaxDaysBefore === 0) {
        ctx.addIssue({
          code: "custom",
          message: "Required",
          path: ["reservationsMaxDaysBefore"],
        });
      }
      if (v.reservationStartInterval == null) {
        ctx.addIssue({
          code: "custom",
          message: "Required",
          path: ["reservationStartInterval"],
        });
      }
      if (v.authentication == null) {
        ctx.addIssue({
          code: "custom",
          message: "Required",
          path: ["authentication"],
        });
      }
      if (v.reservationForm == null) {
        ctx.addIssue({
          code: "custom",
          message: "Required",
          path: ["reservationForm"],
        });
      }
    }

    if (v.hasScheduledPublish) {
      validateDateTimeInterval({
        beginDate: v.hasPublishBegins ? v.publishBeginsDate : "",
        beginTime: v.hasPublishBegins ? v.publishBeginsTime : "",
        endDate: v.hasPublishEnds ? v.publishEndsDate : "",
        endTime: v.hasPublishEnds ? v.publishEndsTime : "",
        ctx,
        path: {
          beginDate: "publishBeginsDate",
          endDate: "publishEndsDate",
          beginTime: "publishBeginsTime",
          endTime: "publishEndsTime",
        },
      });
    }
    if (v.hasScheduledReservation) {
      validateDateTimeInterval({
        beginDate: v.hasReservationBegins ? v.reservationBeginsDate : "",
        beginTime: v.hasReservationBegins ? v.reservationBeginsTime : "",
        endDate: v.hasReservationEnds ? v.reservationEndsDate : "",
        endTime: v.hasReservationEnds ? v.reservationEndsTime : "",
        ctx,
        path: {
          beginDate: "reservationBeginsDate",
          endDate: "reservationEndsDate",
          beginTime: "reservationBeginsTime",
          endTime: "reservationEndsTime",
        },
      });
    }

    // the backend error on mutation: "Not draft state reservation unit must have one or more space or resource",
    if (v.spaces.length === 0 && v.resources.length === 0) {
      ctx.addIssue({
        code: "custom",
        message: "Required",
        path: ["spaces"],
      });
    }
    if (v.reservationUnitType == null) {
      ctx.addIssue({
        code: "custom",
        message: "Required",
        path: ["reservationUnitType"],
      });
    }
    if (v.nameEn === "") {
      ctx.addIssue({
        code: "custom",
        message: "Required",
        path: ["nameEn"],
      });
    }
    if (v.nameSv === "") {
      ctx.addIssue({
        code: "custom",
        message: "Required",
        path: ["nameSv"],
      });
    }
    for (const fieldName of ["descriptionFi", "descriptionSv", "descriptionEn"] as const) {
      const stripped = stripHtml(v[fieldName]);
      if (stripped.length === 0) {
        ctx.addIssue({
          code: "custom",
          path: [fieldName],
          message: "Message cannot be shorter than 1 characters",
        });
      }
    }

    if (v.maxPersons && v.minPersons && v.maxPersons < v.minPersons) {
      ctx.addIssue({
        code: "custom",
        message: "Max persons must be greater than min persons",
        path: ["maxPersons"],
      });
    }

    const paidPricingList = v.pricings.filter((p) => isShownPaidPricing(p, { hasFuturePricing: v.hasFuturePricing }));
    const isPaid = paidPricingList.length > 0;
    const hasDiscount = paidPricingList.some((p) => p.canApplyForDiscount);
    if (hasDiscount && v.pricingTerms == null) {
      ctx.addIssue({
        code: "custom",
        message: "Required",
        path: ["pricingTerms"],
      });
    }
    if (isPaid && !v.isSharedPricingGroup && v.paymentType == null) {
      ctx.addIssue({
        code: "custom",
        message: "Required",
        path: ["paymentType"],
      });
    }
  });

export type ReservationUnitEditFormValues = z.infer<typeof ReservationUnitEditSchema>;
