import React, { useEffect } from "react";
import type { GetServerSidePropsContext } from "next";
import { gql } from "@apollo/client";
import { Tabs } from "hds-react";
import { uniqBy } from "lodash-es";
import { useTranslation } from "next-i18next/pages";
import { serverSideTranslations } from "next-i18next/pages/serverSideTranslations";
import { useSearchParams } from "next/navigation";
import styled from "styled-components";
import { useVisibilityChange } from "@ui/hooks";
import { logError } from "@ui/modules/errors";
import { errorToast } from "ui/src/components/toast";
import { createNodeId, filterNonNullable, ignoreMaybeArray, sort, toNumber } from "ui/src/modules/helpers";
import { CenterSpinner, fontMedium, H1, Strong, TabWrapper } from "ui/src/styled";
import {
  ApplicationRoundFilterDocument,
  useAllApplicationEventsQuery,
  useApplicationSectionAllocationsQuery,
  UserPermissionChoice,
} from "@gql/gql-types";
import type {
  ApplicationRoundFilterQuery,
  ApplicationRoundFilterQueryVariables,
  ApplicationRoundFilterUnitFragment,
  ApplicationSectionAllocationsQueryVariables,
} from "@gql/gql-types";
import { Error403 } from "@/components/Error403";
import { LinkPrevious } from "@/components/LinkPrevious";
import { useGetFilterSearchParams, useSession } from "@/hooks";
import { useSetSearchParams } from "@/hooks/useSetSearchParams";
import { Filters } from "@/lib/application-rounds/[id]/allocation/Filters";
import { clearHighlightParams } from "@/lib/application-rounds/[id]/allocation/hooks";
import { createClient } from "@/modules/apolloClient";
import {
  ALLOCATION_POLL_INTERVAL_MS,
  NOT_FOUND_SSR_VALUE,
  VALID_ALLOCATION_APPLICATION_STATUSES,
} from "@/modules/const";
import { truncate } from "@/modules/helpers";
import { hasPermission as hasUnitPermission } from "@/modules/permissionHelper";
import { AllocationPageContent } from "@lib/application-rounds/[id]/allocation";

const MAX_RES_UNIT_NAME_LENGTH = 35;

const Ingress = styled.p`
  font-size: var(--fontsize-body-xl);
  margin: 0;
`;

const TabList = styled(Tabs.TabList)`
  ${fontMedium};
`;

const Tab = styled(Tabs.Tab)`
  &&& > span:before {
    z-index: 1;
  }
`;

/* Hidden and not removed, so the content under it does not jump while it loads. */
const NumberOfResultsContainer = styled.div<{ $isHidden: boolean }>`
  --color-focus-outline: var(--color-coat-of-arms);
  visibility: ${({ $isHidden }) => ($isHidden ? "hidden" : "visible")};
  display: flex;
  gap: var(--spacing-s);

  & button {
    border: none;
    text-decoration: underline;
    background-color: transparent;

    &:hover {
      cursor: pointer;
    }

    &:focus {
      outline: none;
      box-shadow: 0 0 0 3px var(--color-focus-outline);
      transition: box-shadow 0.4s ease-in-out;
    }
  }
`;

type ApplicationRoundFilterQueryType = NonNullable<ApplicationRoundFilterQuery["applicationRound"]>;
type ReservationUnitFilterQueryType = NonNullable<ApplicationRoundFilterQueryType>["reservationUnits"][0];

function useQueryVariables(
  applicationRound: ApplicationRoundFilterQueryType,
  defaultReservationUnitPk: number
): ApplicationSectionAllocationsQueryVariables {
  const {
    textFilter: nameFilter,
    applicantTypeFilter,
    orderFilter: preferredOrderFilter,
    ageGroupFilter,
    municipalityFilter,
    purposeFilter,
    priorityFilter,
    reservationUnitFilter,
  } = useGetFilterSearchParams();

  const includePreferredOrder10OrHigher =
    preferredOrderFilter != null && preferredOrderFilter.length > 0 ? preferredOrderFilter.some((x) => x > 10) : null;
  const selectedReservationUnit = reservationUnitFilter?.[0] ?? defaultReservationUnitPk;

  return {
    applicationRound: applicationRound.pk ?? 0,
    priority: priorityFilter,
    preferredOrder: preferredOrderFilter,
    includePreferredOrder10OrHigher,
    textSearch: nameFilter,
    municipality: municipalityFilter,
    applicantType: applicantTypeFilter,
    purpose: purposeFilter,
    ageGroup: ageGroupFilter,
    reservationUnit: selectedReservationUnit,
    applicationStatus: VALID_ALLOCATION_APPLICATION_STATUSES,
    beginDate: applicationRound?.reservationPeriodBeginDate ?? "",
    endDate: applicationRound?.reservationPeriodEndDate ?? "",
  };
}

