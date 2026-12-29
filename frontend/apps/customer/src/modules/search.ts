/// The reservation unit search, for the seasonal and the single search pages.
import { gql } from "@apollo/client";
import { startOfDay } from "date-fns";
import type { ApolloClient } from "@apollo/client";
import type { ReadonlyURLSearchParams } from "next/navigation";
import { transformAccessTypeSafe } from "ui/src/modules/conversion";
import { parseUIDate, formatApiDate } from "ui/src/modules/date-utils";
import {
  filterEmptyArray,
  filterNonNullable,
  getLocalizationLang,
  getTranslation,
  ignoreMaybeArray,
  mapParamToInteger,
  sortAgeGroups,
  toNumber,
} from "ui/src/modules/helpers";
import type { OptionsListT, OptionT } from "ui/src/modules/search";
import type { LocalizationLanguages } from "ui/src/modules/urlBuilder";
import {
  EquipmentOrderingChoices,
  IntendedUseOrderingChoices,
  MunicipalityChoice,
  OptionsDocument,
  ReservationKind,
  ReservationUnitOrderingChoices,
  ReservationUnitTypeOrderingChoices,
  UnitOrderingChoices,
} from "@gql/gql-types";
import type { Maybe, OptionsQuery, OptionsQueryVariables, QueryReservationUnitsArgs } from "@gql/gql-types";
import { SEARCH_PAGING_LIMIT } from "./const";

function transformOrderByName({ desc, language }: Readonly<{ desc: boolean; language: LocalizationLanguages }>) {
  if (language === "fi") {
    return desc ? ReservationUnitOrderingChoices.NameFiDesc : ReservationUnitOrderingChoices.NameFiAsc;
  }
  if (language === "sv") {
    return desc ? ReservationUnitOrderingChoices.NameSvDesc : ReservationUnitOrderingChoices.NameSvAsc;
  }
  return desc ? ReservationUnitOrderingChoices.NameEnDesc : ReservationUnitOrderingChoices.NameEnAsc;
}

function transformOrderByUnitName({ desc, language }: Readonly<{ desc: boolean; language: LocalizationLanguages }>) {
  if (language === "fi") {
    return desc ? ReservationUnitOrderingChoices.UnitNameFiDesc : ReservationUnitOrderingChoices.UnitNameFiAsc;
  }
  if (language === "sv") {
    return desc ? ReservationUnitOrderingChoices.UnitNameSvDesc : ReservationUnitOrderingChoices.UnitNameSvAsc;
  }
  return desc ? ReservationUnitOrderingChoices.UnitNameEnDesc : ReservationUnitOrderingChoices.UnitNameEnAsc;
}

function transformOrderByTypeRank({ desc }: Readonly<{ desc: boolean }>) {
  return desc ? ReservationUnitOrderingChoices.TypeRankDesc : ReservationUnitOrderingChoices.TypeRankAsc;
}

function transformOrderBy(
  orderBy: string | null,
  { desc, language }: Readonly<{ desc: boolean; language: LocalizationLanguages }>
): ReservationUnitOrderingChoices | null {
  if (orderBy === "name") return transformOrderByName({ desc, language });
  if (orderBy === "unitName") return transformOrderByUnitName({ desc, language });
  if (orderBy === "typeRank") return transformOrderByTypeRank({ desc });
  return null;
}

/// Defaults to relevance sorting with a text search, and to name sorting without one
function transformSortString(
  orderBy: string | null,
  language: string,
  { desc, hasTextSearch }: Readonly<{ desc: boolean; hasTextSearch: boolean }>
): ReservationUnitOrderingChoices[] {
  const lang = getLocalizationLang(language);
  // The backend needs two orderBy values. With one, the second and later pages are sometimes wrong.
  const second = desc ? ReservationUnitOrderingChoices.PkDesc : ReservationUnitOrderingChoices.PkAsc;
  const transformed = transformOrderBy(orderBy, { desc, language: lang });
  if (transformed != null) {
    return [transformed, second];
  }
  // Empty and unknown values (e.g. "sort=" after a search form submit) use the default, same as SortingComponent
  if (orderBy === "relevance" || hasTextSearch) {
    // Ascending order shows the most relevant results first. Results with the same rank,
    // or all results without a text search, are sorted by name.
    const rank = desc ? ReservationUnitOrderingChoices.SearchRankAsc : ReservationUnitOrderingChoices.SearchRankDesc;
    return [rank, transformOrderByName({ desc, language: lang }), second];
  }
  return [transformOrderByName({ desc, language: lang }), second];
}

