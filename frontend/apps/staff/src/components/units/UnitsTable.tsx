import React from "react";
import { gql } from "@apollo/client";
import { memoize } from "lodash-es";
import { useTranslation } from "next-i18next/pages";
import type { TFunction } from "i18next";
import type { UnitTableElementFragment } from "@gql/gql-types";
import { CustomTable } from "@/components/Table";
import { MAX_UNIT_NAME_LENGTH } from "@/modules/const";
import { truncate } from "@/modules/helpers";
import { getMyUnitUrl, getUnitUrl } from "@/modules/urls";
import { TableLink } from "@/styled";

type UnitsTableProps = Readonly<{
  sort: string;
  sortChanged: (field: string) => void;
  units: UnitTableElementFragment[];
  isMyUnits?: boolean;
  isLoading?: boolean;
}>;

type ColumnType = {
  headerName: string;
  key: string;
  transform?: (unit: UnitTableElementFragment) => React.ReactElement | string;
  width: string;
  isSortable: boolean;
};

function getColumnConfig(t: TFunction, { isMyUnits }: Readonly<{ isMyUnits?: boolean }> = {}): ColumnType[] {
  return [
    {
      headerName: t("units:headings.name"),
      key: "nameFi",
      transform: ({ nameFi, pk }: UnitTableElementFragment) => (
        <TableLink href={isMyUnits ? getMyUnitUrl(pk) : getUnitUrl(pk)}>
          {truncate(nameFi ?? "-", MAX_UNIT_NAME_LENGTH)}
        </TableLink>
      ),
      width: "75%",
      isSortable: true,
    },
    {
      headerName: t("units:headings.reservationUnitCount"),
      key: "reservationUnitCount",
      isSortable: true,
      transform: (unit: UnitTableElementFragment) => (unit?.reservationUnits?.length ?? 0).toString(),
      width: "25%",
    },
    {
      headerName: t("units:headings.unitGroup"),
      key: "unitGroup",
      isSortable: true,
      transform: (unit: UnitTableElementFragment) =>
        (unit?.unitGroups ?? []).map((unitGroup) => unitGroup?.nameFi).join(", "),
      width: "25%",
    },
  ];
}

export function UnitsTable({
  sort,
  sortChanged: onSortChanged,
  units: unitList,
  isMyUnits,
  isLoading,
}: UnitsTableProps): React.ReactElement {
  const { t } = useTranslation();

  const columnList = memoize(() => getColumnConfig(t, { isMyUnits }))();

  if (unitList.length === 0) {
    const name = t("unit:emptyFilterPageName");
    return <div>{t("common:noFilteredResults", { name })}</div>;
  }
  return (
    <CustomTable
      setSort={onSortChanged}
      indexKey="pk"
      rows={unitList}
      cols={columnList}
      initialSortingColumnKey={sort.startsWith("-") ? sort.slice(1) : sort}
      initialSortingOrder={sort.startsWith("-") ? "desc" : "asc"}
      isLoading={isLoading}
    />
  );
}

export const UNIT_TABLE_ELEMET_FRAGMENT = gql`
  fragment UnitTableElement on UnitNode {
    id
    nameFi
    pk
    unitGroups {
      id
      nameFi
    }
    reservationUnits {
      id
      pk
    }
  }
`;
