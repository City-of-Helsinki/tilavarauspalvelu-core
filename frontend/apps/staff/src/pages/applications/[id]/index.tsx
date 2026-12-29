import React, { useRef } from "react";
import type { ReactNode } from "react";
import type { GetServerSidePropsContext } from "next";
import { gql } from "@apollo/client";
import { Button, ButtonSize, ButtonVariant, IconArrowRedo, IconCross, LoadingSpinner, Tag } from "hds-react";
import { isEqual, trim } from "lodash-es";
import { useTranslation } from "next-i18next/pages";
import { serverSideTranslations } from "next-i18next/pages/serverSideTranslations";
import styled from "styled-components";
import type { ApolloQueryResult } from "@apollo/client";
import type { TFunction } from "next-i18next/pages";
import { logError } from "@ui/modules/errors";
import { ApplicationTimePreview } from "ui/src/components/ApplicationTimePreview";
import { ApplicationStatusLabel } from "ui/src/components/statuses";
import { useDisplayError } from "ui/src/hooks";
import { breakpoints } from "ui/src/modules/const";
import {
  formatDateRange,
  formatDateTime,
  formatDuration,
  parseValidDateObject,
  parseApiDate,
} from "ui/src/modules/date-utils";
import { createNodeId, filterNonNullable, ignoreMaybeArray, toNumber } from "ui/src/modules/helpers";
import { CenterSpinner, Flex, fontMedium, H1, H3, H4, TitleSection } from "ui/src/styled";
import {
  ApplicationFormType,
  ApplicationRoundStatusChoice,
  ApplicationStatusChoice,
  ReserveeType,
  useApplicationAdminQuery,
  useRejectAllApplicationOptionsMutation,
  useRejectAllSectionOptionsMutation,
  useRejectRestMutation,
  useRestoreAllApplicationOptionsMutation,
  useRestoreAllSectionOptionsMutation,
  UserPermissionChoice,
} from "@gql/gql-types";
import type {
  ApplicationAdminQuery,
  ApplicationPageFieldsFragment,
  ApplicationPageSectionFragment,
  Maybe,
  ReservationUnitOptionFieldsFragment,
} from "@gql/gql-types";
import { Accordion as AccordionBase } from "@/components/Accordion";
import { BirthDate } from "@/components/BirthDate";
import { Error403 } from "@/components/Error403";
import { Error404 } from "@/components/Error404";
import { ScrollIntoView } from "@/components/ScrollIntoView";
import { ShowWhenTargetInvisible } from "@/components/ShowWhenTargetInvisible";
import { StickyHeader } from "@/components/StickyHeader";
import { TimeSelector } from "@/components/TimeSelector";
import { ValueBox } from "@/components/ValueBox";
import { ApplicationWorkingMemo } from "@/components/WorkingMemo";
import { useCheckPermission } from "@/hooks";
import { NOT_FOUND_SSR_VALUE } from "@/modules/const";
import { formatAgeGroup, formatNumber, getApplicantName, translateReserveeType } from "@/modules/helpers";
import { ApplicationDatas, Summary } from "@/styled";

const Value = styled.span`
  ${fontMedium}
`;

const Accordion = styled(AccordionBase)`
  --spacing-unit: 0;

  & h2 {
    --header-padding: var(--spacing-xs);
    margin: 0;
  }
`;

const PreCard = styled.div`
  font-size: var(--fontsize-body-s);
`;

// the default HDS tag css can't align icons properly so we have to do this
const DeclinedTag = styled(Tag)`
  background-color: var(--color-metro-medium-light);

  > span > span {
    display: flex;
    align-items: center;
  }
`;

const KeyValue = ({ k, v, dataId }: Readonly<{ k: string; v?: string; dataId?: string }>): React.ReactElement => (
  <div key={k}>
    <span id={k}>{k}</span>:{" "}
    <Value aria-labelledby={k} data-testid={dataId}>
      {v || "-"}
    </Value>
  </div>
);

function formatApplicationDuration(durationSeconds: number | undefined, t: TFunction, type?: "min" | "max"): string {
  if (!durationSeconds) {
    return "";
  }
  const translationKey = `common:${type}Amount`;
  return `${type ? t(translationKey) : ""} ${formatDuration(t, { seconds: durationSeconds })}`;
}

