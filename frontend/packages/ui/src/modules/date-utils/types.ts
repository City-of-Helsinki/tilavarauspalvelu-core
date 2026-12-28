import type { TFunction } from "next-i18next/pages";
import type { LocalizationLanguages } from "../urlBuilder";

export type TimeStruct = {
  hours?: number | null;
  minutes?: number | null;
  seconds?: number | null;
};

export type CommonDateOptions = {
  t?: TFunction;
  locale?: LocalizationLanguages | "fi" | "sv" | "en";
};

export type FormatDateOptions = {
  includeWeekday?: boolean;
  showYear?: boolean;
} & CommonDateOptions;

export type FormatDateTimeOptions = {
  includeWeekday?: boolean;
  includeTimeSeparator?: boolean;
  showYear?: boolean;
} & CommonDateOptions;

export type FormatDateRangeOptions = {
  showEndDate?: boolean;
  showYear?: boolean;
} & FormatDateOptions;

export type FormatDateTimeRangeOptions = {
  showEndDate?: boolean;
  showYear?: boolean;
} & FormatDateTimeOptions;

export type ApplicationReservationDateTime = {
  date: Date;
  time: string;
  dayOfWeek: string;
  isModified: boolean;
};
