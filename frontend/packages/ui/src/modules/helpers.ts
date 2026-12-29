import { isAfter, isBefore } from "date-fns";
import sanitizeHtml from "sanitize-html";
import type { OptionInProps } from "hds-react";
import type { TFunction } from "i18next";
import { minutesToHoursString, timeToMinutes } from "@ui/modules/date-utils/conversion";
import { ReservationUnitImageType } from "../../gql/gql-types";
import type { AgeGroupNode, ImageFragment, Maybe, SuitableTimeFragment } from "../../gql/gql-types";
import { pixel } from "./const";
import { convertWeekday } from "./conversion";
import type { LocalizationLanguages } from "./urlBuilder";

export type ReadonlyDeep<T> = {
  readonly [P in keyof T]: ReadonlyDeep<T[P]>;
};

export function filterNonNullable<T>(
  list: Maybe<Readonly<Array<Maybe<T | undefined>>>> | undefined
): Array<NonNullable<T>> {
  return list?.filter((n): n is NonNullable<T> => n != null) ?? [];
}

type SortFunc<T> = (a: T, b: T) => number;
export function sort<T>(list: Readonly<T[]>, compare: SortFunc<T>): T[] {
  return [...list].sort((a, b) => compare(a, b));
}

export function capitalize<T extends string>(value: T): Capitalize<T> {
  return (value.charAt(0).toUpperCase() + value.slice(1)) as Capitalize<T>;
}

/// True if the number has at most the given number of decimals, for example a price in euros and cents
export function hasAtMostDecimals(value: number, decimals: number): boolean {
  // Do not count the digits of String(value). A very small number, such as 1e-7, has no "." in its text.
  return Number(value.toFixed(decimals)) === value;
}

/// Returns null for an empty string or a value that is not a number.
export function toNumber(filter: Maybe<string> | undefined): number | null {
  if (filter == null) {
    return null;
  }
  // Number("") gives 0.
  if (filter.trim() === "") {
    return null;
  }
  const filterNumber = Number(filter);
  if (Number.isNaN(filterNumber)) {
    return null;
  }
  return filterNumber;
}

/// Same as toNumber, but rounds down to an integer.
export function toInteger(filter: Maybe<string> | undefined): number | null {
  const value = toNumber(filter);
  if (value == null) {
    return null;
  }
  return Math.floor(value);
}

export function pick<T, K extends keyof T>(reservation: T, keyList: ReadonlyArray<K>): Pick<T, K> {
  return keyList.reduce<Pick<T, K>>(
    (acc, key) => {
      if (reservation[key] != null) {
        acc[key] = reservation[key];
      }
      return acc;
    },
    {} as Pick<T, K>
  );
}

export function getLocalizationLang(code?: string): LocalizationLanguages {
  if (code?.startsWith("fi")) {
    return "fi";
  }
  if (code?.startsWith("sv")) {
    return "sv";
  }
  if (code?.startsWith("en")) {
    return "en";
  }
  return "fi";
}

export const isBrowser = typeof window !== "undefined";

function base64encode(string: string) {
  if (isBrowser) {
    return window.btoa(string);
  }
  return Buffer.from(string, "binary").toString("base64");
}

export function createNodeId(type: string, pk: number): string {
  return base64encode(`${type}:${pk}`);
}

export async function hash(value: string): Promise<string> {
  if (!isBrowser) {
    throw new Error("hash is only available in the browser");
  }
  const hashBuffer = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(value));
  const hexList = [],
    view = new DataView(hashBuffer);
  for (let i = 0; i < view.byteLength; i += 4) hexList.push(`00000000${view.getUint32(i).toString(16)}`.slice(-8));
  return hexList.join("");
}

export function truncate(value: string, maxLength: number): string {
  return value.length > maxLength ? `${value.slice(0, maxLength - 1)}…` : value;
}

/// Always returns an image source. It falls back to the full image, and then to a static pixel.
/// Development has no image cache, so there only the full image url is set.
export function getImageSource(
  image: ImageFragment | null,
  size: "small" | "large" | "medium" | "full" = "medium"
): string {
  if (!image) {
    return pixel;
  }
  return getImageSourceWithoutDefault(image, size) || image?.imageUrl || pixel;
}

function getImageSourceWithoutDefault(
  image: ImageFragment,
  size: "small" | "large" | "medium" | "full"
): string | null {
  switch (size) {
    case "small":
      return image.smallUrl;
    case "large":
      return image.largeUrl;
    case "medium":
      return image.mediumUrl;
    case "full":
      return image.imageUrl;
  }
}

