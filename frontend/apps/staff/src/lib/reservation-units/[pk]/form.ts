import { addDays } from "date-fns";
import { WEEKDAYS_SORTED } from "ui/src/modules/const";
import {
  parseApiDate,
  parseUIDate,
  fromUIDateTime,
  formatApiDate,
  formatDate,
  formatTime,
} from "ui/src/modules/date-utils";
import { convertTime, filterNonNullable, toNumber } from "ui/src/modules/helpers";
import { AuthenticationType, PriceUnit, ReservationKind, ReservationStartInterval } from "@gql/gql-types";
import type {
  OwnPricingInputSerializerInput,
  ReservationUnitEditQuery,
  UpdateApplicationRoundTimeSlotSerializerInput,
  ReservationUnitAccessTypeSerializerInput,
} from "@gql/gql-types";
import type {
  AccessTypesFormType,
  ImageFormType,
  PricingFormValues,
  ReservationUnitEditFormValues,
  SeasonalFormType,
} from "@/schemas";
import { getOwnPricings } from "./pricing";
import type { OwnPriceComponent, OwnPricings } from "./pricing";
import type { TaxLevelOption } from "./PricingSection";

type QueryData = ReservationUnitEditQuery["reservationUnit"];
type Node = NonNullable<QueryData>;

function convertBegins(begins?: string) {
  const date = begins != null && begins !== "" ? parseApiDate(begins) : undefined;
  const today = new Date();
  if (date != null) {
    return formatDate(date);
  }
  return formatDate(today);
}

function convertPriceComponent(
  component: OwnPriceComponent,
  { isFuture }: Readonly<{ isFuture: boolean }>
): PricingFormValues {
  const price = toNumber(component.amount) ?? 0;
  return {
    pk: component.pk ?? 0,
    isReadOnly: !isFuture,
    taxLevel: component.taxLevel.pk ?? 0,
    salesItem: component.salesItem?.pk ?? null,
    price,
    isPaid: price > 0,
    isFuture,
    priceUnit: component.priceUnit,
    canApplyForDiscount: component.canApplyForDiscount,
    begins: convertBegins(component.validFrom),
    hasMaterialPrice: !!component.materialPriceDescriptionFi,
    materialPriceDescriptionFi: component.materialPriceDescriptionFi ?? "",
    materialPriceDescriptionEn: component.materialPriceDescriptionEn ?? "",
    materialPriceDescriptionSv: component.materialPriceDescriptionSv ?? "",
  };
}

function createNewPricing(pk: number, { isFuture }: Readonly<{ isFuture: boolean }>): PricingFormValues {
  return {
    pk,
    isReadOnly: false,
    taxLevel: 0,
    salesItem: null,
    price: 0,
    isFuture,
    isPaid: null,
    priceUnit: null,
    canApplyForDiscount: false,
    begins: isFuture ? formatDate(addDays(new Date(), 1)) : formatDate(new Date()),
    hasMaterialPrice: false,
    materialPriceDescriptionFi: "",
    materialPriceDescriptionEn: "",
    materialPriceDescriptionSv: "",
  };
}

/// The form has the current price and at least one future price, because the frontend can not add prices.
/// Negative pks are new prices.
/// A new current price is only possible when the reservation unit has no price in effect today.
/// A saved price can only begin in the future.
function convertPricingList(ownPricings: OwnPricings | null): PricingFormValues[] {
  if (ownPricings == null) {
    return [createNewPricing(-1, { isFuture: false }), createNewPricing(-2, { isFuture: true })];
  }
  const { current, futureList } = ownPricings;
  const priceList = [
    ...(current != null ? [convertPriceComponent(current, { isFuture: false })] : []),
    ...futureList.map((component) => convertPriceComponent(component, { isFuture: true })),
  ];
  // Without a price today, for example a draft with only a future price, staff must be able to add one to publish
  if (current == null) {
    priceList.unshift(createNewPricing(-1, { isFuture: false }));
  }
  if (!priceList.some((p) => p.isFuture)) {
    priceList.push(createNewPricing(-2, { isFuture: true }));
  }
  return priceList;
}

function convertImage(image?: Node["images"][0]): ImageFormType {
  return {
    pk: image?.pk ?? 0,
    imageUrl: image?.imageUrl ?? undefined,
    mediumUrl: image?.mediumUrl ?? undefined,
    imageType: image?.imageType ?? undefined,
    originalImageType: image?.imageType ?? undefined,
    bytes: undefined,
  };
}