function filterEmpty<T>(value: T | null | undefined): T | undefined {
  if (value == null) {
    return undefined;
  }
  if (typeof value === "string") {
    return value.trim() !== "" ? value : undefined;
  }
  return value;
}

type ProcessVariablesParams =
  | {
      values: ReadonlyURLSearchParams;
      language: string;
      kind: ReservationKind.Direct;
    }
  | {
      values: ReadonlyURLSearchParams;
      language: string;
      kind: ReservationKind.Season;
      applicationRound: number;
      reservationPeriodBeginDate?: string;
      reservationPeriodEndDate?: string;
    };

export function processVariables({
  values,
  language,
  kind,
  ...rest
}: ProcessVariablesParams): QueryReservationUnitsArgs {
  const textSearch = filterEmpty(values.get("textSearch"));
  const sortCriteria = values.getAll("sort");
  const description = values.getAll("order").includes("desc");
  const orderBy = transformSortString(ignoreMaybeArray(sortCriteria), language, {
    desc: description,
    hasTextSearch: textSearch != null,
  });

  const today = startOfDay(new Date());

  const durationParam = toNumber(ignoreMaybeArray(values.getAll("duration")));
  const duration = durationParam != null && durationParam > 0 ? durationParam : undefined;
  const isSeasonal = kind === ReservationKind.Season;
  const personsAllowed = filterEmpty(toNumber(values.get("personsAllowed")));
  const intendedUseList = filterEmptyArray(mapParamToInteger(values.getAll("intendedUses"), 1));
  const unit = filterEmptyArray(mapParamToInteger(values.getAll("units"), 1));
  const reservationUnitTypeList = filterEmptyArray(mapParamToInteger(values.getAll("reservationUnitTypes"), 1));
  const equipmentList = filterEmptyArray(mapParamToInteger(values.getAll("equipments"), 1));
  const showOnlyReservable = ignoreMaybeArray(values.getAll("showOnlyReservable")) !== "false";
  const applicationRound = "applicationRound" in rest && isSeasonal ? rest.applicationRound : undefined;

  const startDate = parseUIDate(ignoreMaybeArray(values.getAll("startDate")) ?? "");
  const endDate = parseUIDate(ignoreMaybeArray(values.getAll("endDate")) ?? "");
  const reservableDateStartCleaned = startDate && startDate >= today ? formatApiDate(startDate) : undefined;
  const reservableDateEndCleaned = endDate && endDate >= today ? formatApiDate(endDate) : undefined;
  const reservableDateStart = filterEmpty(reservableDateStartCleaned);
  const reservableDateEnd = filterEmpty(reservableDateEndCleaned);
  const timeEnd = filterEmpty(ignoreMaybeArray(values.getAll("timeEnd")));
  const timeBegin = filterEmpty(ignoreMaybeArray(values.getAll("timeBegin")));
  const accessType = filterEmptyArray(
    filterNonNullable(values.getAll("accessTypes").map((value) => transformAccessTypeSafe(value)))
  );

  return {
    textSearch: filterEmpty(textSearch),
    intendedUses: intendedUseList,
    unit,
    reservationUnitType: reservationUnitTypeList,
    equipments: equipmentList,
    accessType,
    accessTypeBeginDate: filterEmpty(isSeasonal ? undefined : reservableDateStart),
    accessTypeEndDate: filterEmpty(isSeasonal ? undefined : reservableDateEnd),
    reservableDateStart: filterEmpty(reservableDateStart),
    reservableDateEnd: filterEmpty(reservableDateEnd),
    reservableTimeStart: filterEmpty(timeBegin),
    reservableTimeEnd: filterEmpty(timeEnd),
    reservableMinimumDurationMinutes: duration,
    showOnlyReservable: !isSeasonal && showOnlyReservable ? true : undefined,
    applicationRound: isSeasonal && applicationRound != null && applicationRound > 0 ? [applicationRound] : undefined,
    personsAllowed,
    first: SEARCH_PAGING_LIMIT,
    orderBy,
    reservationKind: kind,
  };
}

export function translateOption(
  value: {
    pk: Maybe<number>;
    nameFi: Maybe<string>;
    nameEn: Maybe<string>;
    nameSv: Maybe<string>;
  },
  lang: LocalizationLanguages
): OptionT {
  return {
    value: value.pk ?? 0,
    label: getTranslation(value, "name", lang),
  };
}

