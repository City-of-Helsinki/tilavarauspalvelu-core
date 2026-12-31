import React, { useEffect, useState } from "react";
import type { Dispatch, SetStateAction } from "react";
import { gql } from "@apollo/client";
import { useTranslation } from "next-i18next/pages";
import { errorToast } from "ui/src/components/toast";
import { filterEmptyArray, filterNonNullable } from "ui/src/modules/helpers";
import { CenterSpinner } from "ui/src/styled";
import { ReservationUnitOrderingChoices, useSearchReservationUnitsQuery } from "@gql/gql-types";
import { More } from "@/components/More";
import { useGetFilterSearchParams } from "@/hooks";
import type { SelectedRow } from "@/lib/reservation-units";
import { LARGE_LIST_PAGE_SIZE } from "@/modules/const";
import { ReservationUnitsTable } from "./ReservationUnitsTable";

type ReservationUnitsDataReaderProps = Readonly<{
  selectedRows: SelectedRow[];
  setSelectedRows: Dispatch<SetStateAction<SelectedRow[]>>;
}>;

function transformOrderBy(
  orderBy: string,
  { desc }: Readonly<{ desc: boolean }>
): ReservationUnitOrderingChoices | null {
  switch (orderBy) {
    case "nameFi":
      return desc ? ReservationUnitOrderingChoices.NameFiDesc : ReservationUnitOrderingChoices.NameFiAsc;
    case "unitNameFi":
      return desc ? ReservationUnitOrderingChoices.UnitNameFiDesc : ReservationUnitOrderingChoices.UnitNameFiAsc;
    case "typeFi":
      return desc ? ReservationUnitOrderingChoices.TypeFiDesc : ReservationUnitOrderingChoices.TypeFiAsc;
    case "maxPersons":
      return desc ? ReservationUnitOrderingChoices.MaxPersonsDesc : ReservationUnitOrderingChoices.MaxPersonsAsc;
    case "surfaceArea":
      return desc ? ReservationUnitOrderingChoices.SurfaceAreaDesc : ReservationUnitOrderingChoices.SurfaceAreaAsc;
    default:
      return null;
  }
}

function transformSortString(orderBy: string | null): ReservationUnitOrderingChoices[] {
  if (!orderBy) {
    return [];
  }

  const description = orderBy.startsWith("-");
  const rest = description ? orderBy.slice(1) : orderBy;
  const transformed = transformOrderBy(rest, { desc: description });
  if (transformed) {
    return [transformed];
  }

  return [];
}

export function ReservationUnitsDataReader({
  selectedRows: selectedRowList,
  setSelectedRows,
}: ReservationUnitsDataReaderProps): React.ReactElement {
  const [sort, setSort] = useState<string>("");
  const onSortChanged = (sortField: string) => {
    if (sort === sortField) {
      setSort(`-${sortField}`);
    } else {
      setSort(sortField);
    }
  };

  const orderBy = filterEmptyArray(transformSortString(sort));

  const {
    unitFilter,
    unitGroupFilter,
    reservationUnitTypeFilter,
    reservationUnitStateFilter,
    textFilter,
    maxPersonsLteFilter,
    maxPersonsGteFilter,
    surfaceAreaGteFilter,
    surfaceAreaLteFilter,
  } = useGetFilterSearchParams();

  const { t } = useTranslation();

  const query = useSearchReservationUnitsQuery({
    variables: {
      orderBy,
      first: LARGE_LIST_PAGE_SIZE,
      maxPersonsLte: maxPersonsLteFilter,
      maxPersonsGte: maxPersonsGteFilter,
      surfaceAreaLte: surfaceAreaLteFilter,
      surfaceAreaGte: surfaceAreaGteFilter,
      textSearch: textFilter,
      unit: unitFilter,
      unitGroup: unitGroupFilter,
      publishingState: reservationUnitStateFilter,
      reservationUnitType: reservationUnitTypeFilter,
    },
    fetchPolicy: "cache-and-network",
    nextFetchPolicy: "cache-first",
  });
  const { fetchMore, loading, data, previousData, error } = query;

  useEffect(() => {
    if (error == null) return;
    errorToast({ text: t("errors:errorFetchingData") });
  }, [error, t]);

  const { reservationUnits } = data ?? previousData ?? {};
  const reservationUnitList = filterNonNullable(reservationUnits?.edges.map((edge) => edge?.node));

  if (loading && reservationUnitList.length === 0) {
    return <CenterSpinner />;
  }

  return (
    <>
      <ReservationUnitsTable
        reservationUnits={reservationUnitList}
        sort={sort}
        sortChanged={onSortChanged}
        isLoading={loading}
        selectedRows={selectedRowList}
        setSelectedRows={setSelectedRows}
      />
      <More
        totalCount={data?.reservationUnits?.totalCount ?? 0}
        pageInfo={data?.reservationUnits?.pageInfo}
        count={reservationUnitList.length}
        fetchMore={(after) => fetchMore({ variables: { after } })}
      />
    </>
  );
}

export const SEARCH_RESERVATION_UNITS_QUERY = gql`
  query SearchReservationUnits(
    $after: String
    $first: Int
    $textSearch: String
    $maxPersonsGte: Int
    $maxPersonsLte: Int
    $surfaceAreaGte: Int
    $surfaceAreaLte: Int
    $unit: [Int]
    $unitGroup: [Int]
    $reservationUnitType: [Int]
    $orderBy: [ReservationUnitOrderingChoices]
    $publishingState: [ReservationUnitPublishingState]
  ) {
    reservationUnits(
      first: $first
      after: $after
      orderBy: $orderBy
      textSearch: $textSearch
      maxPersonsGte: $maxPersonsGte
      minPersonsGte: $maxPersonsGte
      maxPersonsLte: $maxPersonsLte
      minPersonsLte: $maxPersonsLte
      surfaceAreaGte: $surfaceAreaGte
      surfaceAreaLte: $surfaceAreaLte
      unit: $unit
      unitGroup: $unitGroup
      reservationUnitType: $reservationUnitType
      publishingState: $publishingState
      onlyWithManagePermission: true
    ) {
      edges {
        node {
          ...ReservationUnitTableElement
        }
      }
      pageInfo {
        hasNextPage
        endCursor
      }
      totalCount
    }
  }
`;
