import React from "react";
import { gql } from "@apollo/client";
import { IconLinkExternal, IconSize } from "hds-react";
import { memoize, orderBy, uniqBy } from "lodash-es";
import { useTranslation } from "next-i18next/pages";
import type { TFunction } from "next-i18next/pages";
import { ApplicationSectionStatusLabel } from "ui/src/components/statuses";
import type { ApplicationSectionStatusChoice, ApplicationSectionTableElementFragment } from "@gql/gql-types";
import { CustomTable } from "@/components/Table";
import { MAX_APPLICATION_ROUND_NAME_LENGTH } from "@/modules/const";
import { getApplicantName, truncate } from "@/modules/helpers";
import { getApplicationUrl } from "@/modules/urls";
import { ExternalTableLink } from "@/styled";
import { calculateAppliedReservationTime, formatAppliedReservationTime } from "./utils";

const unitsTruncateLength = 23;
const applicantTruncateLength = 20;

type ApplicationSectionsTableProps = Readonly<{
  sort: string | null;
  sortChanged: (field: string) => void;
  applicationSections: ApplicationSectionTableElementFragment[];
  isLoading?: boolean;
}>;

type UnitType = {
  pk: number;
  name: string;
};
type ApplicationSectionView = {
  applicationPk: number | null;
  pk: number | null;
  applicantName?: string;
  nameFi: string;
  units: UnitType[];
  status: ApplicationSectionStatusChoice | null;
  applicationCount: string;
};

function sectionMapper(applicationSection: ApplicationSectionTableElementFragment): ApplicationSectionView {
  const reservationUnitList = applicationSection.reservationUnitOptions?.flatMap((eru) => ({
    ...eru.reservationUnit?.unit,
    priority: eru.preferredOrder,
  }));
  const unitList = orderBy(uniqBy(reservationUnitList, "pk"), "priority", "asc")
    .map((unit) => ({
      pk: unit.pk,
      name: unit.nameFi,
    }))
    .filter((unit): unit is UnitType => !!unit.pk && !!unit.name);

  const status = applicationSection.status;
  const name = applicationSection.name || "-";
  const applicantName = getApplicantName(applicationSection.application);
  const time = calculateAppliedReservationTime(applicationSection);
  const applicationCount = formatAppliedReservationTime(time);

  return {
    applicationPk: applicationSection.application.pk,
    pk: applicationSection.pk,
    applicantName,
    units: unitList,
    nameFi: name,
    applicationCount,
    status,
  };
}

export const SORT_KEYS = ["application_id,pk", "applicant", "nameFi", "preferredUnitNameFi", "status"];

const getColumnConfig = (t: TFunction) =>
  [
    {
      headerTKey: "applicationSection:headings.id",
      key: "application_id,pk",
      transform: ({ pk, applicationPk }: ApplicationSectionView) => `${applicationPk}-${pk}`,
    },
    {
      headerTKey: "applicationSection:headings.customer",
      key: "applicant",
      transform: ({ applicantName, applicationPk, pk }: ApplicationSectionView) => (
        <ExternalTableLink href={getApplicationUrl(applicationPk, pk)}>
          {truncate(applicantName ?? "-", applicantTruncateLength)}
          <IconLinkExternal size={IconSize.ExtraSmall} aria-hidden="true" />
        </ExternalTableLink>
      ),
    },
    {
      headerTKey: "applicationSection:headings.name",
      key: "nameFi",
      transform: ({ nameFi }: ApplicationSectionView) => truncate(nameFi, MAX_APPLICATION_ROUND_NAME_LENGTH),
    },
    {
      headerTKey: "applicationSection:headings.unit",
      key: "preferredUnitNameFi",
      transform: ({ units: unitList }: ApplicationSectionView) => {
        const allUnits = unitList.map((u) => u.name).join(", ");

        return (
          <span title={allUnits}>
            {truncate(
              unitList
                .filter((_u, i) => i < 2)
                .map((u) => u.name)
                .join(", "),
              unitsTruncateLength
            )}
          </span>
        );
      },
    },
    {
      headerTKey: "applicationSection:headings.stats",
      key: "applicationCount",
      transform: ({ applicationCount }: ApplicationSectionView) => applicationCount,
    },
    {
      headerTKey: "applicationSection:headings.phase",
      key: "status",
      transform: ({ status }: { status: ApplicationSectionStatusChoice }) => (
        <ApplicationSectionStatusLabel status={status} user="admin" isSlim />
      ),
    },
  ].map(({ headerTKey, key, ...col }) => ({
    ...col,
    key,
    headerName: t(headerTKey),
    isSortable: SORT_KEYS.includes(key) ?? undefined,
  }));

export function ApplicationSectionsTable({
  sort,
  sortChanged: onSortChanged,
  applicationSections: applicationSectionList,
  isLoading,
}: ApplicationSectionsTableProps): React.ReactElement {
  const { t } = useTranslation();

  const viewList = applicationSectionList.map((ae) => sectionMapper(ae));

  const columnList = memoize(() => getColumnConfig(t))();

  if (viewList.length === 0) {
    const name = t("applicationSection:emptyFilterPageName");
    return <div>{t("common:noFilteredResults", { name })}</div>;
  }

  const sortField = sort?.replaceAll("-", "") ?? "";
  const sortDirection = sort?.startsWith("-") ? "desc" : "asc";
  return (
    <CustomTable
      setSort={onSortChanged}
      indexKey="pk"
      isLoading={isLoading}
      rows={viewList}
      cols={columnList}
      initialSortingColumnKey={sortField}
      initialSortingOrder={sortDirection}
    />
  );
}

export const APPLICATION_SECTION_TABLE_ELEMENT_FRAGMENT = gql`
  fragment ApplicationSectionTableElement on ApplicationSectionNode {
    ...ApplicationSectionFields
    allocations
    reservationUnitOptions {
      id
      allocatedTimeSlots {
        id
        pk
        dayOfTheWeek
        beginTime
        endTime
        reservationUnitOption {
          id
          applicationSection {
            id
            pk
          }
        }
      }
    }
  }
`;