function getUnitsOrderBy(lang: LocalizationLanguages) {
  switch (lang) {
    case "fi":
      return UnitOrderingChoices.NameFiAsc;
    case "sv":
      return UnitOrderingChoices.NameSvAsc;
    case "en":
      return UnitOrderingChoices.NameEnAsc;
  }
}

export async function getSearchOptions(
  apolloClient: ApolloClient<unknown>,
  page: "seasonal" | "direct",
  locale: string
): Promise<OptionsListT> {
  const lang = getLocalizationLang(locale);
  const { data: optionsData } = await apolloClient.query<OptionsQuery, OptionsQueryVariables>({
    query: OptionsDocument,
    variables: {
      reservationUnitTypesOrderBy: ReservationUnitTypeOrderingChoices.RankAsc,
      intendedUseOrderBy: IntendedUseOrderingChoices.RankAsc,
      unitsOrderBy: getUnitsOrderBy(lang),
      equipmentsOrderBy: EquipmentOrderingChoices.CategoryRankAsc,
      ...(page === "direct" ? { onlyDirectBookable: true } : {}),
      ...(page === "seasonal" ? { onlySeasonalBookable: true } : {}),
    },
  });

  const reservationUnitTypeList = filterNonNullable(
    optionsData?.reservationUnitTypes?.edges?.map((edge) => edge?.node)
  ).map((n) => translateOption(n, lang));
  const intendedUseList = filterNonNullable(optionsData?.intendedUses?.edges?.map((edge) => edge?.node)).map((n) =>
    translateOption(n, lang)
  );

  const equipmentList = filterNonNullable(optionsData?.equipmentsAll).map((n) => translateOption(n, lang));
  const unitList = filterNonNullable(optionsData?.unitsAll).map((n) => translateOption(n, lang));
  const ageGroupNodeList = filterNonNullable(optionsData.ageGroups?.edges?.map((edge) => edge?.node));
  const ageGroupList = sortAgeGroups(ageGroupNodeList).map((n) => ({
    value: n.pk ?? 0,
    label: `${n.minimum} - ${n.maximum ?? ""}`,
  }));
  const reservationPurposeList = filterNonNullable(
    optionsData?.reservationPurposes?.edges?.map((edge) => edge?.node)
  ).map((n) => translateOption(n, lang));

  const municipalityList = Object.values(MunicipalityChoice).map((value) => ({
    label: value.toString(),
    value: value,
  }));

  return {
    units: unitList,
    equipments: equipmentList,
    intendedUses: intendedUseList,
    reservationPurposes: reservationPurposeList,
    reservationUnitTypes: reservationUnitTypeList,
    ageGroups: ageGroupList,
    municipalities: municipalityList,
  };
}

// There is a duplicate in admin-ui but it doesn't have translations
export const OPTIONS_QUERY = gql`
  query Options(
    $reservationUnitTypesOrderBy: [ReservationUnitTypeOrderingChoices]
    $intendedUseOrderBy: [IntendedUseOrderingChoices]
    $unitsOrderBy: [UnitOrderingChoices]
    $equipmentsOrderBy: [EquipmentOrderingChoices]
    $reservationPurposesOrderBy: [ReservationPurposeOrderingChoices]
    $onlyDirectBookable: Boolean
    $onlySeasonalBookable: Boolean
  ) {
    reservationUnitTypes(orderBy: $reservationUnitTypesOrderBy) {
      edges {
        node {
          id
          pk
          nameFi
          nameEn
          nameSv
        }
      }
    }
    intendedUses(orderBy: $intendedUseOrderBy) {
      edges {
        node {
          id
          pk
          nameFi
          nameEn
          nameSv
        }
      }
    }
    reservationPurposes(orderBy: $reservationPurposesOrderBy) {
      edges {
        node {
          id
          pk
          nameFi
          nameEn
          nameSv
        }
      }
    }
    ageGroups {
      edges {
        node {
          id
          pk
          minimum
          maximum
        }
      }
    }
    equipmentsAll(orderBy: $equipmentsOrderBy) {
      id
      pk
      nameFi
      nameEn
      nameSv
    }
    unitsAll(
      publishedReservationUnits: true
      onlyDirectBookable: $onlyDirectBookable
      onlySeasonalBookable: $onlySeasonalBookable
      orderBy: $unitsOrderBy
    ) {
      id
      pk
      nameFi
      nameSv
      nameEn
    }
  }
`;
