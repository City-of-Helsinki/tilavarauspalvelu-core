import { gql } from "@apollo/client";
import { addDays, addMinutes, getHours, getMinutes, isAfter, isBefore, isSameDay, set, sub } from "date-fns";
import { uniq } from "lodash-es";
import type { TFunction } from "i18next";
import { getIntervalMinutes } from "@ui/modules/conversion";
import {
  parseApiDate,
  parseApiDateAsHelsinkiStartOfDay,
  parseStringTimeStruct,
  timeToMinutes,
} from "@ui/modules/date-utils";
import { getTranslation, dayMax, dayMin, filterNonNullable, formatTimeStruct } from "@ui/modules/helpers";
import type { LocalizationLanguages } from "@ui/modules/urlBuilder";
import { ReservationKind, ReservationUnitPublishingState, ReservationUnitReservationState } from "@gql/gql-types";
import type {
  AvailableTimesReservationUnitFieldsFragment,
  BlockingReservationFieldsFragment,
  EquipmentFieldsFragment,
  IsReservableFieldsFragment,
  NotReservableFieldsFragment,
  ReservationUnitAccessTypeNode,
  ReservationUnitNode,
  ReservationStartInterval,
} from "@gql/gql-types";
import { dateToKey, isRangeReservable } from "@/modules/reservable";
import type { ReservableMap, RoundPeriod } from "@/modules/reservable";

export function isReservationUnitPublished(reservationUnit: Pick<ReservationUnitNode, "publishingState">): boolean {
  const { publishingState } = reservationUnit;

  switch (publishingState) {
    case ReservationUnitPublishingState.Published:
    case ReservationUnitPublishingState.ScheduledHiding:
      return true;
    case ReservationUnitPublishingState.Archived:
    case ReservationUnitPublishingState.Draft:
    case ReservationUnitPublishingState.Hidden:
    case ReservationUnitPublishingState.ScheduledPeriod:
    case ReservationUnitPublishingState.ScheduledPublishing:
      return false;
  }
}

const equipmentCategoryOrder = [
  "Huonekalut",
  "Keittiö",
  "Liikunta- ja pelivälineet",
  "Tekniikka",
  "Pelikonsoli",
  "Liittimet",
  "Muu",
] as const;

export function getEquipmentCategories(
  equipment: Readonly<Array<Pick<EquipmentFieldsFragment, "category">>>
): string[] {
  if (!equipment || equipment.length === 0) {
    return [];
  }
  const categoryList: Array<(typeof equipmentCategoryOrder)[number]> = filterNonNullable(
    equipment.map((n) => {
      const categoryName = n.category?.nameFi as (typeof equipmentCategoryOrder)[number];
      const index = equipmentCategoryOrder.indexOf(categoryName);
      if (index === -1) {
        return "Muu";
      }
      return equipmentCategoryOrder[index];
    })
  );

  categoryList.sort((a, b) => {
    const left = equipmentCategoryOrder.indexOf(a);
    const right = equipmentCategoryOrder.indexOf(b);
    return left - right;
  });

  return uniq(categoryList);
}

function isEquipmentInCategory(equipment: EquipmentFieldsFragment, category: string): boolean {
  if (equipment.category.nameFi == null) {
    return false;
  }
  if (equipment.category.nameFi === category) {
    return true;
  }
  return category === "Muu" && !equipmentCategoryOrder.some((order) => order === equipment.category.nameFi);
}

// Sorts by the Finnish name in each category, in all languages.
export function getEquipmentList(
  equipmentList: Readonly<EquipmentFieldsFragment[]>,
  lang: LocalizationLanguages
): string[] {
  if (equipmentList.length === 0) {
    return [];
  }

  const categoryList = getEquipmentCategories(equipmentList);

  const sortedEquipment = categoryList.flatMap((category) =>
    equipmentList
      .filter((n) => isEquipmentInCategory(n, category))
      .sort((a, b) => (a.nameFi && b.nameFi ? a.nameFi.localeCompare(b.nameFi) : 0))
  );

  return sortedEquipment.map((n) => getTranslation(n, "name", lang));
}

