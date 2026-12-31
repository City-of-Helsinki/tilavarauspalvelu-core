import React, { useEffect, useState } from "react";
import { gql } from "@apollo/client";
import { useTranslation } from "next-i18next/pages";
import { useSearchParams } from "next/navigation";
import { errorToast } from "ui/src/components/toast";
import { filterEmptyArray, filterNonNullable, mapParamToInteger } from "ui/src/modules/helpers";
import { CenterSpinner } from "ui/src/styled";
import { UnitOrderingChoices, useUnitListQuery } from "@gql/gql-types";
import { More } from "@/components/More";
import { LARGE_LIST_PAGE_SIZE } from "@/modules/const";
import { UnitsTable } from "./UnitsTable";

type UnitsDataLoaderProps = Readonly<{
  isMyUnits?: boolean;
}>;

export function UnitsDataLoader({ isMyUnits }: UnitsDataLoaderProps): React.ReactElement {
  const [sort, setSort] = useState<string>("nameFi");
  const handleSortChanged = (sortField: string) => {
    if (sort === sortField) {
      setSort(`-${sortField}`);
    } else {
      setSort(sortField);
    }
  };

  const orderBy = filterEmptyArray(transformSortString(sort));

  const { t } = useTranslation();
  const searchParams = useSearchParams();
  const unitGroupFilter = filterEmptyArray(mapParamToInteger(searchParams.getAll("unitGroup"), 1));
  const nameFilter = searchParams.get("search") ?? undefined;

  const { fetchMore, loading, data, previousData, error } = useUnitListQuery({
    variables: {
      orderBy,
      first: LARGE_LIST_PAGE_SIZE,
      nameFi: nameFilter,
      unitGroup: unitGroupFilter,
    },
    fetchPolicy: "cache-and-network",
  });

  useEffect(() => {
    if (error == null) return;
    errorToast({ text: t("errors:errorFetchingData") });
  }, [error, t]);

  const { units } = data ?? previousData ?? {};
  const unitList = filterNonNullable(units?.edges?.map((e) => e?.node));

  if (loading && unitList.length === 0) {
    return <CenterSpinner />;
  }

  return (
    <>
      <UnitsTable
        units={unitList}
        sort={sort}
        sortChanged={handleSortChanged}
        isMyUnits={isMyUnits}
        isLoading={loading}
      />
      <More
        totalCount={data?.units?.totalCount ?? 0}
        count={unitList.length}
        pageInfo={data?.units?.pageInfo}
        fetchMore={(after) => fetchMore({ variables: { after } })}
      />
    </>
  );
}

function transformSortString(orderBy: string | null): UnitOrderingChoices[] {
  if (!orderBy) {
    return [];
  }
  switch (orderBy) {
    case "nameFi":
      return [UnitOrderingChoices.NameFiAsc];
    case "-nameFi":
      return [UnitOrderingChoices.NameFiDesc];
    case "reservationUnitCount":
      return [UnitOrderingChoices.ReservationUnitsCountAsc];
    case "-reservationUnitCount":
      return [UnitOrderingChoices.ReservationUnitsCountDesc];
    case "unitGroup":
      return [UnitOrderingChoices.UnitGroupNameFiAsc];
    case "-unitGroup":
      return [UnitOrderingChoices.UnitGroupNameFiDesc];
    default:
      return [];
  }
}

export const UNIT_LIST_QUERY = gql`
  query UnitList($first: Int, $after: String, $orderBy: [UnitOrderingChoices], $nameFi: String, $unitGroup: [Int]) {
    units(
      first: $first
      after: $after
      orderBy: $orderBy
      nameFi: $nameFi
      onlyWithPermission: true
      unitGroup: $unitGroup
    ) {
      edges {
        node {
          ...UnitTableElement
        }
      }
      pageInfo {
        endCursor
        hasNextPage
      }
      totalCount
    }
  }
`;
