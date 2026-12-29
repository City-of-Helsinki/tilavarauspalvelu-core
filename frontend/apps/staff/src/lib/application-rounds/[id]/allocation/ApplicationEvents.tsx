import React, { useId } from "react";
import { LoadingSpinner } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import styled from "styled-components";
import type { ApolloQueryResult } from "@apollo/client";
import { breakpoints } from "ui/src/modules/const";
import { filterNonNullable } from "ui/src/modules/helpers";
import { Flex, H4, fontMedium } from "ui/src/styled";
import { ApplicationSectionStatusChoice } from "@gql/gql-types";
import type {
  ApplicationRoundStatusChoice,
  ApplicationSectionAllocationsQuery,
  ReservationUnitNode,
} from "@gql/gql-types";
import { Accordion } from "@/components/Accordion";
import { useGetFilterSearchParams } from "@/hooks";
import { AllocationCalendar } from "./AllocationCalendar";
import { AllocationColumn } from "./AllocationColumn";
import { ApplicationSectionCard } from "./ApplicationEventCard";
import type { AllocationApplicationSectionCardType } from "./ApplicationEventCard";
import { useFocusAllocatedSlot, useFocusApplicationEvent } from "./hooks";
import { toAllocationPattern, toHighlightRanges } from "./modules/allocationPattern";
import type { AllocatedTimeSlotNodeT, SectionNodeT } from "./modules/applicationRoundAllocation";
import { SelectedSlotsContextProvider, useSelectedSlots } from "./SelectedSlotsContext";

/*
  The applicant column, the grid and the form, in that order. The three fit side by side only on a wide screen.
  Below that, the applicant column takes the first row, so the grid and the form keep the width they need.
*/
const Content = styled.div`
  font-size: var(--fontsize-body-s);
  line-height: var(--lineheight-xl);
  display: grid;
  gap: var(--spacing-s);
  grid-template-columns: 1fr;
  @media (min-width: ${breakpoints.m}) {
    grid-template-columns: auto 1fr;

    > :first-child {
      grid-column: 1 / -1;
    }
  }
  @media (min-width: ${breakpoints.l}) {
    gap: var(--spacing-l);
  }
  @media (min-width: ${breakpoints.xl}) {
    grid-template-columns: 1fr auto 1fr;

    > :first-child {
      grid-column: auto;
    }
  }

  /* Dim the old content while new data loads. */
  &[inert] {
    opacity: 0.3;
  }
`;

/* Covers the old content while new data loads, after a change of the reservation unit or the filters. */
const LoadingCover = styled.div`
  position: relative;
`;

const LoadingOverlay = styled.div`
  position: absolute;
  inset: 0;
  display: flex;
  justify-content: center;
  align-items: flex-start;
`;

/* The content is taller than the screen, so the spinner stays in view while the page scrolls. */
const StickySpinner = styled(LoadingSpinner)`
  position: sticky;
  top: 40vh;
  margin-top: var(--spacing-2-xl);
`;

const StyledAccordion = styled(Accordion)<{ $hasLargeFont?: boolean }>`
  --header-font-size: ${({ $hasLargeFont }) => ($hasLargeFont ? "var(--fontsize-heading-m)" : "var(--fontsize-heading-xs)")};
  > div {
    padding: 0 0 var(--spacing-s) 0;
    > h2,
    > h3,
    > h4,
    > h5 {
      padding: 0;
      ${fontMedium}
    }
  }

  p {
    margin-bottom: var(--spacing-3-xs);
  }
`;

function EventGroupList({
  applicationSections: applicationSectionList,
  reservationUnit,
  type,
  refetch,
}: Readonly<{
  applicationSections: SectionNodeT[];
  reservationUnit: Pick<ReservationUnitNode, "pk">;
  type: AllocationApplicationSectionCardType;
  refetch: () => Promise<ApolloQueryResult<ApplicationSectionAllocationsQuery>>;
}>): React.ReactElement {
  if (applicationSectionList.length === 0) {
    return <div>-</div>;
  }

  return (
    <Flex $gap="2-xs">
      {applicationSectionList.map((ae) => (
        <ApplicationSectionCard
          key={`${ae.pk}-${reservationUnit?.pk}`}
          applicationSection={ae}
          reservationUnit={reservationUnit}
          type={type}
          refetch={refetch}
        />
      ))}
    </Flex>
  );
}

