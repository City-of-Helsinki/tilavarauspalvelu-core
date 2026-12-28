import { gql } from "@apollo/client";
import { useTranslation } from "next-i18next/pages";
import type { InteropApolloQueryResult } from "@apollo/client";
import type { TFunction } from "next-i18next/pages";
import type { ExpectedErrorContext } from "@ui/modules/apollo/helpers";
import { filterNonNullable, sortAgeGroups } from "ui/src/modules/helpers";
import {
  FilterOptionsDocument,
  MunicipalityChoice,
  OrderStatusWithFree,
  Priority,
  ReservationStateChoice,
  ReservationTypeChoice,
  ReservationUnitPublishingState,
  ReserveeType,
  useFilterOptionsQuery,
} from "@gql/gql-types";
import type { FilterOptionsQuery, FilterOptionsQueryVariables } from "@gql/gql-types";
import type { createClient } from "@/modules/apolloClient";
import type { TagOptionsList } from "@/modules/search";

export function getFilterOptions(
  t: TFunction,
  queryResult: NonNullable<ReturnType<typeof useFilterOptionsQuery>["data"]> | null
): TagOptionsList {
  const data = queryResult;
  const reservationUnitTypeList = filterNonNullable(data?.reservationUnitTypes?.edges.map((e) => e?.node)).map(
    (type) => ({
      label: type.nameFi ?? "",
      value: type.pk ?? 0,
    })
  );
  const reservationPurposeList = filterNonNullable(data?.reservationPurposes?.edges.map((e) => e?.node)).map(
    (purpose) => ({
      label: purpose.nameFi ?? "",
      value: purpose.pk ?? 0,
    })
  );
  const ageGroupNodeList = filterNonNullable(data?.ageGroups?.edges.map((e) => e?.node));
  const ageGroupList = sortAgeGroups(ageGroupNodeList).map((group) => ({
    label: `${group.minimum} - ${group.maximum ?? ""}`,
    value: group.pk ?? 0,
  }));
  const unitList = filterNonNullable(data?.unitsAll).map((unit) => ({
    label: unit.nameFi ?? "",
    value: unit.pk ?? 0,
  }));
  const reservationUnitList = filterNonNullable(data?.reservationUnitsAll).map((n) => ({
    label: n.nameFi ?? "",
    value: n.pk ?? 0,
  }));
  const unitGroupList = filterNonNullable(data?.unitGroups?.edges.map((e) => e?.node)).map((group) => ({
    label: group.nameFi ?? "",
    value: group.pk ?? 0,
  }));

  const stateList = Object.values(ReservationStateChoice)
    .filter((s) => s !== ReservationStateChoice.Created)
    .map((s) => ({
      value: s,
      label: t(`reservation:state.${s}`),
    }));

  const orderStatus = Object.values(OrderStatusWithFree).map((s) => ({
    value: s,
    label: t(`reservation:orderStatus.${s}`),
  }));

  const reservationTypeChoiceList = Object.values(ReservationTypeChoice).map((s) => ({
    value: s,
    label: t(`filters:reservationTypeChoice.${s}`),
  }));

  const recurring = [
    { value: "only", label: t("filters:label.onlyRecurring") },
    { value: "onlyNot", label: t("filters:label.onlyNotRecurring") },
  ] as const;

  const reservationUnitStateList = Object.values(ReservationUnitPublishingState)
    .filter((x) => x !== ReservationUnitPublishingState.Archived)
    .map((s) => ({
      value: s,
      label: t(`reservationUnit:state.${s}`),
    }));

  const municipalityList = Object.values(MunicipalityChoice).map((value) => ({
    label: t(`common:municipalities.${value}`),
    value: value,
  }));
  const reserveeTypeList = Object.values(ReserveeType).map((value) => ({
    label: t(`translation:reserveeType.${value}`),
    value: value,
  }));
  const priorityList = Object.values(Priority).map((n) => ({
    value: n,
    label: t(`applicationSection:priority.${n}`),
  }));

  const orderOptionList = [
    ...[...Array.from({ length: 10 }).keys()].map((n) => ({
      value: n,
      label: `${n + 1}. ${t("filters:reservationUnitApplication")}`,
    })),
    {
      value: 11,
      label: t("filters:reservationUnitApplicationOthers"),
    },
  ];

  return {
    reservationUnitTypes: reservationUnitTypeList,
    units: unitList,
    reservationUnits: reservationUnitList,
    stateChoices: stateList,
    orderStatus,
    reservationTypeChoices: reservationTypeChoiceList,
    recurringChoices: recurring,
    reservationUnitStates: reservationUnitStateList,
    unitGroups: unitGroupList,
    municipalities: municipalityList,
    reserveeTypes: reserveeTypeList,
    orderChoices: orderOptionList,
    priorityChoices: priorityList,
    // The staff UI does not filter by intended use.
    intendedUses: [],
    reservationPurposes: reservationPurposeList,
    ageGroups: ageGroupList,
    // The staff UI has no equipment filter, but the shared type needs the field.
    equipments: [],
  };
}

export function useFilterOptions(unitFilter?: number[]): TagOptionsList {
  const { t } = useTranslation();

  const { data: freshData, previousData } = useFilterOptionsQuery({
    variables: {
      unit: unitFilter,
    },
  });
  const data = freshData ?? previousData ?? null;
  return getFilterOptions(t, data);
}

/// Fetches the select options in the SSR. It returns null on a failure, because the options are not critical.
/// When the session has expired, `unitGroups` gives FILTER_PERMISSION_DENIED.
/// The page then shows the login page, so that error does not go to Sentry.
export async function fetchFilterOptionsSafe(
  client: ReturnType<typeof createClient>,
  variables: FilterOptionsQueryVariables = {}
): Promise<InteropApolloQueryResult<FilterOptionsQuery> | null> {
  const context: ExpectedErrorContext = { expectedErrorCodeList: ["FILTER_PERMISSION_DENIED"] };
  try {
    const options = await client.query<FilterOptionsQuery, FilterOptionsQueryVariables>({
      query: FilterOptionsDocument,
      variables,
      context,
    });
    return options;
  } catch {
    return null;
  }
}

export const FILTER_OPTIONS_QUERY = gql`
  query FilterOptions(
    $orderReservationUnitTypeBy: [ReservationUnitTypeOrderingChoices!] = [nameFiAsc]
    $orderReservationPurposesBy: [ReservationPurposeOrderingChoices!] = [rankAsc]
    $orderUnitsBy: [UnitOrderingChoices!] = [nameFiAsc]
    $orderReservationUnitsBy: [ReservationUnitOrderingChoices!] = [nameFiAsc]
    $unit: [Int]
    $applicationRound: Int
  ) {
    reservationUnitTypes(orderBy: $orderReservationUnitTypeBy) {
      edges {
        node {
          id
          pk
          nameFi
        }
      }
    }
    reservationPurposes(orderBy: $orderReservationPurposesBy) {
      edges {
        node {
          id
          pk
          nameFi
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
    unitsAll(onlyWithPermission: true, orderBy: $orderUnitsBy) {
      id
      nameFi
      pk
    }
    reservationUnitsAll(onlyWithPermission: true, unit: $unit, orderBy: $orderReservationUnitsBy) {
      id
      nameFi
      pk
    }
    unitGroups(onlyWithPermission: true, applicationRound: $applicationRound) {
      edges {
        node {
          id
          pk
          nameFi
        }
      }
    }
  }
`;