function applicationSectionDuration(min: number | undefined, max: number | undefined, t: TFunction): string {
  let duration = "";
  if (isEqual(min, max)) {
    duration += formatApplicationDuration(min, t);
  } else {
    duration += formatApplicationDuration(min, t, "min");
    duration += `, ${formatApplicationDuration(max, t, "max")}`;
  }
  return trim(duration, ", ");
}

// An application can be handled while its round is still in allocation. So the round status decides.
function canChangeReservationUnitOptions(application: ApplicationPageFieldsFragment): boolean {
  const isRoundInAllocation = application.applicationRound.status === ApplicationRoundStatusChoice.InAllocation;
  const isApplicationInAllocation =
    application.status === ApplicationStatusChoice.InAllocation ||
    application.status === ApplicationStatusChoice.Handled;
  return isRoundInAllocation && isApplicationInAllocation;
}

function RejectOptionButton({
  option,
  isChangeAllowed,
  refetch,
}: Readonly<{
  option: ReservationUnitOptionFieldsFragment;
  isChangeAllowed: boolean;
  refetch: () => Promise<ApolloQueryResult<ApplicationAdminQuery>>;
}>) {
  const [mutation, { loading }] = useRejectRestMutation();
  const unitList = [option.reservationUnit?.unit?.pk ?? 0];

  const { hasPermission } = useCheckPermission({
    units: unitList,
    permission: UserPermissionChoice.CanManageApplications,
    isAllRequired: true,
  });
  const { t } = useTranslation();
  const displayError = useDisplayError();

  const updateOption = async (
    pk: Maybe<number> | undefined,
    { isRejected }: Readonly<{ isRejected: boolean }>
  ): Promise<void> => {
    try {
      if (pk == null) {
        throw new Error("no pk in option");
      }
      await mutation({
        variables: {
          input: {
            pk,
            isRejected,
          },
        },
      });
      await refetch();
    } catch (err) {
      displayError(err);
    }
  };

  const handleReject = () => {
    return updateOption(option.pk, { isRejected: true });
  };

  const handleRevert = () => {
    return updateOption(option.pk, { isRejected: false });
  };

  const hasAllocations = option.allocatedTimeSlots?.length > 0;
  const isDisabled = !isChangeAllowed || hasAllocations || !hasPermission || option.isLocked;
  const isRejected = option.isRejected;

  if (!hasPermission) {
    return null;
  }
  return (
    <Button
      size={ButtonSize.Small}
      variant={loading ? ButtonVariant.Clear : ButtonVariant.Supplementary}
      iconStart={loading ? <LoadingSpinner small /> : isRejected ? <IconArrowRedo /> : <IconCross />}
      onClick={isRejected ? handleRevert : handleReject}
      disabled={isDisabled || loading}
      data-testid={`reject-btn-${option.pk}`}
    >
      {isRejected ? t("application:section.btnRestore") : t("application:section.btnReject")}
    </Button>
  );
}

