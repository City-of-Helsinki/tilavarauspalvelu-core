import React from "react";
import { gql } from "@apollo/client";
import { useTranslation } from "next-i18next/pages";
import type { ApolloError } from "@apollo/client";
import { getPermissionErrors } from "@ui/modules/apollo/helpers";
import { errorToast } from "ui/src/components/toast";
import { filterEmptyArray, filterNonNullable } from "ui/src/modules/helpers";
import { CenterSpinner } from "ui/src/styled";
import {
  AllocatedTimeSlotOrderingChoices,
  ApplicationSectionStatusChoice,
  useAllocatedTimeSlotsQuery,
} from "@gql/gql-types";
import { More } from "@/components/More";
import { useGetFilterSearchParams } from "@/hooks";
import { useSort } from "@/hooks/useSort";
import { LIST_PAGE_SIZE } from "@/modules/const";
import { AllocatedSectionsTable, SORT_KEYS } from "./AllocatedSectionsTable";

type TimeSlotDataLoaderProps = Readonly<{
  applicationRoundPk: number;
  unitOptions: Array<{ label: string; value: number }>;
}>;

export function TimeSlotDataLoader({
  unitOptions: unitOptionList,
  applicationRoundPk,
}: TimeSlotDataLoaderProps): React.ReactElement {
  const { t } = useTranslation();

  const [orderBy, handleSortChanged] = useSort(SORT_KEYS);

  const {
    textFilter,
    unitFilter,
    unitGroupFilter,
    reservationUnitFilter,
    applicantTypeFilter,
    accessCodeStateFilter,
    weekDayFilter,
  } = useGetFilterSearchParams({ unitOptions: unitOptionList });

  const query = useAllocatedTimeSlotsQuery({
    skip: !applicationRoundPk,
    variables: {
      first: LIST_PAGE_SIZE,
      applicationRound: applicationRoundPk,
      orderBy: filterEmptyArray(transformOrderBy(orderBy)),
      textSearch: textFilter,
      allocatedUnit: unitFilter,
      unitGroup: unitGroupFilter,
      allocatedReservationUnit: reservationUnitFilter,
      applicantType: applicantTypeFilter,
      applicationSectionStatus: [ApplicationSectionStatusChoice.Handled, ApplicationSectionStatusChoice.InAllocation],
      accessCodeState: accessCodeStateFilter,
      dayOfTheWeek: weekDayFilter,
    },
    onError: (err: ApolloError) => {
      const permErrorList = getPermissionErrors(err);
      if (permErrorList.length > 0) {
        errorToast({ text: t("errors:noPermission") });
      } else {
        errorToast({ text: t("errors:errorFetchingData") });
      }
    },
    fetchPolicy: "cache-and-network",
    nextFetchPolicy: "cache-first",
  });

  const { fetchMore, previousData, loading, data } = query;

  const dataToUse = data ?? previousData;
  if (loading && !dataToUse) {
    return <CenterSpinner />;
  }

  const totalCount = dataToUse?.allocatedTimeSlots?.totalCount ?? 0;
  const allocatedTimeSlotList = filterNonNullable(dataToUse?.allocatedTimeSlots?.edges.map((edge) => edge?.node));

  return (
    <>
      <span>
        <b>
          {totalCount} {t("applicationRound:applicationEventCount")}
        </b>
      </span>
      <AllocatedSectionsTable
        schedules={allocatedTimeSlotList}
        sort={orderBy}
        sortChanged={handleSortChanged}
        isLoading={loading}
      />
      <More
        totalCount={totalCount}
        count={allocatedTimeSlotList.length}
        pageInfo={dataToUse?.allocatedTimeSlots?.pageInfo}
        fetchMore={(after) => fetchMore({ variables: { after } })}
      />
    </>
  );
}

function transformOrderBy(orderBy: string | null): AllocatedTimeSlotOrderingChoices[] {
  if (orderBy == null) {
    return [];
  }
  const description = orderBy.startsWith("-");
  const rest = description ? orderBy.slice(1) : orderBy;
  switch (rest) {
    case "allocated_reservation_unit_name_fi":
      return description
        ? [AllocatedTimeSlotOrderingChoices.AllocatedReservationUnitNameFiDesc]
        : [AllocatedTimeSlotOrderingChoices.AllocatedReservationUnitNameFiAsc];
    case "allocated_unit_name_fi":
      return description
        ? [AllocatedTimeSlotOrderingChoices.AllocatedUnitNameFiDesc]
        : [AllocatedTimeSlotOrderingChoices.AllocatedUnitNameFiAsc];
    case "application_event_name_fi":
      return description
        ? [AllocatedTimeSlotOrderingChoices.ApplicationSectionNameDesc]
        : [AllocatedTimeSlotOrderingChoices.ApplicationSectionNameAsc];
    case "applicant":
      return description
        ? [AllocatedTimeSlotOrderingChoices.ApplicantDesc]
        : [AllocatedTimeSlotOrderingChoices.ApplicantAsc];
    case "application_id,application_section_id":
    case "application_id,-application_section_id":
      return description
        ? [
            AllocatedTimeSlotOrderingChoices.ApplicationPkDesc,
            AllocatedTimeSlotOrderingChoices.ApplicationSectionPkDesc,
          ]
        : [AllocatedTimeSlotOrderingChoices.ApplicationPkAsc, AllocatedTimeSlotOrderingChoices.ApplicationSectionPkAsc];
    case "allocated_time_of_week":
      return description
        ? [AllocatedTimeSlotOrderingChoices.AllocatedTimeOfWeekDesc]
        : [AllocatedTimeSlotOrderingChoices.AllocatedTimeOfWeekAsc];
    default:
      return [];
  }
}

export const ALLOCATED_TIME_SLOTS_QUERY = gql`
  query AllocatedTimeSlots(
    $applicationRound: Int!
    $allocatedUnit: [Int]
    $unitGroup: [Int]
    $applicantType: [ReserveeType]
    $applicationSectionStatus: [ApplicationSectionStatusChoice]
    $allocatedReservationUnit: [Int]
    $dayOfTheWeek: [Weekday]
    $textSearch: String
    $accessCodeState: [AccessCodeState]
    $orderBy: [AllocatedTimeSlotOrderingChoices]
    $after: String
    $first: Int
  ) {
    allocatedTimeSlots(
      after: $after
      first: $first
      applicationRound: $applicationRound
      allocatedUnit: $allocatedUnit
      unitGroup: $unitGroup
      applicantType: $applicantType
      applicationSectionStatus: $applicationSectionStatus
      allocatedReservationUnit: $allocatedReservationUnit
      accessCodeState: $accessCodeState
      dayOfTheWeek: $dayOfTheWeek
      textSearch: $textSearch
      orderBy: $orderBy
    ) {
      edges {
        node {
          ...AllocatedSectionsTableElement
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