// Always return all 7 days
// Always return at least one reservableTime
function convertSeasonalList(
  data: NonNullable<Node["applicationRoundTimeSlots"]>
): ReservationUnitEditFormValues["seasons"] {
  return WEEKDAYS_SORTED.map((weekday) => {
    const season = data.find((s) => s.weekday === weekday);
    const timeList = filterNonNullable(season?.reservableTimes).map((reservableTimes) => ({
      begin: convertTime(reservableTimes.begin),
      end: convertTime(reservableTimes.end),
    }));

    return {
      pk: season?.pk ?? 0,
      weekday: weekday,
      closed: season?.isClosed ?? false,
      reservableTimes: timeList.length > 0 ? timeList : [{ begin: "", end: "" }],
    };
  });
}

function convertAccessTypes(accessTypeList: NonNullable<Node["accessTypes"]>): AccessTypesFormType[] {
  return accessTypeList.map((at) => ({
    pk: at?.pk ?? undefined,
    accessType: at.accessType,
    beginDate: convertBegins(at.beginDate),
  }));
}

export function convertReservationUnit(data?: Node): ReservationUnitEditFormValues {
  const ownPricings = data != null ? getOwnPricings(data, new Date()) : null;
  return {
    bufferType:
      data?.reservationBlockWholeDay === true
        ? "blocksWholeDay"
        : data?.bufferTimeAfter || data?.bufferTimeBefore
          ? "bufferTimesSet"
          : "noBuffer",
    bufferTimeAfter: data?.bufferTimeAfter ?? 0,
    bufferTimeBefore: data?.bufferTimeBefore ?? 0,
    maxReservationsPerUser: data?.maxReservationsPerUser ?? null,
    maxPersons: data?.maxPersons ?? null,
    minPersons: data?.minPersons ?? null,
    maxReservationDuration: data?.maxReservationDuration ?? null,
    minReservationDuration: data?.minReservationDuration ?? null,
    pk: data?.pk ?? 0,
    // Date split for ui components
    publishBeginsDate: data?.publishBeginsAt ? formatDate(new Date(data.publishBeginsAt)) : "",
    publishBeginsTime: data?.publishBeginsAt ? formatTime(new Date(data.publishBeginsAt)) : "",
    publishEndsDate: data?.publishEndsAt ? formatDate(new Date(data.publishEndsAt)) : "",
    publishEndsTime: data?.publishEndsAt ? formatTime(new Date(data.publishEndsAt)) : "",
    reservationBeginsDate: data?.reservationBeginsAt ? formatDate(new Date(data.reservationBeginsAt)) : "",
    reservationBeginsTime: data?.reservationBeginsAt ? formatTime(new Date(data.reservationBeginsAt)) : "",
    reservationEndsDate: data?.reservationEndsAt ? formatDate(new Date(data.reservationEndsAt)) : "",
    reservationEndsTime: data?.reservationEndsAt ? formatTime(new Date(data.reservationEndsAt)) : "",
    requireAdultReservee: data?.requireAdultReservee ?? false,
    requireReservationHandling: data?.requireReservationHandling ?? false,
    reservationStartInterval: data?.reservationStartInterval ?? ReservationStartInterval.Interval_15Minutes,
    reservationsMinDaysBefore: data?.reservationsMinDaysBefore ?? 0,
    reservationsMaxDaysBefore: data?.reservationsMaxDaysBefore ?? 0,
    reservationKind: data?.reservationKind ?? ReservationKind.DirectAndSeason,
    contactInformation: data?.contactInformation ?? "",
    reservationPendingInstructionsFi: data?.reservationPendingInstructionsFi ?? "",
    reservationPendingInstructionsEn: data?.reservationPendingInstructionsEn ?? "",
    reservationPendingInstructionsSv: data?.reservationPendingInstructionsSv ?? "",
    reservationConfirmedInstructionsFi: data?.reservationConfirmedInstructionsFi ?? "",
    reservationConfirmedInstructionsEn: data?.reservationConfirmedInstructionsEn ?? "",
    reservationConfirmedInstructionsSv: data?.reservationConfirmedInstructionsSv ?? "",
    reservationCancelledInstructionsFi: data?.reservationCancelledInstructionsFi ?? "",
    reservationCancelledInstructionsEn: data?.reservationCancelledInstructionsEn ?? "",
    reservationCancelledInstructionsSv: data?.reservationCancelledInstructionsSv ?? "",
    descriptionFi: data?.descriptionFi ?? "",
    descriptionEn: data?.descriptionEn ?? "",
    descriptionSv: data?.descriptionSv ?? "",
    nameFi: data?.nameFi ?? "",
    nameEn: data?.nameEn ?? "",
    nameSv: data?.nameSv ?? "",
    notesWhenApplyingFi: data?.notesWhenApplyingFi ?? "",
    notesWhenApplyingEn: data?.notesWhenApplyingEn ?? "",
    notesWhenApplyingSv: data?.notesWhenApplyingSv ?? "",
    spaces: filterNonNullable(data?.spaces?.map((s) => s?.pk)),
    resources: filterNonNullable(data?.resources?.map((r) => r?.pk)),
    equipments: filterNonNullable(data?.equipments?.map((e) => e?.pk)),
    intendedUses: filterNonNullable(data?.intendedUses?.map((p) => p?.pk)),
    surfaceArea: data?.surfaceArea ?? 0,
    authentication: data?.authentication ?? AuthenticationType.Weak,
    reservationUnitType: data?.reservationUnitType?.pk ?? null,
    reservationForm: data?.reservationForm,
    paymentTerms: data?.paymentTerms?.pk ?? "",
    pricingTerms: data?.pricingTerms?.pk ?? null,
    serviceSpecificTerms: data?.serviceSpecificTerms?.pk ?? "",
    cancellationTerms: data?.cancellationTerms?.pk ?? "",
    cancellationRule: data?.cancellationRule?.pk ?? null,
    pricings: convertPricingList(ownPricings),
    paymentType: data?.paymentType ?? null,
    isSharedPricingGroup: ownPricings?.isShared ?? false,
    images: filterNonNullable(data?.images).map((i) => convertImage(i)),
    isDraft: data?.isDraft ?? false,
    seasons: convertSeasonalList(filterNonNullable(data?.applicationRoundTimeSlots)),
    hasFuturePricing: (ownPricings?.futureList.length ?? 0) > 0,
    hasScheduledPublish: data?.publishBeginsAt != null || data?.publishEndsAt != null,
    hasScheduledReservation: data?.reservationBeginsAt != null || data?.reservationEndsAt != null,
    hasPublishBegins: data?.publishBeginsAt != null,
    hasPublishEnds: data?.publishEndsAt != null,
    hasReservationBegins: data?.reservationBeginsAt != null,
    hasReservationEnds: data?.reservationEndsAt != null,
    hasBufferTimeBefore: !!data?.bufferTimeBefore,
    hasBufferTimeAfter: !!data?.bufferTimeAfter,
    hasCancellationRule: data?.cancellationRule != null,
    accessTypes: convertAccessTypes(filterNonNullable(data?.accessTypes)),
  };
}