/// True if the date is on the start day of the time span, or between its start and end.
export function isInTimeSpan(date: Date, timeSpan: NonNullable<ReservationUnitNode["reservableTimeSpans"]>[0]) {
  const { startDatetime, endDatetime } = timeSpan ?? {};

  if (!startDatetime || !endDatetime) return false;
  const startDate = new Date(startDatetime);
  const endDate = new Date(endDatetime);
  if (isSameDay(date, startDate)) return true;
  if (isBefore(date, startDate)) return false;
  if (isAfter(date, endDate)) return false;
  return true;
}

export function getDayIntervals(
  startTime: { h: number; m: number },
  endTime: { h: number; m: number },
  interval: ReservationStartInterval
): Array<{ h: number; m: number }> {
  // An end of 00:00 means the end of the day.
  const nEnd = endTime.h === 0 && endTime.m === 0 ? { h: 23, m: 59 } : endTime;
  const iMins = getIntervalMinutes(interval);

  const start = startTime;
  const end = nEnd;

  const startMins = start.h * 60 + start.m;
  const endMins = end.h * 60 + end.m;

  const intervalList: Array<{ h: number; m: number }> = [];
  for (let i = startMins; i < endMins; i += iMins) {
    // An interval cannot go past the end. The + 1 lets an end of 23:59 work as 00:00.
    if (i + iMins > endMins + 1) {
      break;
    }
    const minutes = i % 60;
    const hours = (i - minutes) / 60;
    intervalList.push({ h: hours, m: minutes });
  }
  return intervalList;
}

export type PossibleTimesCommonProps = Readonly<{
  reservableTimes: Readonly<ReservableMap>;
  reservationUnit: Omit<IsReservableFieldsFragment, "reservableTimeSpans">;
  activeApplicationRounds: ReadonlyArray<RoundPeriod>;
  duration: number;
  blockingReservations: ReadonlyArray<BlockingReservationFieldsFragment>;
}>;
export type GetPossibleTimesForDayProps = {
  date: Readonly<Date>;
} & PossibleTimesCommonProps;

// The reservable start times of the day, in HH:mm format.
export function getPossibleTimesForDay({
  reservableTimes,
  date,
  reservationUnit,
  activeApplicationRounds: activeApplicationRoundList,
  duration,
  blockingReservations: blockingReservationList,
}: GetPossibleTimesForDayProps): Array<{ label: string; value: string }> {
  const interval = reservationUnit.reservationStartInterval;
  const allTimeList: Array<{ h: number; m: number }> = [];
  const slotsForDay = reservableTimes.get(dateToKey(date)) ?? [];
  for (const slot of slotsForDay) {
    const startDate = slot.start;
    const endDate = slot.end;
    const begin = isSameDay(startDate, date) ? startDate : set(date, { hours: 0, minutes: 0 });
    const end = isSameDay(endDate, date) ? endDate : set(date, { hours: 23, minutes: 59 });

    const start: { h: number; m: number } = {
      h: getHours(begin),
      m: getMinutes(begin),
    };
    const e: { h: number; m: number } = {
      h: getHours(end),
      m: getMinutes(end),
    };
    const intervalList = getDayIntervals(start, e, interval);
    allTimeList.push(...intervalList);
  }

  const realDuration = duration >= getIntervalMinutes(interval) ? duration : getIntervalMinutes(interval);
  return filterNonNullable(
    allTimeList
      .filter((span) => {
        const { h: slotH, m: slotM } = span;
        const slotDate = new Date(date);
        slotDate.setHours(slotH, slotM, 0, 0);
        if (slotDate < new Date()) {
          return false;
        }
        const isReservable = isRangeReservable({
          blockingReservations: blockingReservationList,
          range: {
            start: slotDate,
            end: addMinutes(slotDate, realDuration),
          },
          reservationUnit,
          reservableTimes,
          activeApplicationRounds: activeApplicationRoundList,
        });
        return isReservable;
      })
      .map((time) => convertTimeToOptions(time))
  );
}