type AllocationPageContentProps = Readonly<{
  applicationSections: SectionNodeT[];
  reservationUnit: Pick<ReservationUnitNode, "pk">;
  refetchApplicationEvents: () => Promise<ApolloQueryResult<ApplicationSectionAllocationsQuery>>;
  applicationRoundStatus: ApplicationRoundStatusChoice;
  relatedAllocations: Array<Pick<AllocatedTimeSlotNodeT, "dayOfTheWeek" | "beginTime" | "endTime">>;
  /** True while new data loads, after a change of the reservation unit or the filters. The props then still hold the old data. */
  isLoading: boolean;
}>;

export function AllocationPageContent(props: AllocationPageContentProps): React.ReactElement {
  return (
    <SelectedSlotsContextProvider reservationUnitPk={props.reservationUnit.pk}>
      <AllocationContent {...props} />
    </SelectedSlotsContextProvider>
  );
}

/**
 * The three columns of the allocation view. It is inside the provider of the Selection,
 * because the hours that the grid draws include the Selection. Then a poll cannot push it out of view.
 */
function AllocationContent({
  applicationSections: applicationSectionList,
  reservationUnit,
  refetchApplicationEvents,
  applicationRoundStatus,
  relatedAllocations: relatedAllocationList,
  isLoading,
}: AllocationPageContentProps): React.ReactElement {
  const { t } = useTranslation();
  const { priorityFilter } = useGetFilterSearchParams();
  const { selection } = useSelectedSlots();
  const [focusedSection] = useFocusApplicationEvent();
  const [focusedAllocation] = useFocusAllocatedSlot();
  const formId = useId();

  // The left column also shows other reservation units. The calendar and the right column use only this one.
  const applicationSectionListForThisUnit = filterNonNullable(applicationSectionList)
    .filter((ae) => {
      if (ae.reservationUnitOptions.length === 0) {
        return false;
      }
      return ae.reservationUnitOptions?.some((a) => a.reservationUnit.pk === reservationUnit.pk);
    })
    .map((ae) => ({
      ...ae,
      reservationUnitOptions: ae.reservationUnitOptions?.filter((ruo) => ruo.reservationUnit.pk === reservationUnit.pk),
    }));

  // One pass over the data for the whole view, so the cells and the time selects use the same hours and Demand.
  const { pattern, extent } = toAllocationPattern({
    sections: applicationSectionListForThisUnit,
    affecting: relatedAllocationList,
    priorityFilter,
    selection,
  });
  const highlightList = toHighlightRanges({
    sections: applicationSectionListForThisUnit,
    sectionPk: focusedSection,
    allocationPk: focusedAllocation,
    priorityFilter,
  });

  return (
    <LoadingCover aria-busy={isLoading}>
      {/* The old content keeps its place, so the page does not jump. It takes no input while it is out of date. */}
      <Content inert={isLoading}>
        <ApplicationSectionColumn
          applicationSections={applicationSectionList}
          reservationUnit={reservationUnit}
          refetchApplicationEvents={refetchApplicationEvents}
        />
        <AllocationCalendar pattern={pattern} extent={extent} highlights={highlightList} formId={formId} />
        <AllocationColumn
          applicationSections={applicationSectionListForThisUnit}
          reservationUnit={reservationUnit}
          refetchApplicationEvents={refetchApplicationEvents}
          applicationRoundStatus={applicationRoundStatus}
          affecting={relatedAllocationList}
          priorityFilter={priorityFilter}
          extent={extent}
          formId={formId}
        />
      </Content>
      {isLoading && (
        <LoadingOverlay>
          <StickySpinner
            loadingText={t("allocation:loadingApplications")}
            loadingFinishedText={t("allocation:applicationsLoaded")}
          />
        </LoadingOverlay>
      )}
    </LoadingCover>
  );
}