function mapOrderFilter(value: ApplicationSectionAllocationsQueryVariables["preferredOrder"]): number[] {
  if (value == null) {
    return [];
  }
  if (typeof value === "number") {
    return [value];
  }
  return filterNonNullable(value);
}

type ApplicationRoundAllocationProps = Readonly<{
  applicationRound: ApplicationRoundRoutedProps["applicationRound"];
  units: ApplicationRoundFilterUnitFragment[];
  reservationUnits: ReservationUnitFilterQueryType[];
}>;

function ApplicationRoundAllocation({
  applicationRound,
  units: unitList,
  reservationUnits: reservationUnitList,
}: ApplicationRoundAllocationProps): React.ReactElement {
  const { t } = useTranslation();

  const searchParams = useSearchParams();
  const setParams = useSetSearchParams();

  /**
   * Show another reservation unit.
   *
   * The Highlight goes with the unit, because it names a section or an allocation on the unit that was shown.
   * Clearing it here keeps it to one navigation, so the view never draws a Highlight of the old unit. The
   * Selection goes with the unit too, and `SelectedSlotsContextProvider` keys its state on the unit for that.
   */
  const setSelectedReservationUnit = (value: number | null) => {
    const newSearchParams = new URLSearchParams(searchParams);
    if (value == null) {
      newSearchParams.delete("reservationUnit");
    } else {
      newSearchParams.set("reservationUnit", value.toString());
    }
    clearHighlightParams(newSearchParams);
    void setParams(newSearchParams);
  };

  const unitFilter = toNumber(searchParams.get("unit"));
  const selectedUnitReservationUnitList = reservationUnitList.filter(
    (ru) => ru.unit?.pk != null && ru.unit.pk === unitFilter
  );
  // remove invalid unit selection (from manipulating query param, or user has no access to the unit)
  const unitReservationUnitList =
    selectedUnitReservationUnitList.length > 0
      ? selectedUnitReservationUnitList
      : reservationUnitList.filter((ru) => ru.unit?.pk != null && ru.unit.pk === unitList[0]?.pk);

  const queryVariables = useQueryVariables(applicationRound, unitReservationUnitList[0]?.pk ?? 0);
  const query = useApplicationSectionAllocationsQuery({
    // skip if the reservation unit is not selected (it is required)
    skip: queryVariables.reservationUnit === 0,
    pollInterval: ALLOCATION_POLL_INTERVAL_MS,
    // Always fetch, because other staff users allocate at the same time
    fetchPolicy: "network-only",
    variables: queryVariables,
  });
  const { data: refreshedData, loading, refetch, previousData, fetchMore, stopPolling, startPolling, error } = query;

  useEffect(() => {
    if (error == null) return;
    errorToast({ text: t("errors:errorFetchingData") });
  }, [error, t]);

  useVisibilityChange({
    onHidden: stopPolling,
    onShow: () => startPolling(ALLOCATION_POLL_INTERVAL_MS),
  });

  useEffect(() => {
    const { pageInfo } = refreshedData?.applicationSections ?? {};
    if (pageInfo?.hasNextPage) {
      void fetchMore({
        variables: {
          after: pageInfo.endCursor,
        },
      });
    }
  }, [refreshedData, fetchMore]);

  const data = refreshedData ?? previousData;
  // A poll keeps the data. Only a change of the variables, such as another tab or filter, empties it until the new
  // result comes. Until then the view still holds the data of the old variables.
  const isLoadingNewData = loading && refreshedData == null;

  const selectedReservationUnit = queryVariables.reservationUnit;
  if (selectedReservationUnit === 0) {
    logError("Skipping allocation query because reservation unit", "warning");
  }

  const affectingAllocationList = filterNonNullable(data?.affectingAllocatedTimeSlots);

  // The count of all application sections of the selected reservation unit
  const { data: allEventsData, previousData: allEventsPreviousData } = useAllApplicationEventsQuery({
    skip: selectedReservationUnit == null || unitFilter == null,
    variables: {
      applicationRound: applicationRound.pk ?? 0,
      reservationUnit: [selectedReservationUnit ?? 0],
      unit: [unitFilter],
      applicationStatus: VALID_ALLOCATION_APPLICATION_STATUSES,
    },
    fetchPolicy: "cache-and-network",
  });

  // The query must also fetch the counted sections, or totalCount is wrong.
  const totalCount =
    allEventsData?.applicationSections?.totalCount ?? allEventsPreviousData?.applicationSections?.totalCount ?? 0;
  const allEventList = filterNonNullable(
    (allEventsData ?? allEventsPreviousData)?.applicationSections?.edges.map((e) => e?.node)
  );
  if (allEventList.length !== totalCount && totalCount < 100) {
    const message = `Total count of application sections "${totalCount}" does not match array length "${allEventList.length}"`;
    logError(message, "warning");
  }
  const totalNumberOfEvents = totalCount;
  // The count of the old tab is not shown, because it would read as the count of the new one.
  const isCountOutOfDate = isLoadingNewData || allEventsData == null;

  const applicationSectionData = data ?? previousData;

  // The query is not filtered, because allocations on other units must show.
  // So drop the unallocated options that do not match preferredOrder here. The calendar filters more later.
  const applicationSectionList = filterNonNullable(
    applicationSectionData?.applicationSections?.edges.map((e) => e?.node)
  )
    .filter((section) => {
      const options = section.reservationUnitOptions.filter((r) => {
        if (r.allocatedTimeSlots.some((ats) => ats.reservationUnitOption.pk === r.pk)) {
          return true;
        }

        const preferredOrderFilter = mapOrderFilter(queryVariables.preferredOrder);
        if (preferredOrderFilter.length > 0) {
          const includedInPreferredOrder =
            preferredOrderFilter.includes(r.preferredOrder) ||
            (queryVariables.includePreferredOrder10OrHigher && r.preferredOrder >= 10);
          return includedInPreferredOrder && r.reservationUnit.pk === selectedReservationUnit;
        }
        return r.reservationUnit.pk === selectedReservationUnit;
      });
      return options.length > 0;
    })
    .map((section) => {
      // The query includes locked and rejected options for the left column.
      // They cannot be allocated, so remove them here.
      const options = section.reservationUnitOptions.filter((r) => {
        if (r.reservationUnit.pk !== selectedReservationUnit) {
          return false;
        }
        return !(r.isLocked || r.isRejected);
      });

      if (options.length === 0) {
        return {
          ...section,
          suitableTimeRanges: [],
        };
      }
      return section;
    });

  const hideSearchTagList = ["unit", "reservationUnit", "aes", "selectionBegin", "selectionEnd", "allocated"];

  const handleResetFilters = () => {
    const newParams = new URLSearchParams();
    for (const [key, value] of searchParams) {
      if (hideSearchTagList.includes(key) && value !== "") {
        newParams.append(key, value);
      }
    }
    void setParams(newParams);
  };

  const handleRefetchApplicationEvents = async () => {
    const id = createNodeId("ApplicationRoundNode", applicationRound.pk ?? 0);
    await query.client.refetchQueries({
      include: ["ApplicationRound", id],
    });
    return refetch();
  };

  const initiallyActiveTab = unitReservationUnitList.findIndex((x) => x.pk != null && x.pk === selectedReservationUnit);

  const reservationUnit =
    unitReservationUnitList.find((x) => x.pk != null && x.pk === selectedReservationUnit) ?? reservationUnitList[0];

  const roundName = applicationRound?.nameFi ?? "-";
  const applicationRoundStatus = applicationRound.status;

  return (
    <>
      <div>
        <H1 $hasNoMargin>{t("allocation:allocationTitle")}</H1>
        <Ingress>{roundName}</Ingress>
      </div>
      <Filters units={unitList} hideSearchTags={hideSearchTagList} isLoading={loading} />
      {/* HDS cannot change the active tab from code, so the key remounts the tabs. This causes a flicker. */}
      <TabWrapper>
        <Tabs initiallyActiveTab={Math.max(initiallyActiveTab, 0)} key={unitFilter ?? "unit-none"}>
          <TabList>
            {unitReservationUnitList.map((ru) => (
              <Tab onClick={() => setSelectedReservationUnit(ru.pk)} key={ru?.pk}>
                {truncate(ru?.nameFi ?? "-", MAX_RES_UNIT_NAME_LENGTH)}
              </Tab>
            ))}
          </TabList>
          {/* The tabs are buttons. Without a panel the HDS tabs break. */}
          <Tabs.TabPanel />
        </Tabs>
      </TabWrapper>
      <NumberOfResultsContainer $isHidden={isCountOutOfDate}>
        {applicationSectionList.length === totalNumberOfEvents ? (
          t("allocation:countAllResults", { count: totalNumberOfEvents })
        ) : (
          <>
            <Strong>
              {applicationSectionList.length} / {totalNumberOfEvents}
            </Strong>
            {t("allocation:countResultsPostfix")}
            <button type="button" onClick={handleResetFilters}>
              {t("allocation:clearFiltersButton")}
            </button>
          </>
        )}
      </NumberOfResultsContainer>
      {reservationUnit ? (
        <AllocationPageContent
          applicationSections={applicationSectionList}
          reservationUnit={reservationUnit}
          relatedAllocations={affectingAllocationList}
          refetchApplicationEvents={handleRefetchApplicationEvents}
          applicationRoundStatus={applicationRoundStatus}
          isLoading={isLoadingNewData}
        />
      ) : loading ? (
        <CenterSpinner />
      ) : null}
    </>
  );
}