function convertTimeToOptions(time: { h: number; m: number }): { label: string; value: string } | null {
  const { h, m } = time;
  if (h < 0 || m < 0) {
    return null;
  }
  const label = formatTimeStruct({ hour: h, minute: m });
  return { label, value: label };
}

export type LastPossibleReservationDateProps = Pick<
  IsReservableFieldsFragment,
  "reservationsMaxDaysBefore" | "reservableTimeSpans" | "reservationEndsAt"
>;

export function getLastPossibleReservationDate(reservationUnit: LastPossibleReservationDateProps): Date | null {
  if (!reservationUnit) {
    return null;
  }
  const { reservationsMaxDaysBefore, reservableTimeSpans: reservableTimeSpanList, reservationEndsAt } = reservationUnit;
  if (!reservableTimeSpanList?.length) {
    return null;
  }

  const lastPossibleReservationDate =
    reservationsMaxDaysBefore != null && reservationsMaxDaysBefore > 0
      ? addDays(new Date(), reservationsMaxDaysBefore)
      : undefined;
  const reservationUnitNotReservable = reservationEndsAt ? new Date(reservationEndsAt) : undefined;
  const endDateTime = reservableTimeSpanList.at(-1)?.endDatetime ?? undefined;
  const lastOpeningDate = endDateTime ? new Date(endDateTime) : new Date();
  return dayMin([reservationUnitNotReservable, lastPossibleReservationDate, lastOpeningDate]) ?? null;
}

export const AVILABLE_TIMES_RESERVATION_UNIT_FRAGMENT = gql`
  fragment AvailableTimesReservationUnitFields on ReservationUnitNode {
    ...IsReservableFields
    reservationsMinDaysBefore
    reservationsMaxDaysBefore
  }
`;

export type AvailableTimesProps = {
  start: Date;
  duration: number;
  reservationUnit: AvailableTimesReservationUnitFieldsFragment;
  reservableTimes: ReservableMap;
  activeApplicationRounds: ReadonlyArray<RoundPeriod>;
  blockingReservations: ReadonlyArray<BlockingReservationFieldsFragment>;
  isFromStartOfDay?: boolean;
};

function getAvailableTimesForDay({
  start,
  duration,
  reservationUnit,
  reservableTimes: reservableTimeMap,
  activeApplicationRounds: activeApplicationRoundList,
  blockingReservations: blockingReservationList,
}: AvailableTimesProps): string[] {
  if (!reservationUnit) {
    return [];
  }
  const [timeHours, timeMinutesRaw] = [0, 0];

  const timeMinutes = Math.min(59, timeMinutesRaw);
  const slotList = getPossibleTimesForDay({
    reservableTimes: reservableTimeMap,
    date: start,
    reservationUnit,
    activeApplicationRounds: activeApplicationRoundList,
    duration,
    blockingReservations: blockingReservationList,
  });
  return filterNonNullable(
    slotList.map((n) => {
      const slot = parseStringTimeStruct(n.label);
      const startDate = new Date(start);
      startDate.setHours(slot?.hours ?? 0, slot?.minutes ?? 0, 0, 0);
      const endDate = addMinutes(startDate, duration ?? 0);
      const startTime = new Date(start);
      startTime.setHours(timeHours, timeMinutes, 0, 0);
      const isReservable = isRangeReservable({
        range: {
          start: startDate,
          end: endDate,
        },
        reservationUnit,
        reservableTimes: reservableTimeMap,
        activeApplicationRounds: activeApplicationRoundList,
        blockingReservations: blockingReservationList,
      });

      return isReservable && !isBefore(startDate, startTime) ? n.label : null;
    })
  );
}

