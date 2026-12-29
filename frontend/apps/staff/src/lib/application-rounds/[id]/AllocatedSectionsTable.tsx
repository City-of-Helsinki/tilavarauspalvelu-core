import React from "react";
import { gql } from "@apollo/client";
import { IconLinkExternal, IconSize, Tooltip } from "hds-react";
import { memoize } from "lodash-es";
import { useTranslation } from "next-i18next/pages";
import styled from "styled-components";
import type { TFunction } from "next-i18next/pages";
import { convertWeekday } from "ui/src/modules/conversion";
import { timeToMinutes, formatTimeRange } from "ui/src/modules/date-utils";
import type { AllocatedSectionsTableElementFragment } from "@gql/gql-types";
import { CustomTable } from "@/components/Table";
import { getApplicantName, truncate } from "@/modules/helpers";
import { getApplicationUrl, getReservationUrl } from "@/modules/urls";
import { ExternalTableLink, TableLink } from "@/styled";

const unitsTruncateLength = 23;
const applicantTruncateLength = 20;

type AllocatedSectionsTableProps = Readonly<{
  sort: string | null;
  sortChanged: (field: string) => void;
  schedules: AllocatedSectionsTableElementFragment[];
  isLoading?: boolean;
}>;

type ApplicationScheduleView = {
  key: string;
  applicationPk?: number;
  pk?: number;
  applicantName?: string;
  name: string;
  unitName?: string;
  allocatedReservationUnitName?: string;
  time: string;
  link: string;
  accessCodeActiveAlert?: string;
};

function timeSlotMapper(t: TFunction, slot: AllocatedSectionsTableElementFragment): ApplicationScheduleView {
  const allocatedReservationUnit = slot.reservationUnitOption.reservationUnit;
  const allocatedReservationUnitName = allocatedReservationUnit.nameFi ?? "-";
  const allocatedUnit = allocatedReservationUnit.unit?.nameFi ?? "-";

  const application = slot.reservationUnitOption.applicationSection?.application;
  const applicantName = getApplicantName(application);

  const isAllocated = !slot.reservationUnitOption.isRejected;

  const day = convertWeekday(slot.dayOfTheWeek);
  const timeRange = formatTimeRange(timeToMinutes(slot.beginTime), timeToMinutes(slot.endTime));
  const timeString = isAllocated ? `${t("translation:dayShort." + day)} ${timeRange}` : "-";
  const name = slot.reservationUnitOption.applicationSection.name;

  const applicationPk = application.pk ?? 0;
  const reservationPk = slot.reservationSeries?.reservations[0]?.pk ?? null;
  const link = getReservationUrl(reservationPk);
  const accessCodeActiveAlert =
    slot.reservationSeries?.shouldHaveActiveAccessCode && !slot.reservationSeries?.isAccessCodeIsActiveCorrect
      ? t("accessType:accessCodeState.ACCESS_CODE_PENDING")
      : "";
  return {
    key: `${applicationPk}-${slot.pk}`,
    applicationPk,
    pk: slot.reservationUnitOption.applicationSection.pk ?? 0,
    applicantName,
    allocatedReservationUnitName,
    unitName: allocatedUnit,
    time: timeString,
    name,
    link,
    accessCodeActiveAlert,
  };
}

const StyledTooltip = styled(Tooltip)`
  position: absolute;
  left: calc(var(--spacing-l) * -1);
  top: 0;
`;

const COLS = [
  {
    headerTKey: "applicationSection:headings.id",
    isSortable: true,
    key: "application_id,application_section_id",
    transform: ({ pk, applicationPk }: ApplicationScheduleView) => `${applicationPk}-${pk}`,
  },
  {
    headerTKey: "applicationSection:headings.customer",
    isSortable: true,
    key: "applicant",
    transform: ({ applicantName, applicationPk, pk }: ApplicationScheduleView) => (
      <ExternalTableLink href={getApplicationUrl(applicationPk, pk)}>
        {truncate(applicantName ?? "-", applicantTruncateLength)}
        <IconLinkExternal size={IconSize.ExtraSmall} aria-hidden="true" />
      </ExternalTableLink>
    ),
  },
  {
    headerTKey: "applicationSection:schedule.headings.eventName",
    isSortable: true,
    key: "application_event_name_fi",
    transform: ({ name }: ApplicationScheduleView) => {
      return <span>{truncate(name ?? "-", unitsTruncateLength)}</span>;
    },
  },
  {
    headerTKey: "applicationSection:headings.unit",
    isSortable: true,
    key: "allocated_unit_name_fi",
    transform: ({ unitName }: ApplicationScheduleView) => {
      return <span>{truncate(unitName ?? "-", unitsTruncateLength)}</span>;
    },
  },
  {
    headerTKey: "applicationSection:schedule.headings.reservationUnit",
    isSortable: true,
    key: "allocated_reservation_unit_name_fi",
    transform: ({ allocatedReservationUnitName, accessCodeActiveAlert }: ApplicationScheduleView) => {
      return (
        <span style={{ position: "relative" }}>
          {truncate(allocatedReservationUnitName ?? "-", unitsTruncateLength)}
          {accessCodeActiveAlert !== "" && <StyledTooltip>{accessCodeActiveAlert}</StyledTooltip>}
        </span>
      );
    },
  },
  {
    headerTKey: "applicationSection:schedule.headings.time",
    isSortable: true,
    key: "allocated_time_of_week",
    transform: ({ time, link }: ApplicationScheduleView) => {
      if (link !== "") {
        return <TableLink href={link}>{time}</TableLink>;
      }
      return <span>{time}</span>;
    },
  },
];

const getColumnConfig = (t: TFunction) =>
  COLS.map(({ headerTKey, ...col }) => ({
    ...col,
    headerName: t(headerTKey),
  }));
export const SORT_KEYS = COLS.filter((c) => c.isSortable).map((c) => c.key);

export function AllocatedSectionsTable({
  sort,
  sortChanged: onSortChanged,
  schedules: scheduleList,
  isLoading,
}: AllocatedSectionsTableProps): React.ReactElement {
  const { t } = useTranslation();

  const viewList = scheduleList.map((aes) => timeSlotMapper(t, aes));

  const columnList = memoize(() => getColumnConfig(t))();

  if (viewList.length === 0) {
    const name = t("applicationSection:allocated.emptyFilterPageName");
    return <div>{t("common:noFilteredResults", { name })}</div>;
  }

  const sortField = sort?.replaceAll("-", "") ?? "";
  const sortDirection = sort?.startsWith("-") ? "desc" : "asc";
  return (
    <CustomTable
      setSort={onSortChanged}
      indexKey="key"
      isLoading={isLoading}
      rows={viewList}
      cols={columnList}
      initialSortingColumnKey={sortField}
      initialSortingOrder={sortDirection}
    />
  );
}

export const ALLOCATED_SECTIONS_TABLE_ELEMENT_FRAGMENT = gql`
  fragment AllocatedSectionsTableElement on AllocatedTimeSlotNode {
    id
    pk
    dayOfTheWeek
    endTime
    beginTime
    reservationSeries {
      id
      pk
      shouldHaveActiveAccessCode
      isAccessCodeIsActiveCorrect
      reservations {
        id
        pk
      }
    }
    reservationUnitOption {
      id
      isRejected
      isLocked
      preferredOrder
      applicationSection {
        id
        pk
        name
        reservationsEndDate
        reservationsBeginDate
        reservationMinDuration
        reservationMaxDuration
        application {
          pk
          id
          ...ApplicationName
        }
      }
      reservationUnit {
        id
        nameFi
        unit {
          id
          nameFi
        }
      }
    }
  }
`;