const isReservableTime = (t?: SeasonalFormType["reservableTimes"][0]) => t && t.begin && t.end;

function maybeToApiDateTime(date: string, time: string): string | null {
  const dateTime = fromUIDateTime(date, time);
  return dateTime != null ? dateTime.toISOString() : null;
}

// Too hard to type this because of two separate mutations that have optional fields in them
export function transformReservationUnit(values: ReservationUnitEditFormValues, taxLevelOptionList: TaxLevelOption[]) {
  const {
    pk,
    isDraft,
    surfaceArea,
    reservationKind,
    reservationEndsDate,
    reservationEndsTime,
    reservationBeginsDate,
    reservationBeginsTime,
    publishBeginsDate,
    publishBeginsTime,
    publishEndsDate,
    publishEndsTime,
    minReservationDuration,
    maxReservationDuration,
    pricings: pricingList,
    hasFuturePricing,
    isSharedPricingGroup,
    hasScheduledPublish,
    hasScheduledReservation,
    hasPublishBegins,
    hasPublishEnds,
    hasReservationBegins,
    hasReservationEnds,
    hasBufferTimeBefore,
    hasBufferTimeAfter,
    hasCancellationRule,
    bufferType,
    bufferTimeAfter,
    bufferTimeBefore,
    cancellationRule,
    seasons: seasonList,
    accessTypes: accessTypesForm,
    images: imageList, // images are updated with a separate mutation
    ...vals
  } = values;

  // This mutation does not take pks, not even for a change. Other mutations do.
  const applicationRoundTimeSlotList: UpdateApplicationRoundTimeSlotSerializerInput[] = seasonList
    .filter((s) => s.reservableTimes.some(isReservableTime) || s.closed)
    .map((s) => ({
      weekday: s.weekday,
      isClosed: s.closed,
      reservableTimes: !s.closed ? filterNonNullable(s.reservableTimes.filter(isReservableTime)) : [],
    }));

  const accessTypeList: ReservationUnitAccessTypeSerializerInput[] = filterNonNullable(
    accessTypesForm.map((at) => ({
      pk: at.pk,
      accessType: at.accessType,
      beginDate: formatApiDate(parseUIDate(at.beginDate) || new Date()) || "",
    }))
  );

  return {
    ...vals,
    ...(pk > 0 ? { pk } : {}),
    name: vals.nameFi.trim(),
    surfaceArea: surfaceArea != null && surfaceArea > 0 ? Math.floor(surfaceArea) : null,
    reservationBeginsAt:
      hasScheduledReservation && hasReservationBegins
        ? maybeToApiDateTime(reservationBeginsDate, reservationBeginsTime)
        : null,
    reservationEndsAt:
      hasScheduledReservation && hasReservationEnds
        ? maybeToApiDateTime(reservationEndsDate, reservationEndsTime)
        : null,
    publishBeginsAt:
      hasScheduledPublish && hasPublishBegins ? maybeToApiDateTime(publishBeginsDate, publishBeginsTime) : null,
    publishEndsAt: hasScheduledPublish && hasPublishEnds ? maybeToApiDateTime(publishEndsDate, publishEndsTime) : null,
    // A season reservation unit does not use the durations.
    // An old value can fail the validation when the reservation interval changes.
    minReservationDuration: reservationKind !== ReservationKind.Season ? minReservationDuration : null,
    maxReservationDuration: reservationKind !== ReservationKind.Season ? maxReservationDuration : null,
    reservationBlockWholeDay: bufferType === "blocksWholeDay",
    bufferTimeAfter: hasBufferTimeAfter && bufferType === "bufferTimesSet" ? bufferTimeAfter : 0,
    bufferTimeBefore: hasBufferTimeBefore && bufferType === "bufferTimesSet" ? bufferTimeBefore : 0,
    reservationKind,
    isDraft,
    cancellationRule: hasCancellationRule ? cancellationRule : null,
    // Prices that are not sent are deleted, so a shared pricing group gets no prices from this form
    ...(isSharedPricingGroup
      ? {}
      : {
          // A price without the choice of paid or free is not saved, so a draft is not saved as free by accident
          ownPricings: pricingList
            .filter((p) => (!p.isFuture || hasFuturePricing) && p.isPaid != null)
            .map((p) => transformPricing(p, taxLevelOptionList)),
        }),
    accessTypes: accessTypeList,
    applicationRoundTimeSlots: applicationRoundTimeSlotList,
  };
}