function RejectAllOptionsButton({
  section,
  isChangeAllowed,
  refetch,
}: Readonly<{
  section: ApplicationPageSectionFragment;
  isChangeAllowed: boolean;
  refetch: () => Promise<ApolloQueryResult<ApplicationAdminQuery>>;
}>) {
  const { t } = useTranslation();
  const unitList = filterNonNullable(section.reservationUnitOptions.map((x) => x.reservationUnit?.unit?.pk));
  const { hasPermission } = useCheckPermission({
    units: unitList,
    permission: UserPermissionChoice.CanManageApplications,
    isAllRequired: true,
  });

  const [rejectMutation, { loading: rejectLoading }] = useRejectAllSectionOptionsMutation();

  const [restoreMutation, { loading: restoreLoading }] = useRestoreAllSectionOptionsMutation();

  const displayError = useDisplayError();

  const isLoading = rejectLoading || restoreLoading;

  const mutate = async (pk: Maybe<number> | undefined, { restore }: Readonly<{ restore: boolean }>): Promise<void> => {
    try {
      if (pk == null) {
        throw new Error("no pk in section");
      }
      if (isLoading) {
        throw new Error("mutation already in progress");
      }
      const mutation = restore ? restoreMutation : rejectMutation;
      await mutation({
        variables: {
          input: {
            pk,
          },
        },
      });
      await refetch();
    } catch (err) {
      displayError(err);
    }
  };

  const handleRejectAll = () => {
    return mutate(section.pk, { restore: false });
  };

  const handleRestoreAll = () => {
    return mutate(section.pk, { restore: true });
  };

  // codegen types allow undefined so have to do this for debugging
  if (section.allocations == null) {
    logError(`section.allocations is null: ${JSON.stringify(section)}`);
  }

  const isRejected = section.reservationUnitOptions.every((x) => x.isRejected || x.isLocked);
  // edge case: only locked options -> rejection has no effect
  const isAllLocked = section.reservationUnitOptions.every((x) => x.isLocked);
  const hasAllocations = section.allocations != null && section.allocations > 0;
  const canReject = isChangeAllowed && !hasAllocations;
  const isDisabled = !canReject || !hasPermission || isAllLocked;

  if (!hasPermission) {
    return null;
  }
  return (
    <Button
      size={ButtonSize.Small}
      variant={isLoading ? ButtonVariant.Clear : ButtonVariant.Secondary}
      iconStart={isLoading ? <LoadingSpinner small /> : undefined}
      disabled={isDisabled || isLoading}
      onClick={() => (isRejected ? handleRestoreAll() : handleRejectAll())}
    >
      {isRejected ? t("application:section.btnRestoreAll") : t("application:section.btnRejectAll")}
    </Button>
  );
}

const TimeSection = styled.div`
  display: grid;
  gap: var(--spacing-m);

  grid-template-columns: 1fr;
  @media (min-width: ${breakpoints.l}) {
    grid-template-columns: minmax(0, max-content) min-content;
  }
`;

type DataType = {
  index: number;
} & ReservationUnitOptionFieldsFragment;

type ColumnType = {
  key: string;
  transform: (data: DataType) => ReactNode;
};

const ReservationUnitOptionsTable = styled.table`
  border-collapse: collapse;
  width: 100%;
`;

const ReservationUnitOptionRow = styled.tr`
  border-top: 1px solid var(--color-black-20);
`;

const ReservationUnitOptionElement = styled.td<{ $isHiddenOnMobile?: boolean }>`
  box-sizing: border-box;
  padding: var(--spacing-2-xs);
  display: ${({ $isHiddenOnMobile }) => ($isHiddenOnMobile ? "none" : "table-cell")};
  @media (min-width: ${breakpoints.m}) {
    display: table-cell;
  }
`;

// Required for table overflow
const TableWrapper = styled.div`
  display: grid;
  overflow-x: auto;
`;

/// check if the reservation unit option is fully rejected (neither allocated nor possible to allocate here)
/// rejected -> it was denied on application level
/// locked -> it was maybe allocated but can not be allocated here anymore
function isOptionFullyRejected(option: ReservationUnitOptionFieldsFragment): boolean {
  const { isRejected, isLocked, allocatedTimeSlots: allocatedTimeSlotList } = option;
  if (isRejected) {
    return true;
  }
  return isLocked && allocatedTimeSlotList.length === 0;
}

function ReservationUnitOptionsSection({
  section,
  refetch,
  isChangeAllowed,
}: Readonly<{
  section: Pick<ApplicationPageSectionFragment, "reservationUnitOptions">;
  refetch: () => Promise<ApolloQueryResult<ApplicationAdminQuery>>;
  isChangeAllowed: boolean;
}>) {
  const { t } = useTranslation();

  const columnList: ColumnType[] = [
    {
      key: "index",
      transform: (d: DataType) => d.index.toString(),
    },
    {
      key: "unit",
      transform: (reservationUnitOption: ReservationUnitOptionFieldsFragment) =>
        reservationUnitOption?.reservationUnit?.unit?.nameFi ?? "-",
    },
    {
      key: "name",
      transform: (reservationUnitOption: ReservationUnitOptionFieldsFragment) =>
        reservationUnitOption?.reservationUnit?.nameFi ?? "-",
    },
    {
      key: "status",
      transform: (option: ReservationUnitOptionFieldsFragment) =>
        isOptionFullyRejected(option) ? (
          <DeclinedTag iconStart={<IconCross />}>{t("application:rejected")}</DeclinedTag>
        ) : undefined,
    },
    {
      key: "reject",
      transform: (option: ReservationUnitOptionFieldsFragment) => (
        <RejectOptionButton option={option} isChangeAllowed={isChangeAllowed} refetch={refetch} />
      ),
    },
  ];

  const rowList: DataType[] = section.reservationUnitOptions.map((ru, index) => ({
    ...ru,
    index: index + 1,
  }));

  return (
    <TableWrapper>
      <ReservationUnitOptionsTable>
        <tbody>
          {rowList.map((row) => (
            <ReservationUnitOptionRow key={row.pk}>
              {columnList.map((col) => (
                <ReservationUnitOptionElement key={`${col.key}-${row.pk}`} $isHiddenOnMobile={col.key === "status"}>
                  {col.transform(row)}
                </ReservationUnitOptionElement>
              ))}
            </ReservationUnitOptionRow>
          ))}
        </tbody>
      </ReservationUnitOptionsTable>
    </TableWrapper>
  );
}

