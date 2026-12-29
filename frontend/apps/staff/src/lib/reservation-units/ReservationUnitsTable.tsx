import React from "react";
import type { Dispatch, SetStateAction } from "react";
import { gql } from "@apollo/client";
import { IconInfoCircle, IconLinkExternal, IconSize } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import type { TFunction } from "next-i18next/pages";
import { ButtonLikeLink } from "ui/src/components/ButtonLikeLink";
import {
  ReservationUnitPublishingStatusLabel,
  ReservationUnitReservationStatusLabel,
} from "ui/src/components/statuses";
import { Flex } from "ui/src/styled";
import type { ReservationUnitTableElementFragment } from "@gql/gql-types";
import { CustomTable } from "@/components/Table";
import type { SelectedRow } from "@/lib/reservation-units";
import { isBrowser, MAX_NAME_LENGTH } from "@/modules/const";
import { truncate } from "@/modules/helpers";
import { getOpeningHoursUrl, getReservationUnitUrl } from "@/modules/urls";
import { TableLink } from "@/styled";

type ReservationUnitsTableProps = Readonly<{
  sort: string;
  sortChanged: (field: string) => void;
  reservationUnits: ReservationUnitTableElementFragment[];
  isLoading?: boolean;
  selectedRows: SelectedRow[];
  setSelectedRows: Dispatch<SetStateAction<SelectedRow[]>>;
}>;

const getColumnConfig = (t: TFunction) => [
  {
    headerName: "Select checkbox heading - not rendered",
    key: "pk",
  },
  {
    headerName: t("reservationUnit:headings.name"),
    key: "nameFi",
    transform: ({ nameFi, pk }: ReservationUnitTableElementFragment) => (
      <TableLink href={getReservationUnitUrl(null, pk)}>{truncate(nameFi ?? "-", MAX_NAME_LENGTH)}</TableLink>
    ),
    isSortable: true,
  },
  {
    headerName: t("reservationUnit:headings.unitName"),
    key: "unitNameFi",
    isSortable: true,
    transform: (r: ReservationUnitTableElementFragment) => r.unit?.nameFi ?? "-",
  },
  {
    headerName: t("reservationUnit:headings.reservationUnitType"),
    key: "typeFi",
    isSortable: true,
    transform: ({ reservationUnitType }: ReservationUnitTableElementFragment) => (
      <span>{reservationUnitType?.nameFi ?? "-"}</span>
    ),
  },
  {
    headerName: t("reservationUnit:headings.maxPersons"),
    key: "maxPersons",
    isSortable: true,
    transform: ({ maxPersons }: ReservationUnitTableElementFragment) => <span>{maxPersons || "-"}</span>,
  },
  {
    headerName: t("reservationUnit:headings.surfaceArea"),
    key: "surfaceArea",
    isSortable: true,
    transform: ({ surfaceArea }: ReservationUnitTableElementFragment) =>
      surfaceArea != null ? (
        <span>
          {Number(surfaceArea).toLocaleString("fi") || "-"}
          {t("common:areaUnitSquareMeter")}
        </span>
      ) : (
        "-"
      ),
  },
  {
    headerName: t("reservationUnit:headings.state"),
    key: "state",
    transform: ({ publishingState }: ReservationUnitTableElementFragment) => (
      <ReservationUnitPublishingStatusLabel state={publishingState} isSlim />
    ),
  },
  {
    headerName: t("reservationUnit:headings.reservationState"),
    key: "reservationState",
    transform: ({ reservationState }: ReservationUnitTableElementFragment) => (
      <ReservationUnitReservationStatusLabel state={reservationState} isSlim />
    ),
  },
];

export function ReservationUnitsTable({
  sort,
  sortChanged: onSortChanged,
  reservationUnits: reservationUnitList,
  isLoading,
  selectedRows: selectedRowList,
  setSelectedRows,
}: ReservationUnitsTableProps): React.ReactElement {
  const { t } = useTranslation();

  const columnList = getColumnConfig(t);

  if (reservationUnitList.length === 0) {
    const name = t("reservationUnit:emptyFilterPageName");
    return <div>{t("common:noFilteredResults", { name })}</div>;
  }
  return (
    <CustomTable
      setSort={onSortChanged}
      indexKey="pk"
      renderIndexCol={false}
      rows={reservationUnitList}
      cols={columnList}
      initialSortingColumnKey={sort.startsWith("-") ? sort.slice(1) : sort}
      initialSortingOrder={sort.startsWith("-") ? "desc" : "asc"}
      isLoading={isLoading}
      checkboxSelection
      ariaLabelCheckboxSelection={t("common:select")}
      selectedRows={selectedRowList}
      selectAllRowsText={t("common:selectAllRows")}
      clearSelectionsText={t("common:clearAllSelections")}
      setSelectedRows={setSelectedRows}
      customActionButtons={[<ActionButtons key="table-custom-action-buttons" selectedRows={selectedRowList} />]}
    />
  );
}

type ActionButtonsProps = Readonly<{
  selectedRows: SelectedRow[];
}>;
function ActionButtons({ selectedRows: selectedRowList }: ActionButtonsProps): React.ReactElement {
  const { t } = useTranslation();

  const selectedPkList = selectedRowList.map(Number).filter((id) => !Number.isNaN(id));
  const redirectOnErrorUrl = isBrowser ? window.location.href : undefined;
  const openingHoursUrl = getOpeningHoursUrl(selectedPkList, redirectOnErrorUrl);
  const editLink = openingHoursUrl !== "" ? openingHoursUrl : undefined;
  return (
    <Flex $gap="s" $direction="row" $wrap="wrap" $justifyContent="space-between" $canGrow>
      <Flex $gap="2-xs" $direction="row" $alignItems="center">
        <IconInfoCircle size={IconSize.Medium} />
        <span>{t("reservationUnit:editInfoText")}</span>
      </Flex>
      <ButtonLikeLink isExternal disabled={!editLink} href={editLink ?? ""} target="_blank">
        {t("reservationUnit:goToMassEdit")}
        <IconLinkExternal />
      </ButtonLikeLink>
    </Flex>
  );
}

export const RESERVATION_UNIT_TABLE_ELEMENT_FRAGMENT = gql`
  fragment ReservationUnitTableElement on ReservationUnitNode {
    id
    pk
    nameFi
    unit {
      id
      nameFi
    }
    reservationUnitType {
      id
      nameFi
    }
    maxPersons
    surfaceArea
    publishingState
    reservationState
  }
`;