function transformPricing(
  values: PricingFormValues,
  taxLevelOptionList: TaxLevelOption[]
): OwnPricingInputSerializerInput {
  // The mutation needs a valid taxLevel, also for a free price.
  // A free price has no selected taxLevel, so use the first option.
  const taxLevel = values.taxLevel > 0 ? values.taxLevel : (taxLevelOptionList[0]?.pk ?? 0);
  if (taxLevel === 0) {
    throw new Error("Tax level is required for pricing");
  }

  // The validation makes sure that a paid price is above zero
  const isPaid = values.isPaid === true;
  const begins = parseUIDate(values.begins) ?? new Date();
  return {
    ...(values.pk > 0 ? { pk: values.pk } : {}),
    begins: formatApiDate(begins) ?? "",
    amount: isPaid ? values.price.toString() : "0",
    priceUnit: values.priceUnit ?? PriceUnit.Fixed,
    taxLevel,
    salesItem: isPaid ? values.salesItem : null,
    // A discount is only possible for a paid price
    canApplyForDiscount: isPaid && values.canApplyForDiscount,
    materialPriceDescriptionFi: values.hasMaterialPrice ? values.materialPriceDescriptionFi : "",
    materialPriceDescriptionEn: values.hasMaterialPrice ? values.materialPriceDescriptionEn : "",
    materialPriceDescriptionSv: values.hasMaterialPrice ? values.materialPriceDescriptionSv : "",
  };
}