function ApplicationSectionDetails({
  section,
  application,
  refetch,
}: Readonly<{
  section: ApplicationPageSectionFragment;
  application: ApplicationPageFieldsFragment;
  refetch: () => Promise<ApolloQueryResult<ApplicationAdminQuery>>;
}>): React.ReactElement {
  const { t } = useTranslation();

  const isSportsForm = application.applicationRound.applicationForm === ApplicationFormType.SportsForm;
  const isChangeAllowed = canChangeReservationUnitOptions(application);
  const sport = section.sport?.nameFi || section.sportOther;
  const minDuration = section.reservationMinDuration;
  const maxDuration = section.reservationMaxDuration;
  const duration = applicationSectionDuration(minDuration, maxDuration, t);
  const hash = section.pk?.toString() ?? "";
  const previewId = `requested-times-${section.pk ?? "unknown"}`;
  const heading = `${application.pk ?? "-"}-${section.pk ?? "-"} ${section.name}`;

  const beginDate = parseApiDate(section.reservationsBeginDate);
  const endDate = parseApiDate(section.reservationsEndDate);
  const dates = formatDateRange(beginDate, endDate);
  const ageGroup = section.ageGroup
    ? t("common:agesSuffix", {
        range: trim(formatAgeGroup(section.ageGroup) || undefined, "-"),
      })
    : null;
  return (
    <ScrollIntoView key={section.pk} hash={hash}>
      <Accordion heading={heading} isInitiallyOpen>
        <Flex>
          <ApplicationDatas>
            {section.ageGroup && <ValueBox label={t("applicationSection:ageGroup")} value={ageGroup} />}
            <ValueBox
              label={t("applicationSection:groupSize")}
              value={formatNumber(section.numPersons, t("common:membersSuffix"))}
            />
            <ValueBox label={t("applicationSection:purpose")} value={section.purpose?.nameFi ?? undefined} />
            {isSportsForm && (
              <>
                <ValueBox label={t("applicationSection:participantGender")} value={section.participantGender?.nameFi} />
                <ValueBox label={t("applicationSection:sport")} value={sport} />
                <ValueBox label={t("applicationSection:leagueLevel")} value={section.leagueLevel} />
              </>
            )}
            <ValueBox label={t("applicationSection:eventDuration")} value={duration} />
            <ValueBox label={t("applicationSection:eventsPerWeek")} value={`${section.appliedReservationsPerWeek}`} />
            <ValueBox label={t("applicationSection:dates")} value={dates} />
            {section.priceOption != null && (
              <ValueBox label={t("applicationSection:priceOption")} value={section.priceOption.nameFi} />
            )}
            {isSportsForm && (
              <ValueBox
                label={t("applicationSection:multipleReservationsPerDayWish")}
                value={section.multipleReservationsPerDayWish}
              />
            )}
          </ApplicationDatas>
          <Flex $justifyContent="space-between" $direction="row" $alignItems="center">
            <H4 as="h3">{t("applicationSection:requestedReservationUnits")}</H4>
            <RejectAllOptionsButton section={section} refetch={refetch} isChangeAllowed={isChangeAllowed} />
          </Flex>
          <ReservationUnitOptionsSection section={section} refetch={refetch} isChangeAllowed={isChangeAllowed} />
          <H4 as="h3">{t("applicationSection:requestedTimes")}</H4>
          <TimeSection>
            <TimeSelector applicationSection={section} alternativeId={previewId} />
            <div id={previewId}>
              <ApplicationTimePreview schedules={section.suitableTimeRanges} />
            </div>
          </TimeSection>
        </Flex>
      </Accordion>
    </ScrollIntoView>
  );
}