// The allocation count covers all reservation units.
const isAllocated = (section: AllocationPageContentProps["applicationSections"][0]) => {
  return section.allocations != null && section.allocations > 0;
};

function ApplicationSectionColumn({
  applicationSections: applicationSectionList,
  reservationUnit,
  refetchApplicationEvents,
}: Readonly<
  Pick<AllocationPageContentProps, "applicationSections" | "refetchApplicationEvents" | "reservationUnit">
>): React.ReactElement {
  const { t } = useTranslation();

  const sectionList = filterNonNullable(applicationSectionList);

  const isAllocatedToThisUnit = (as: (typeof sectionList)[0]) =>
    as.reservationUnitOptions
      .filter((ruo) => ruo.reservationUnit.pk === reservationUnit.pk)
      ?.map((ruo) => ruo.allocatedTimeSlots.length > 0)
      .some(Boolean);

  // Locked is specific to this reservation unit
  const isLocked = (as: (typeof sectionList)[0]) =>
    as.reservationUnitOptions
      .filter((ruo) => ruo.reservationUnit.pk === reservationUnit.pk)
      ?.map((ruo) => ruo.isLocked)
      .some(Boolean);
  const isRejected = (as: (typeof sectionList)[0]) =>
    as.reservationUnitOptions
      .filter((ruo) => ruo.reservationUnit.pk === reservationUnit.pk)
      ?.map((ruo) => ruo.isRejected)
      .some(Boolean);

  // one of:
  // - handled
  // - allocated here and locked
  const allocated = sectionList.filter(
    (as) =>
      as.status === ApplicationSectionStatusChoice.Handled ||
      (isAllocated(as) && isAllocatedToThisUnit(as) && isLocked(as))
  );

  const isPartiallyAllocated = (as: (typeof sectionList)[0]) =>
    as.status !== ApplicationSectionStatusChoice.Handled && isAllocated(as) && !isLocked(as) && !isRejected(as);

  const partiallyAllocated = sectionList.filter((sec) => isPartiallyAllocated(sec));

  // The allocated sections that are locked or rejected
  const locked = sectionList
    .filter((x) => allocated.some((y) => x.pk === y.pk))
    .filter((as) => isLocked(as) || isRejected(as));

  const unallocatedApplicationEventList = (applicationSectionList ?? []).filter(
    (as) => !isAllocated(as) && !isLocked(as) && !isRejected(as)
  );

  return (
    <Flex $gap="s">
      <StyledAccordion isInitiallyOpen $hasLargeFont headingLevel="h2" heading={t("allocation:inAllocationHeader")}>
        <p>{t("allocation:selectApplicant")}</p>
        <EventGroupList
          applicationSections={unallocatedApplicationEventList}
          reservationUnit={reservationUnit}
          type="unallocated"
          refetch={refetchApplicationEvents}
        />
      </StyledAccordion>
      <H4 as="h2" $hasNoMargin>
        {t("allocation:allocatedHeader")}
      </H4>
      <StyledAccordion
        headingLevel="h3"
        heading={t("allocation:partiallyAllocatedHeader")}
        disabled={partiallyAllocated.length === 0}
        isInitiallyOpen
      >
        <EventGroupList
          applicationSections={partiallyAllocated}
          reservationUnit={reservationUnit}
          type="partial"
          refetch={refetchApplicationEvents}
        />
      </StyledAccordion>
      <StyledAccordion
        headingLevel="h3"
        heading={t("allocation:allocatedApplicants")}
        disabled={allocated.length === 0}
        isInitiallyOpen
      >
        <EventGroupList
          applicationSections={allocated}
          reservationUnit={reservationUnit}
          type="allocated"
          refetch={refetchApplicationEvents}
        />
      </StyledAccordion>
      <StyledAccordion
        headingLevel="h3"
        heading={t("allocation:declinedApplicants")}
        disabled={locked.length === 0}
        isInitiallyOpen
      >
        <EventGroupList
          applicationSections={locked}
          reservationUnit={reservationUnit}
          type="declined"
          refetch={refetchApplicationEvents}
        />
      </StyledAccordion>
    </Flex>
  );
}