export function getNextAvailableTime(props: AvailableTimesProps): Date | null {
  const { start, reservationUnit, reservableTimes: reservableTimeMap } = props;
  if (reservationUnit == null) {
    return null;
  }
  const { reservationsMinDaysBefore, reservationsMaxDaysBefore } = reservationUnit;

  const minReservationDate = addDays(new Date(), reservationsMinDaysBefore ?? 0);
  const possibleEndDay = getLastPossibleReservationDate(reservationUnit);
  const endDay = possibleEndDay ? addDays(possibleEndDay, 1) : undefined;
  // A gap between application rounds with no reservable times is not handled. It does not occur in real data.
  const openAfterRound: Date | undefined = props.activeApplicationRounds.reduce<Date | undefined>((acc, round) => {
    if (round.reservationPeriodEndDate == null) {
      return acc;
    }
    // The start of the last round day is enough here. isRangeReservable rejects the round days later.
    const end = parseApiDateAsHelsinkiStartOfDay(round.reservationPeriodEndDate);
    const begin = parseApiDateAsHelsinkiStartOfDay(round.reservationPeriodBeginDate);
    if (end == null || begin == null) {
      return acc;
    }
    if (isBefore(end, minReservationDate)) {
      return acc;
    }
    if (acc == null) {
      return end;
    }
    // Both values are the start of a day in Helsinki, so compare them as is.
    // A local startOfDay would move them to a different day outside Helsinki.
    // skip non-overlapping ranges
    if (begin > acc) {
      return acc;
    }
    return dayMax([acc, end]);
  }, undefined);

  let minDay = new Date(dayMax([minReservationDate, start, openAfterRound]) ?? minReservationDate);

  // Find the first possible day
  let openTimeList = reservableTimeMap.get(dateToKey(minDay)) ?? [];
  const iterator = reservableTimeMap.entries();
  while (openTimeList.length === 0) {
    const result = iterator.next();
    if (result.done) {
      return null;
    }
    if (endDay != null && isAfter(minDay, endDay)) {
      return null;
    }

    const {
      value: [_key, value],
    } = result;
    const startValue = value[0]?.start;
    if (startValue) {
      // the map contains all the days, skip the ones before the minDay
      if (isBefore(startValue, minDay)) {
        continue;
      }
      minDay = startValue;
      openTimeList = reservableTimeMap.get(dateToKey(minDay)) ?? [];
    }
  }
  if (openTimeList.length === 0) {
    return null;
  }

  const interval = openTimeList[0];
  const intervalStart = interval?.start;
  const startDay = dayMax([intervalStart, minDay]) ?? minDay;

  // Search at most 2 years ahead. A max days before value makes the search shorter.
  const MAX_DAYS = 2 * 365;
  const maxDaysBefore = reservationsMaxDaysBefore ?? 0;
  const maxDays = maxDaysBefore > 0 ? maxDaysBefore : MAX_DAYS;

  // Find the first possible time for that day, continue for each day until we find one
  for (let i = 0; i < maxDays; i++) {
    const singleDay = addDays(startDay, i);
    // This check removes the times that are already reserved.
    const availableTimesForDay = getAvailableTimesForDay({
      ...props,
      start: singleDay,
    });
    const hasAvailableTimes = availableTimesForDay.length > 0;
    if (hasAvailableTimes) {
      const startDatetime = availableTimesForDay[0];
      const minutes = timeToMinutes(startDatetime ?? "");
      return set(singleDay, { hours: 0, minutes });
    }
  }

  return null;
}

export function getReservationUnitReservableState(reservationUnit: NotReservableFieldsFragmentNarrow):
  | {
      isReservable: false;
      reason: string;
    }
  | { isReservable: true; reason: null } {
  if (!reservationUnit) {
    return {
      isReservable: false,
      reason: "reservationUnit is null",
    };
  }

  const reason = getNotReservableReason(reservationUnit);
  const isReservable = reason == null;
  if (isReservable) {
    return {
      isReservable,
      reason: null,
    };
  }

  return {
    isReservable: false,
    reason,
  };
}