function RejectApplicationButton({
  application,
  refetch,
}: Readonly<{
  application: ApplicationPageFieldsFragment;
  refetch: () => Promise<ApolloQueryResult<ApplicationAdminQuery>>;
}>): React.ReactElement | null {
  const { t } = useTranslation();
  const unitList = filterNonNullable(
    application.applicationSections?.flatMap((section) =>
      section.reservationUnitOptions?.map((x) => x.reservationUnit?.unit?.pk)
    )
  );
  const { hasPermission } = useCheckPermission({
    units: unitList,
    permission: UserPermissionChoice.CanManageApplications,
    isAllRequired: true,
  });

  const [rejectionMutation, { loading: isRejectionLoading }] = useRejectAllApplicationOptionsMutation();

  const [restoreMutation, { loading: isRestoreLoading }] = useRestoreAllApplicationOptionsMutation();
  const displayError = useDisplayError();

  const isLoading = isRejectionLoading || isRestoreLoading;

  const updateApplication = async (
    pk: Maybe<number> | undefined,
    { shouldReject }: Readonly<{ shouldReject: boolean }>
  ): Promise<void> => {
    try {
      if (pk == null) {
        throw new Error("no pk in application");
      }
      if (isLoading) {
        throw new Error("mutation already in progress");
      }

      const mutation = shouldReject ? rejectionMutation : restoreMutation;
      await mutation({
        variables: {
          input: {
            pk,
          },
        },
      });
      await refetch();
    } catch (err) {
      displayError(err);
    }
  };

  const handleRejectAll = () => {
    return updateApplication(application.pk, { shouldReject: true });
  };

  const handleRestoreAll = () => {
    return updateApplication(application.pk, { shouldReject: false });
  };

  const isChangeAllowed = canChangeReservationUnitOptions(application);
  const applicationSectionList = application.applicationSections ?? [];
  const hasBeenAllocated = applicationSectionList.some((section) =>
    section.reservationUnitOptions.some((option) => option.allocatedTimeSlots?.length > 0)
  );
  const canReject = isChangeAllowed && !hasBeenAllocated;
  const isRejected = applicationSectionList.every((section) =>
    section.reservationUnitOptions.every((option) => option.isRejected || option.isLocked)
  );
  // edge case: only locked options -> rejection has no effect
  const isAllLocked = applicationSectionList.every((section) =>
    section.reservationUnitOptions.every((x) => x.isLocked)
  );
  const isDisabled = !canReject || !hasPermission || isAllLocked;

  if (!hasPermission) {
    return null;
  }

  return (
    <Button
      variant={ButtonVariant.Secondary}
      size={ButtonSize.Small}
      onClick={() => (isRejected ? handleRestoreAll() : handleRejectAll())}
      disabled={isDisabled}
    >
      {isRejected ? t("application:btnRestore") : t("application:btnReject")}
    </Button>
  );
}