export function getMainImage(reservationUnit?: { images: Readonly<ImageFragment[]> }): ImageFragment | null {
  return reservationUnit?.images.find((img) => img.imageType === ReservationUnitImageType.Main) ?? null;
}

function pickMaybeDay(
  a: Date | undefined,
  b: Date | undefined,
  compF: (a: Date, b: Date) => boolean
): Date | undefined {
  if (!a) {
    return b;
  }
  if (!b) {
    return a;
  }
  return compF(a, b) ? a : b;
}

export function dayMin(dayList: Readonly<Array<Readonly<Date | undefined>>>): Date | undefined {
  return filterNonNullable(dayList).reduce<Date | undefined>((acc, day) => {
    return pickMaybeDay(acc, day, isBefore);
  }, undefined);
}

export function dayMax(dayList: Array<Date | undefined>): Date | undefined {
  return filterNonNullable(dayList).reduce<Date | undefined>((acc, day) => {
    return pickMaybeDay(acc, day, isAfter);
  }, undefined);
}

export function formatApiTimeInterval({
  beginTime,
  endTime,
  trailingMinutes = false,
}: {
  beginTime?: Maybe<string> | undefined;
  endTime?: Maybe<string> | undefined;
  trailingMinutes?: boolean;
}): string {
  if (!beginTime || !endTime) {
    return "";
  }
  const beginTimeString = minutesToHoursString(timeToMinutes(beginTime), { trailingMinutes });
  const endTimeMinutes = timeToMinutes(endTime);
  const endTimeString = minutesToHoursString(endTimeMinutes === 0 ? 24 * 60 : endTimeMinutes, { trailingMinutes });
  return `${beginTimeString}–${endTimeString}`;
}

export function formatDayTimes(
  schedule: Array<Omit<SuitableTimeFragment, "pk" | "id" | "priority">>,
  day: number
): string {
  return schedule
    .filter((s) => convertWeekday(s.dayOfTheWeek) === day)
    .map((s) => formatApiTimeInterval(s))
    .join(", ");
}

/// Cuts the seconds from a backend time, so HH:mm:ss becomes HH:mm. The time is not validated.
export function convertTime(t: Maybe<string> | undefined): string {
  if (t == null || t === "") {
    return "";
  }
  // The type of split does not include undefined.
  const [h, m, _]: Array<string | undefined> = t.split(":");
  return `${h ?? "00"}:${m ?? "00"}`;
}

export function calculateMedian(numberList: number[]): number {
  const sorted = [...numberList].sort((a, b) => a - b);
  const middle = Math.floor(sorted.length / 2);

  if (sorted.length === 0) {
    return 0;
  } else if (sorted.length % 2 === 0) {
    const a = sorted[middle - 1] ?? 0;
    const b = sorted[middle] ?? 0;
    return (a + b) / 2;
  }
  return sorted[middle] ?? 0;
}

export function ignoreMaybeArray<T>(value: T | T[]): T | null {
  return Array.isArray(value) ? (value[0] ?? null) : value;
}

export function convertOptionToHDS(option: {
  label: string;
  value: string | number;
  disabled?: boolean;
}): OptionInProps {
  return {
    label: option.label,
    value: option.value.toString(),
    ...(option.disabled ? { disabled: true } : {}),
  };
}

/// Joins the items with commas, and the last item with the translated "and".
export function formatListToCSV(t: TFunction, list: Readonly<Array<Readonly<string>>>): string {
  if (list.length === 0) {
    return "";
  }
  if (list.length === 1 && list[0]) {
    return list[0];
  }
  const lastItem = list[list.length - 1];
  return list.slice(0, -1).join(", ") + ` ${t("common:and")} ${lastItem}`;
}

export function formatTimeStruct({ hour, minute }: { hour: number; minute: number }): string {
  return `${hour.toString().padStart(2, "0")}:${minute.toString().padStart(2, "0")}`;
}

export function mapParamToInteger(param: string[], min?: number): number[] {
  const numberList = param.map(Number).filter((x) => Number.isInteger(x));
  return min != null ? numberList.filter((n) => n >= min) : numberList;
}

export function filterEmpty<S, T extends S[] | string>(value: T | null | undefined): T | null {
  if (value == null || value.length === 0) {
    return null;
  }
  return value;
}

export function filterEmptyArray<T>(param: T[]): T[] | undefined {
  return filterEmpty(param) ?? undefined;
}