export const NOT_RESERVABLE_FIELDS_FRAGMENT = gql`
  fragment NotReservableFields on ReservationUnitNode {
    ...IsReservableFields
    reservationState
    reservationKind
  }
`;

export type NotReservableFieldsFragmentNarrow = Omit<
  NotReservableFieldsFragment,
  | "bufferTimeBefore"
  | "bufferTimeAfter"
  | "reservationStartInterval"
  | "reservationEndsAt"
  | "reservationsMaxDaysBefore"
  | "reservationsMinDaysBefore"
  | "maxPersons"
  | "minPersons"
>;

function getNotReservableReason(reservationUnit: NotReservableFieldsFragmentNarrow): string | null {
  const {
    minReservationDuration,
    maxReservationDuration,
    reservationKind,
    reservationState,
    reservableTimeSpans: reservableTimeSpanList,
    reservationBeginsAt,
  } = reservationUnit;

  if (
    reservationState !== ReservationUnitReservationState.Reservable &&
    reservationState !== ReservationUnitReservationState.ScheduledClosing
  ) {
    return "reservationUnit is not reservable";
  }
  const reservationBegins = reservationBeginsAt ? new Date(reservationBeginsAt) : null;
  const hasReservableTimes = (reservableTimeSpanList?.length ?? 0) > 0;
  if (!hasReservableTimes) {
    return "reservationUnit has no reservable times";
  }
  // No reservationBeginsAt means no limit.
  if (reservationBegins != null && reservationBegins > new Date()) {
    return "reservationUnit reservation begins in future";
  }
  if (!minReservationDuration || !maxReservationDuration) {
    return "reservationUnit has no min/max reservation duration";
  }
  if (reservationKind === ReservationKind.Season) {
    return "reservationUnit is only available for seasonal booking";
  }
  return null;
}

type AccessTypeDurations = Pick<ReservationUnitAccessTypeNode, "beginDate" | "accessType" | "pk">;
type AccessTypeDurationsExtended = {
  accessType: string;
  pk: number | null;
  beginDate: Date;
  endDate: Date | null;
};

export function getReservationUnitAccessPeriods(
  accessTypeList: Readonly<AccessTypeDurations[]>
): Readonly<AccessTypeDurationsExtended[]> {
  type nextEndDateIterator = {
    nextEndDate: Date | null;
    array: AccessTypeDurationsExtended[];
  };
  const accessTypeDurationDateList = filterNonNullable(
    accessTypeList.map((aT) => {
      const begin = parseApiDate(aT.beginDate);
      if (begin == null) {
        return null;
      }
      return {
        type: aT.accessType,
        pk: aT.pk,
        begin,
        end: null as Date | null,
      };
    })
  );

  return accessTypeDurationDateList.reduceRight<nextEndDateIterator>(
    (acc, aT) => {
      const endDate = acc.nextEndDate ? sub(acc.nextEndDate, { days: 1 }) : null;
      const beginDate = aT.begin;
      const accessTypeWithEndDate = {
        ...aT,
        accessType: aT.type,
        pk: aT.pk,
        beginDate: aT.begin,
        endDate,
      };
      acc.nextEndDate = beginDate;
      acc.array.unshift(accessTypeWithEndDate);
      return { nextEndDate: acc.nextEndDate, array: acc.array };
    },
    { nextEndDate: null, array: [] }
  ).array;
}

// Format an approximation of days based on the number of days
export function formatNDays(t: TFunction, days: number): string {
  if (days <= 0) {
    return "";
  }
  if (days < 14) {
    return t("common:days", { count: Math.floor(days) });
  }

  if (days < 30) {
    const weeks = Math.floor(days / 7);
    return t("common:weeks", { count: weeks });
  }

  const months = Math.floor(days / 30);
  return t("common:months", { count: months });
}