export default function ApplicationPage({ pk }: ApplicationPageProps): React.ReactElement | null {
  const ref = useRef<HTMLHeadingElement>(null);
  const { t } = useTranslation();

  const {
    data,
    loading: isLoading,
    refetch,
  } = useApplicationAdminQuery({
    skip: !(pk > 0),
    variables: { id: createNodeId("ApplicationNode", pk) },
  });

  const application = data?.application;
  const applicationRound = application?.applicationRound;

  if (isLoading) {
    return <CenterSpinner />;
  }

  // The query returns null both when the application does not exist and when the user has no permission.
  const canView = application != null;
  if (!canView) {
    return <Error403 />;
  }

  if (applicationRound == null) {
    return <Error404 />;
  }

  const isOrganisation = !!application.organisationName;
  // Old applications of the default form can have active members. Show them only on the sports form.
  const isSportsForm = applicationRound.applicationForm === ApplicationFormType.SportsForm;

  const hasBillingAddress =
    !!application.billingStreetAddress &&
    application.billingStreetAddress === application.organisationStreetAddress &&
    application.billingPostCode === application.organisationPostCode &&
    application.billingCity === application.organisationCity;

  const applicantType = translateReserveeType(t, application?.applicantType, application?.organisationIdentifier);
  const municipality = application.municipality
    ? t(`common:municipalities.${application.municipality.toUpperCase()}`)
    : "-";
  const customerName = getApplicantName(application);

  const applicationSectionList = application.applicationSections ?? [];

  return (
    <>
      <ShowWhenTargetInvisible target={ref as React.RefObject<HTMLHeadingElement>}>
        <StickyHeader name={customerName} tagline={`${t("application:id")}: ${application.pk}`} />
      </ShowWhenTargetInvisible>
      <>
        <TitleSection>
          <H1 ref={ref} $hasNoMargin>
            {customerName}
          </H1>
          {application.status != null && <ApplicationStatusLabel status={application.status} user="admin" />}
        </TitleSection>
        <PreCard>
          {t("application:applicationReceivedTime")},{" "}
          {formatDateTime(parseValidDateObject(application?.updatedAt), {
            includeWeekday: false,
            includeTimeSeparator: false,
          })}
        </PreCard>
        <div>
          <RejectApplicationButton application={application} refetch={refetch} />
        </div>

        <Summary>
          <KeyValue
            k={t("application:applicantType")}
            v={applicantType}
            dataId="application-details__data--applicant-type"
          />
          <KeyValue k={t("common:municipality")} v={municipality} />
          {isOrganisation && (
            <KeyValue k={t("application:coreActivity")} v={application.organisationCoreBusiness || "-"} />
          )}
          <KeyValue k={t("application:numHours")} v="-" />
          <KeyValue k={t("application:numTurns")} v="-" />
        </Summary>

        <Accordion heading={t("reservation:workingMemo")} isInitiallyOpen={application.workingMemo.length > 0}>
          <ApplicationWorkingMemo applicationPk={pk} refetch={refetch} initialValue={application.workingMemo} />
        </Accordion>
        {applicationSectionList.map((section) => (
          <ApplicationSectionDetails section={section} application={application} key={section.pk} refetch={refetch} />
        ))}

        <H3 as="h2" $hasNoMargin style={{ marginTop: "var(--spacing-xl)" }}>
          {t("application:customerBasicInfo")}
        </H3>
        <ApplicationDatas>
          <ValueBox label={t("application:authenticatedUser")} value={application.user?.email} />
          <ValueBox label={t("application:applicantType")} value={applicantType} />
          {isOrganisation && (
            <>
              <ValueBox label={t("application:organisationName")} value={application.organisationName} />
              <ValueBox label={t("application:coreActivity")} value={application.organisationCoreBusiness} />
              <ValueBox label={t("common:municipality")} value={municipality} />
              <ValueBox label={t("application:identificationNumber")} value={application.organisationIdentifier} />
              {isSportsForm && (
                <ValueBox
                  label={t("application:organisationActiveMembers")}
                  value={application.organisationActiveMembers?.toString()}
                />
              )}
            </>
          )}
          <ValueBox label={t("application:headings.additionalInformation")} value={application.additionalInformation} />
          <ValueBox
            label={t("application:headings.userBirthDate")}
            value={<BirthDate applicationPk={application.pk ?? 0} />}
          />
        </ApplicationDatas>
        <H3 as="h2" $hasNoMargin>
          {t("application:contactPersonInformation")}
        </H3>
        <ApplicationDatas>
          <ValueBox label={t("application:contactPersonFirstName")} value={application.contactPersonFirstName} />
          <ValueBox label={t("application:contactPersonLastName")} value={application.contactPersonLastName} />
          <ValueBox label={t("application:contactPersonEmail")} value={application.contactPersonEmail} />
          <ValueBox label={t("application:contactPersonPhoneNumber")} value={application.contactPersonPhoneNumber} />
        </ApplicationDatas>

        {isOrganisation ? (
          <>
            <H3 as="h2" $hasNoMargin>
              {t("application:contactInformation")}
            </H3>
            <ApplicationDatas>
              <ValueBox label={t("common:streetAddress")} value={application.organisationStreetAddress} />
              <ValueBox label={t("common:postalNumber")} value={application.organisationPostCode} />
              <ValueBox label={t("common:postalDistrict")} value={application.organisationCity} />
            </ApplicationDatas>
          </>
        ) : null}

        {hasBillingAddress ? (
          <>
            <H3 as="h2" $hasNoMargin>
              {application.applicantType === ReserveeType.Individual
                ? t("application:contactInformation")
                : t("common:billingAddress")}
            </H3>
            <ApplicationDatas>
              <ValueBox label={t("common:streetAddress")} value={application.billingStreetAddress} />
              <ValueBox label={t("common:postalNumber")} value={application.billingPostCode} />
              <ValueBox label={t("common:postalDistrict")} value={application.billingCity} />
            </ApplicationDatas>
          </>
        ) : null}
      </>
    </>
  );
}