type PossibleKeys = string;
type Lang = Capitalize<LocalizationLanguages>;
// A record with the Fi, Sv and En variants of the key. Other keys are allowed.
type RecordWithTranslation<K extends PossibleKeys, T extends string | null> = Record<`${K}${Lang}`, T> &
  Record<string, unknown>;

function getTranslationFallback<K extends PossibleKeys, T extends string | null>(
  dict: RecordWithTranslation<K, T>,
  key: K
): string {
  const value = dict[`${key}Fi`];
  return cleanTranslatedValue(value, key);
}

function cleanTranslatedValue<K extends PossibleKeys, T extends string | null>(
  value:
    | RecordWithTranslation<K, T>[`${K}Fi`]
    | RecordWithTranslation<K, T>[`${K}Sv`]
    | RecordWithTranslation<K, T>[`${K}En`],
  key: PossibleKeys
): string {
  if (typeof value === "string") {
    return value;
  }
  // oxlint-disable-next-line eqeqeq -- only null maps to an empty string. undefined and other types throw.
  if (value === null) {
    return "";
  }
  throw new Error(`Object is missing translation for ${key}`);
}

/// Returns the translated field, for example nameSv for the key "name" and the language "sv".
/// A null or empty value falls back to Finnish. A missing field throws.
export function getTranslation<K extends PossibleKeys, T extends string | null>(
  dict: RecordWithTranslation<K, T>,
  key: K,
  lang: LocalizationLanguages
): string {
  const localKey: `${K}${Lang}` = `${key}${capitalize(lang)}`;
  const value = cleanTranslatedValue(dict[localKey], key);
  return value || getTranslationFallback(dict, key);
}

/** Removes the HTML tags and decodes the HTML entities. */
export function stripHtml(html: string): string {
  if (typeof window === "undefined") {
    // The server has no DOMParser.
    return formatWhitespace(
      html
        .replaceAll(/<[^>]*>/g, "")
        .replaceAll("&nbsp;", "\u00A0")
        .replaceAll("&amp;", "&")
        .replaceAll("&lt;", "<")
        .replaceAll("&gt;", ">")
        .replaceAll("&quot;", '"')
        .replaceAll("&#39;", "'")
        .replaceAll("&apos;", "'")
        .replaceAll(/&#(\d+);/g, (_, dec) => String.fromCodePoint(Number(dec)))
        .replaceAll(/&#x([0-9a-f]+);/gi, (_, hex) => String.fromCodePoint(Number.parseInt(hex, 16)))
    );
  }

  const parsedDocument = new DOMParser().parseFromString(html, "text/html");
  return formatWhitespace(parsedDocument.body.textContent) || "";
}

export const sanitizeConfig = {
  allowedTags: [
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "p",
    "br",
    "div",
    "span",
    "ol",
    "ul",
    "li",
    "strong",
    "em",
    "u",
    "a",
    "pre",
  ],
  allowedAttributes: {
    a: ["href", "target", "rel"],
    "*": ["style"],
  },
  allowedSchemes: ["http", "https", "mailto"],
};

/// Removes the tags that are not allowed. Content with only empty tags gives an empty string.
export function cleanHtmlContent(html: string): string {
  if (html === "") {
    return "";
  }
  if (sanitizeHtml(html, { allowedTags: [] }) === "") {
    return "";
  }
  // sanitize-html decodes &nbsp; to U+00A0. The backend stores it as &nbsp;, so the raw character would show
  // as a change in the audit log on every save.
  return sanitizeHtml(html, sanitizeConfig).replaceAll("\u00A0", "&nbsp;");
}

export function charCount(value: string, maxLength = 0) {
  const pureString = stripHtml(cleanHtmlContent(value));
  return {
    amount: pureString.length,
    tooLong: maxLength > 0 && pureString.length > maxLength,
  };
}

export function formatWhitespace(value: string | null | undefined): string {
  if (!value) return "";
  return value.replaceAll(/\s{2,}/g, " ").trim();
}

type AgeGroup = AgeGroupNode;
export function sortAgeGroups(ageGroupList: ReadonlyArray<AgeGroup>): AgeGroup[] {
  return sort(ageGroupList, (a, b) => {
    // The 1-99 group goes last.
    if (a.minimum === 1 && a.maximum === 99) {
      return 1;
    } else if (b.minimum === 1 && b.maximum === 99) {
      return -1;
    } else if (a.minimum - b.minimum === 0) {
      return (a.maximum ?? 0) - (b.maximum ?? 0);
    }
    return a.minimum - b.minimum;
  });
}