/// filter the list of individual units so user can select only the ones they have permission to
function useFilteredUnits(applicationRound: ApplicationRoundFilterQueryType | null) {
  const { user } = useSession();

  const canManageApplications = (unit: ApplicationRoundFilterQueryType["reservationUnits"][0]["unit"]) =>
    unit.pk != null && hasUnitPermission(user, UserPermissionChoice.CanManageApplications, unit?.pk);

  const filteredReservationUnitList = filterNonNullable(applicationRound?.reservationUnits).filter((ru) =>
    canManageApplications(ru.unit)
  );
  const unitList = uniqBy(filterNonNullable(filteredReservationUnitList.map((ru) => ru?.unit)), "pk");

  const sortedUnitList = sort(
    unitList.filter((x) => canManageApplications(x)),
    (a, b) => a.nameFi?.localeCompare(b.nameFi ?? "") ?? 0
  );

  const reservationUnitList = sort(
    uniqBy(filteredReservationUnitList, "pk"),
    (a, b) => a.nameFi?.localeCompare(b.nameFi ?? "") ?? 0
  );

  return [sortedUnitList, reservationUnitList] as const;
}

type ServerSideProps = Awaited<ReturnType<typeof getServerSideProps>>["props"];
type ApplicationRoundRoutedProps = Readonly<Exclude<ServerSideProps, { notFound: boolean }>>;
// A searchParams change runs all hooks of the page again, so every Apollo query of the page runs again.
export default function ApplicationRoundRouted(props: ApplicationRoundRoutedProps): React.ReactElement {
  const { applicationRound } = props;

  const [filteredUnitList, resUnitList] = useFilteredUnits(applicationRound);
  const searchParams = useSearchParams();
  const setParams = useSetSearchParams();
  useEffect(() => {
    const setUnitFilter = (value: number) => {
      // This sets two params in one write.
      const newSearchParams = new URLSearchParams(searchParams);
      newSearchParams.set("unit", value.toString());
      newSearchParams.delete("reservationUnit");
      void setParams(newSearchParams);
    };
    const unitFilter = toNumber(searchParams.get("unit"));
    if (filteredUnitList.length > 0 && (unitFilter == null || unitFilter < 1)) {
      setUnitFilter(filteredUnitList[0]?.pk ?? 0);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps -- this is the correct list, but should be refactored
  }, [filteredUnitList]);

  // user has no access to specific unit through URL with search params -> reset the filter
  useEffect(() => {
    const unit = toNumber(searchParams.get("unit"));
    if (unit != null && !filteredUnitList.some((u) => u.pk === unit)) {
      const newSearchParams = new URLSearchParams(searchParams);
      newSearchParams.delete("unit");
      void setParams(newSearchParams);
    }
  }, [filteredUnitList, searchParams, setParams]);

  if (filteredUnitList.length === 0) {
    return <Error403 />;
  }

  return (
    <>
      <LinkPrevious />
      <ApplicationRoundAllocation
        applicationRound={applicationRound}
        units={filteredUnitList}
        reservationUnits={resUnitList}
      />
    </>
  );
}

export async function getServerSideProps(ctx: GetServerSidePropsContext) {
  const { locale, query, req } = ctx;
  const pk = toNumber(ignoreMaybeArray(query.id));

  if (pk == null || pk <= 0) {
    return NOT_FOUND_SSR_VALUE;
  }

  const client = createClient(req);
  const { data } = await client.query<ApplicationRoundFilterQuery, ApplicationRoundFilterQueryVariables>({
    query: ApplicationRoundFilterDocument,
    variables: { id: createNodeId("ApplicationRoundNode", pk) },
  });

  const { applicationRound } = data;

  if (applicationRound == null) {
    return NOT_FOUND_SSR_VALUE;
  }

  return {
    props: {
      applicationRound,
      ...(await serverSideTranslations(locale ?? "fi")),
    },
  };
}

export const APPLICATION_SECTIONS_FOR_ALLOCATION_QUERY = gql`
  query ApplicationSectionAllocations(
    $applicationRound: Int!
    $applicationStatus: [ApplicationStatusChoice]!
    $status: [ApplicationSectionStatusChoice]
    $applicantType: [ReserveeType]
    $preferredOrder: [Int]
    $textSearch: String
    $priority: [Priority]
    $purpose: [Int]
    $reservationUnit: Int!
    $beginDate: Date!
    $endDate: Date!
    $ageGroup: [Int]
    $municipality: [MunicipalityChoice]
    $includePreferredOrder10OrHigher: Boolean
    $after: String
  ) {
    applicationSections(
      applicationRound: $applicationRound
      applicationStatus: $applicationStatus
      status: $status
      applicantType: $applicantType
      preferredOrder: $preferredOrder
      textSearch: $textSearch
      priority: $priority
      purpose: $purpose
      reservationUnit: [$reservationUnit]
      ageGroup: $ageGroup
      municipality: $municipality
      includePreferredOrder10OrHigher: $includePreferredOrder10OrHigher
      after: $after
    ) {
      edges {
        node {
          ...ApplicationSectionFields
          allocations
          # Every range, also one that already holds an Allocation, because a day can take more than one.
          suitableTimeRanges {
            id
            beginTime
            endTime
            dayOfTheWeek
            priority
          }
          reservationUnitOptions {
            id
            pk
            isRejected
            isLocked
            reservationUnit {
              id
              reservationStartInterval
            }
            allocatedTimeSlots {
              pk
              ...AllocatedTimeSlot
              reservationUnitOption {
                id
                pk
                applicationSection {
                  id
                  pk
                }
              }
            }
          }
        }
      }
      pageInfo {
        endCursor
        hasNextPage
      }
      totalCount
    }
    affectingAllocatedTimeSlots(reservationUnit: $reservationUnit, beginDate: $beginDate, endDate: $endDate) {
      ...AllocatedTimeSlot
    }
  }
`;

// Query the count of the application events for that specific unit + reservationUnit
export const ALL_EVENTS_PER_UNIT_QUERY = gql`
  query AllApplicationEvents(
    $applicationRound: Int!
    $applicationStatus: [ApplicationStatusChoice]!
    $unit: [Int]!
    $reservationUnit: [Int]!
  ) {
    applicationSections(
      applicationRound: $applicationRound
      reservationUnit: $reservationUnit
      unit: $unit
      applicationStatus: $applicationStatus
    ) {
      edges {
        node {
          id
          reservationUnitOptions {
            id
            reservationUnit {
              id
              pk
              nameFi
            }
          }
        }
      }
      totalCount
    }
  }
`;

/* minimal query for allocation page to populate the unit filter and reservation-units tabs
 * only needs to be done once when landing on the page
 * filtered queries only include the reservation-units that match the filters
 */
export const APPLICATION_ROUND_FILTER_OPTIONS = gql`
  query ApplicationRoundFilter($id: ID!) {
    applicationRound(id: $id) {
      id
      pk
      nameFi
      status
      reservationPeriodBeginDate
      reservationPeriodEndDate
      reservationUnits {
        id
        pk
        nameFi
        unit {
          ...ApplicationRoundFilterUnit
        }
      }
    }
  }
`;