type ServerSideProps = Awaited<ReturnType<typeof getServerSideProps>>["props"];
type ApplicationPageProps = Readonly<Exclude<ServerSideProps, { notFound: boolean }>>;

export async function getServerSideProps({ locale, query }: GetServerSidePropsContext) {
  const pk = toNumber(ignoreMaybeArray(query.id));
  if (pk == null || pk <= 0) {
    return NOT_FOUND_SSR_VALUE;
  }

  return {
    props: {
      pk,
      ...(await serverSideTranslations(locale ?? "fi")),
    },
  };
}

export const APPLICATION_PAGE_SECTION_FRAGMENT = gql`
  fragment ApplicationPageSection on ApplicationSectionNode {
    ...ApplicationSectionCommon
    ...TimeSelectorFields
    suitableTimeRanges {
      ...SuitableTime
    }
    purpose {
      id
      pk
      nameFi
    }
    priceOption {
      id
      pk
      nameFi
    }
    sport {
      id
      nameFi
    }
    sportOther
    participantGender {
      id
      nameFi
    }
    leagueLevel
    multipleReservationsPerDayWish
    allocations
    reservationUnitOptions {
      id
      ...ReservationUnitOptionFields
    }
  }
`;

// Only include fields here that other components need.
export const APPLICATION_PAGE_FRAGMENT = gql`
  fragment ApplicationPageFields on ApplicationNode {
    id
    pk
    status
    updatedAt
    ...ApplicantFields
    ...ApplicantNameFields
    applicationRound {
      id
      pk
      nameFi
      applicationForm
      status
    }
    applicationSections {
      ...ApplicationPageSection
    }
  }
`;

export const RESERVATION_UNIT_OPTION_FRAGMENT = gql`
  fragment ReservationUnitOptionFields on ReservationUnitOptionNode {
    id
    pk
    isRejected
    isLocked
    allocatedTimeSlots {
      pk
      id
    }
    reservationUnit {
      id
      pk
      nameFi
      unit {
        id
        pk
        nameFi
      }
      applicationRoundTimeSlots {
        ...ApplicationRoundTimeSlots
      }
    }
  }
`;

export const APPLICATION_ADMIN_QUERY = gql`
  query ApplicationAdmin($id: ID!) {
    application(id: $id) {
      ...ApplicationPageFields
      workingMemo
      user {
        id
        email
      }
    }
  }
`;

export const REJECT_ALL_SECTION_OPTIONS = gql`
  mutation RejectAllSectionOptions($input: RejectAllSectionOptionsMutationInput!) {
    rejectAllSectionOptions(input: $input) {
      pk
    }
  }
`;

export const RESTORE_ALL_SECTION_OPTIONS = gql`
  mutation RestoreAllSectionOptions($input: RestoreAllSectionOptionsMutationInput!) {
    restoreAllSectionOptions(input: $input) {
      pk
    }
  }
`;

export const REJECT_APPLICATION = gql`
  mutation RejectAllApplicationOptions($input: RejectAllApplicationOptionsMutationInput!) {
    rejectAllApplicationOptions(input: $input) {
      pk
    }
  }
`;

export const RESTORE_APPLICATION = gql`
  mutation RestoreAllApplicationOptions($input: RestoreAllApplicationOptionsMutationInput!) {
    restoreAllApplicationOptions(input: $input) {
      pk
    }
  }
`;
