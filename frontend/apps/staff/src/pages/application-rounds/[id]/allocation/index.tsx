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
import { LinkPrev } from "@/components/LinkPrev";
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
  --color-focus-outline: #0072c6;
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

function mapOrderFilter(val: ApplicationSectionAllocationsQueryVariables["preferredOrder"]): number[] {
  if (val == null) {
    return [];
  }
  if (typeof val === "number") {
    return [val];
  }
  return val.filter((x): x is number => x != null);
}

type ApplicationRoundAllocationProps = Readonly<{
  applicationRound: ApplicationRoundRoutedProps["applicationRound"];
  units: ApplicationRoundFilterUnitFragment[];
  reservationUnits: ReservationUnitFilterQueryType[];
}>;

function ApplicationRoundAllocation({
  applicationRound,
  units,
  reservationUnits,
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
    const vals = new URLSearchParams(searchParams);
    if (value == null) {
      vals.delete("reservationUnit");
    } else {
      vals.set("reservationUnit", value.toString());
    }
    clearHighlightParams(vals);
    void setParams(vals);
  };

  const unitFilter = toNumber(searchParams.get("unit"));
  const selectedUnitReservationUnits = reservationUnits.filter(
    (ru) => ru.unit?.pk != null && ru.unit.pk === unitFilter
  );
  // remove invalid unit selection (from manipulating query param, or user has no access to the unit)
  const unitReservationUnits =
    selectedUnitReservationUnits.length > 0
      ? selectedUnitReservationUnits
      : reservationUnits.filter((ru) => ru.unit?.pk != null && ru.unit.pk === units[0]?.pk);

  const queryVariables = useQueryVariables(applicationRound, unitReservationUnits[0]?.pk ?? 0);
  const query = useApplicationSectionAllocationsQuery({
    // skip if the reservation unit is not selected (it is required)
    skip: queryVariables.reservationUnit === 0,
    pollInterval: ALLOCATION_POLL_INTERVAL_MS,
    // Always fetch, because other staff users allocate at the same time
    fetchPolicy: "network-only",
    variables: queryVariables,
    onError: () => {
      errorToast({ text: t("errors:errorFetchingData") });
    },
  });
  const { data: refreshedData, loading, refetch, previousData, fetchMore, stopPolling, startPolling } = query;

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

  const affectingAllocations = filterNonNullable(data?.affectingAllocatedTimeSlots);

  // NOTE get the count of all application sections for the selected reservation unit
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

  // NOTE totalCount is fine, but we need to query the things we want to count otherwise it's off by a mile.
  // default to zero because filter returns empty array if no data
  const totalCount =
    allEventsData?.applicationSections?.totalCount ?? allEventsPreviousData?.applicationSections?.totalCount ?? 0;
  const allEvents = filterNonNullable(
    (allEventsData ?? allEventsPreviousData)?.applicationSections?.edges.map((e) => e?.node)
  );
  if (allEvents.length !== totalCount && totalCount < 100) {
    const msg = `Total count of application sections "${totalCount}" does not match array length "${allEvents.length}"`;
    logError(msg, "warning");
  }
  const totalNumberOfEvents = totalCount;
  // The count of the old tab is not shown, because it would read as the count of the new one.
  const isCountOutOfDate = isLoadingNewData || allEventsData == null;

  const appEventsData = data ?? previousData;

  // NOTE we can't filter the query because we need to show allocated in different units
  // so for all data we remove non allocated that don't match the preferredOrder
  // for calendar / right hand side we do more extensive filtering later.
  const applicationSections = filterNonNullable(appEventsData?.applicationSections?.edges.map((e) => e?.node))
    .filter((section) => {
      const opts = section.reservationUnitOptions.filter((r) => {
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
      return opts.length > 0;
    })
    .map((section) => {
      // query includes locked and rejected show we can show them in the left column
      // but no allocation can be made to those
      // which are made using suitableTimeRanges so filter them out
      const opts = section.reservationUnitOptions.filter((r) => {
        if (r.reservationUnit.pk !== selectedReservationUnit) {
          return false;
        }
        return !(r.isLocked || r.isRejected);
      });

      if (opts.length === 0) {
        return {
          ...section,
          suitableTimeRanges: [],
        };
      }
      return section;
    });

  const hideSearchTags = ["unit", "reservationUnit", "aes", "selectionBegin", "selectionEnd", "allocated"];

  const handleResetFilters = () => {
    const newParams = new URLSearchParams();
    for (const [key, value] of searchParams) {
      if (hideSearchTags.includes(key) && value !== "") {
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

  // NOTE findIndex returns -1 if not found
  const initiallyActiveTab = unitReservationUnits.findIndex((x) => x.pk != null && x.pk === selectedReservationUnit);

  const reservationUnit =
    unitReservationUnits.find((x) => x.pk != null && x.pk === selectedReservationUnit) ?? reservationUnits[0];

  const roundName = applicationRound?.nameFi ?? "-";
  const applicationRoundStatus = applicationRound.status;

  return (
    <>
      <div>
        <H1 $noMargin>{t("allocation:allocationTitle")}</H1>
        <Ingress>{roundName}</Ingress>
      </div>
      <Filters units={units} hideSearchTags={hideSearchTags} isLoading={loading} />
      {/* using a key here is a hack to force remounting the tabs
       * remount causes flickering but HDS doesn't allow programmatically changing the active tab
       */}
      <TabWrapper>
        <Tabs initiallyActiveTab={Math.max(initiallyActiveTab, 0)} key={unitFilter ?? "unit-none"}>
          <TabList>
            {unitReservationUnits.map((ru) => (
              <Tab onClick={() => setSelectedReservationUnit(ru.pk)} key={ru?.pk}>
                {truncate(ru?.nameFi ?? "-", MAX_RES_UNIT_NAME_LENGTH)}
              </Tab>
            ))}
          </TabList>
          {/* NOTE: we want the tabs as buttons, without this the HDS tabs break */}
          <Tabs.TabPanel />
        </Tabs>
      </TabWrapper>
      <NumberOfResultsContainer $isHidden={isCountOutOfDate}>
        {applicationSections.length === totalNumberOfEvents ? (
          t("allocation:countAllResults", { count: totalNumberOfEvents })
        ) : (
          <>
            <Strong>
              {applicationSections.length} / {totalNumberOfEvents}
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
          applicationSections={applicationSections}
          reservationUnit={reservationUnit}
          relatedAllocations={affectingAllocations}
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

  const resUnits = filterNonNullable(applicationRound?.reservationUnits).filter((ru) => canManageApplications(ru.unit));
  const units = uniqBy(filterNonNullable(resUnits.map((ru) => ru?.unit)), "pk");

  const sortedUnits = sort(
    units.filter((x) => canManageApplications(x)),
    (a, b) => a.nameFi?.localeCompare(b.nameFi ?? "") ?? 0
  );

  const reservationUnits = sort(uniqBy(resUnits, "pk"), (a, b) => a.nameFi?.localeCompare(b.nameFi ?? "") ?? 0);

  return [sortedUnits, reservationUnits] as const;
}

type ServerSideProps = Awaited<ReturnType<typeof getServerSideProps>>["props"];
type ApplicationRoundRoutedProps = Readonly<Exclude<ServerSideProps, { notFound: boolean }>>;
// NOTE any use of searchParams does a full "redraw" though React is smart enough that components
// are not actually remounted, but all hooks are re-evaluated
// so every apollo query is sent to the server (including user query, filter query, etc.)
export default function ApplicationRoundRouted(props: ApplicationRoundRoutedProps): React.ReactElement {
  const { applicationRound } = props;

  const [filteredUnits, resUnits] = useFilteredUnits(applicationRound);
  const searchParams = useSearchParams();
  const setParams = useSetSearchParams();
  useEffect(() => {
    const setUnitFilter = (value: number) => {
      // NOTE different logic because values are not atomic and we need to set two params
      const vals = new URLSearchParams(searchParams);
      vals.set("unit", value.toString());
      vals.delete("reservationUnit");
      void setParams(vals);
    };
    const unitFilter = toNumber(searchParams.get("unit"));
    if (filteredUnits.length > 0 && (unitFilter == null || unitFilter < 1)) {
      setUnitFilter(filteredUnits[0]?.pk ?? 0);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps -- this is the correct list, but should be refactored
  }, [filteredUnits]);

  // user has no accesss to specific unit through URL with search params -> reset the filter
  useEffect(() => {
    const unit = toNumber(searchParams.get("unit"));
    if (unit != null && !filteredUnits.some((u) => u.pk === unit)) {
      const p = new URLSearchParams(searchParams);
      p.delete("unit");
      void setParams(p);
    }
  }, [filteredUnits, searchParams, setParams]);

  if (filteredUnits.length === 0) {
    return <Error403 />;
  }

  return (
    <>
      <LinkPrev />
      <ApplicationRoundAllocation
        applicationRound={applicationRound}
        units={filteredUnits}
        reservationUnits={resUnits}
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
