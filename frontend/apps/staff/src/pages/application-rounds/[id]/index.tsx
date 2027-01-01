import React, { useEffect, useState } from "react";
import type { GetServerSidePropsContext } from "next";
import { gql } from "@apollo/client";
import { Button, Tabs } from "hds-react";
import { uniqBy } from "lodash-es";
import { useTranslation } from "next-i18next/pages";
import { serverSideTranslations } from "next-i18next/pages/serverSideTranslations";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import styled from "styled-components";
import { ButtonLikeLink } from "ui/src/components/ButtonLikeLink";
import { ApplicationRoundStatusLabel } from "ui/src/components/statuses";
import { errorToast } from "ui/src/components/toast";
import { createNodeId, filterNonNullable, ignoreMaybeArray, toNumber } from "ui/src/modules/helpers";
import { Flex, H1, NoWrap, TabWrapper, TitleSection } from "ui/src/styled";
import {
  ApplicationRoundStatusChoice,
  useApplicationRoundQuery,
  UserPermissionChoice,
  ApplicationRoundDocument,
  CheckPermissionsDocument,
  CurrentUserDocument,
} from "@gql/gql-types";
import type {
  ApplicationRoundAdminFragment,
  Maybe,
  CurrentUserQuery,
  ApplicationRoundQuery,
  ApplicationRoundQueryVariables,
  CheckPermissionsQuery,
  CheckPermissionsQueryVariables,
} from "@gql/gql-types";
import { fetchFilterOptionsSafe, getFilterOptions } from "@/hooks/useFilterOptions";
import { useSetSearchParams } from "@/hooks/useSetSearchParams";
import { createClient } from "@/modules/apolloClient";
import { NOT_FOUND_SSR_VALUE } from "@/modules/const";
import { isApplicationRoundInProgress } from "@/modules/helpers";
import { hasPermission } from "@/modules/permissionHelper";
import type { TagOptionsList } from "@/modules/search";
import { getApplicationRoundUrl } from "@/modules/urls";
import { TimeframeStatus } from "@lib/application-rounds";
import {
  ReviewEndAllocation,
  ApplicationDataLoader,
  Filters,
  ApplicationSectionDataLoader,
  TimeSlotDataLoader,
  RejectedOccurrencesDataLoader,
} from "@lib/application-rounds/[id]";

const TabContent = styled(Flex).attrs({
  $direction: "column",
  $gap: "m",
  $marginTop: "s",
})``;

type ServerSideProps = Awaited<ReturnType<typeof getServerSideProps>>["props"];
type ApplicationRoundProps = Readonly<Exclude<ServerSideProps, { notFound: boolean }>>;

export default function ApplicationRound({
  applicationRound: applicationRoundOriginal,
  optionsData,
  unitOptions: unitOptionList,
}: ApplicationRoundProps): React.ReactElement {
  const { t } = useTranslation();
  const [isInProgress, setIsInProgress] = useState(false);

  /// Always valid, because the page only renders for an existing application round
  const pk = applicationRoundOriginal?.pk ?? 0;
  const { data, previousData, refetch, error } = useApplicationRoundQuery({
    variables: { id: createNodeId("ApplicationRoundNode", pk) },
    pollInterval: isInProgress ? 10_000 : 0,
  });

  useEffect(() => {
    if (error == null) return;
    errorToast({ text: t("errors:errorFetchingData") });
  }, [error, t]);

  const applicationRound = data?.applicationRound ?? previousData?.applicationRound ?? applicationRoundOriginal;

  const searchParams = useSearchParams();
  const setParams = useSetSearchParams();

  // onCompleted does not run on a refetch, so use useEffect.
  useEffect(() => {
    if (data) {
      // oxlint-disable-next-line react/set-state-in-effect -- this is correct if we poll
      setIsInProgress(isApplicationRoundInProgress(data.applicationRound));
    }
  }, [data]);

  // user has no access to specific unit through URL with search params -> remove it from URL
  useEffect(() => {
    const unitParam = searchParams.getAll("unit");
    if (unitParam.length > 0) {
      const filteredUnitList = unitParam.filter((u) => unitOptionList.some((unit) => unit.value === Number(u)));
      if (filteredUnitList.length !== unitParam.length) {
        const newSearchParams = new URLSearchParams(searchParams);
        newSearchParams.delete("unit");
        for (const unit of filteredUnitList) {
          newSearchParams.append("unit", unit);
        }
        void setParams(newSearchParams);
      }
    }
  }, [unitOptionList, searchParams, setParams]);

  const originalOptions = getFilterOptions(t, optionsData);
  const reservationUnitOptionList = getRoundReservationUnitOptions(applicationRound);
  const options: TagOptionsList = {
    ...originalOptions,
    // overloads because we are filtering these (and because of the translations we have to do it on the client)
    reservationUnits: reservationUnitOptionList,
    units: unitOptionList,
  };

  const selectedTab = searchParams.get("tab") ?? "applications";
  const activeTabIndex = selectedTab === "sections" ? 1 : selectedTab === "allocated" ? 2 : 0;
  const handleTabChange: (tab: string) => Promise<void> = async (tab) => {
    const params = new URLSearchParams(searchParams);
    params.set("tab", tab);
    await setParams(params);
  };

  const isApplicationRoundEnded = hasApplicationRoundEnded(applicationRound);

  // isSettingHandledAllowed = Reservations can be created
  // status.Handled = Reservations are created, but not sent to the applicants
  // i.e. status.InAllocation -> isSettingHandledAllowed -> status.Handled -> status.ResultsSent
  const canSetHandledOrSendResults =
    applicationRound.isSettingHandledAllowed || applicationRound.status === ApplicationRoundStatusChoice.Handled;

  return (
    <>
      <TitleSection>
        <div>
          <H1 $hasNoMargin>{applicationRound.nameFi}</H1>
          <Flex $justifyContent="flex-start" $direction="row" $marginTop="xs">
            <TimeframeStatus
              applicationPeriodBeginsAt={applicationRound.applicationPeriodBeginsAt}
              applicationPeriodEndsAt={applicationRound.applicationPeriodEndsAt}
            />
            <Link href={getApplicationRoundUrl(pk, "criteria")}>{t("applicationRound:roundCriteria")}</Link>
          </Flex>
        </div>
        <ApplicationRoundStatusLabel status={applicationRound.status} />
      </TitleSection>

      <Flex $justifyContent="space-between" $direction="row-reverse" $alignItems="center">
        {!isApplicationRoundEnded &&
          (isAllocationEnabled(applicationRound) ? (
            <ButtonLikeLink href={`${pk}/allocation`} variant="primary" size="large">
              <NoWrap>{t("applicationRound:allocate")}</NoWrap>
            </ButtonLikeLink>
          ) : (
            <Button disabled>{t("applicationRound:allocate")}</Button>
          ))}
        {canSetHandledOrSendResults && <ReviewEndAllocation applicationRound={applicationRound} refetch={refetch} />}
      </Flex>

      <TabWrapper>
        <Tabs initiallyActiveTab={activeTabIndex}>
          <Tabs.TabList>
            <Tabs.Tab onClick={() => handleTabChange("applications")}>{t("applicationRound:applications")}</Tabs.Tab>
            <Tabs.Tab onClick={() => handleTabChange("sections")}>{t("applicationRound:appliedReservations")}</Tabs.Tab>
            <Tabs.Tab onClick={() => handleTabChange("allocated")}>
              {isApplicationRoundEnded
                ? t("applicationRound:madeReservations")
                : t("applicationRound:allocatedReservations")}
            </Tabs.Tab>
            {isApplicationRoundEnded && (
              <Tabs.Tab onClick={() => handleTabChange("rejected")}>
                {t("applicationRound:rejectedOccurrences")}
              </Tabs.Tab>
            )}
          </Tabs.TabList>

          <Tabs.TabPanel>
            <TabContent>
              <Filters options={options} isApplicantEnabled />
              <ApplicationDataLoader applicationRoundPk={applicationRound.pk ?? 0} />
            </TabContent>
          </Tabs.TabPanel>

          <Tabs.TabPanel>
            <TabContent>
              <Filters options={options} statusOption="section" isApplicantEnabled />
              <ApplicationSectionDataLoader applicationRoundPk={applicationRound.pk ?? 0} />
            </TabContent>
          </Tabs.TabPanel>

          <Tabs.TabPanel>
            <TabContent>
              <Filters
                options={options}
                isApplicantEnabled
                isWeekdayEnabled
                isReservationUnitEnabled
                isAccessCodeStateEnabled
              />
              <TimeSlotDataLoader applicationRoundPk={applicationRound.pk ?? 0} unitOptions={unitOptionList} />
            </TabContent>
          </Tabs.TabPanel>

          {isApplicationRoundEnded && (
            <Tabs.TabPanel>
              <TabContent>
                <Filters options={options} isReservationUnitEnabled />
                <RejectedOccurrencesDataLoader
                  applicationRoundPk={applicationRound.pk ?? 0}
                  unitOptions={unitOptionList}
                />
              </TabContent>
            </Tabs.TabPanel>
          )}
        </Tabs>
      </TabWrapper>
    </>
  );
}

/// Do permission checks in SSR since they don't change and the extra query refreshes cause loading spinners
export async function getServerSideProps({ locale, query, req }: GetServerSidePropsContext) {
  const pk = toNumber(ignoreMaybeArray(query.id));

  if (pk == null || pk <= 0) {
    return NOT_FOUND_SSR_VALUE;
  }

  const client = createClient(req);
  const { data } = await client.query<ApplicationRoundQuery, ApplicationRoundQueryVariables>({
    query: ApplicationRoundDocument,
    variables: { id: createNodeId("ApplicationRoundNode", pk) },
  });
  const { applicationRound } = data;
  const unitList = filterNonNullable(applicationRound?.reservationUnits.map((x) => x.unit?.pk));

  if (!applicationRound) {
    return NOT_FOUND_SSR_VALUE;
  }

  const { data: viewPermissionData } = await client.query<CheckPermissionsQuery, CheckPermissionsQueryVariables>({
    query: CheckPermissionsDocument,
    variables: {
      units: unitList,
      permission: UserPermissionChoice.CanViewApplications,
    },
  });

  const { data: managePermissionData } = await client.query<CheckPermissionsQuery, CheckPermissionsQueryVariables>({
    query: CheckPermissionsDocument,
    variables: {
      units: unitList,
      permission: UserPermissionChoice.CanManageApplications,
    },
  });
  const canSeePage =
    viewPermissionData.checkPermissions?.hasPermission || managePermissionData.checkPermissions?.hasPermission;

  const options = await fetchFilterOptionsSafe(client, { applicationRound: pk });

  // User might have permissions to see the page, but not to see any units in the application round
  const user = await client.query<CurrentUserQuery>({
    query: CurrentUserDocument,
  });
  const unitOptionList = getUserPermissionFilteredUnits(applicationRound, user.data.currentUser);

  if (!canSeePage || unitOptionList.length === 0) {
    return NOT_FOUND_SSR_VALUE;
  }

  return {
    props: {
      pk,
      optionsData: options?.data ?? null,
      unitOptions: unitOptionList,
      applicationRound,
      ...(await serverSideTranslations(locale ?? "fi")),
    },
  };
}

function toOption(
  instance: Pick<
    | ApplicationRoundAdminFragment["reservationUnits"][number]
    | ApplicationRoundAdminFragment["reservationUnits"][number]["unit"],
    "nameFi" | "pk"
  >
) {
  if (instance?.pk == null || instance.nameFi == null) {
    return null;
  }
  const { nameFi, pk } = instance;
  return { label: nameFi, value: pk };
}

function getRoundReservationUnitOptions(
  applicationRound: Maybe<Pick<ApplicationRoundAdminFragment, "reservationUnits">> | undefined
) {
  return filterNonNullable(applicationRound?.reservationUnits.map((reservationUnit) => toOption(reservationUnit)));
}

function getRoundUnitOptions(reservationUnitList: ApplicationRoundAdminFragment["reservationUnits"]) {
  return filterNonNullable(reservationUnitList.map((x) => toOption(x?.unit)));
}

function getUserPermissionFilteredUnits(
  applicationRound: Maybe<ApplicationRoundAdminFragment> | undefined,
  user: CurrentUserQuery["currentUser"]
): Array<{ label: string; value: number }> {
  // Return all units that the user has permission to view or manage in the application round
  const reservationUnitList = filterNonNullable(applicationRound?.reservationUnits);
  const unitOptionList = getRoundUnitOptions(reservationUnitList).filter(
    (unit) =>
      hasPermission(user, UserPermissionChoice.CanViewApplications, unit.value) ||
      hasPermission(user, UserPermissionChoice.CanManageApplications, unit.value)
  );
  return uniqBy(unitOptionList, (unit) => unit.value).sort((a, b) => a.label.localeCompare(b.label));
}

function isAllocationEnabled(
  applicationRound: Maybe<Pick<ApplicationRoundAdminFragment, "status" | "applicationsCount">> | undefined
): boolean {
  return (
    applicationRound != null &&
    applicationRound.status === ApplicationRoundStatusChoice.InAllocation &&
    applicationRound.applicationsCount != null &&
    applicationRound.applicationsCount > 0
  );
}

function hasApplicationRoundEnded(applicationRound: Pick<ApplicationRoundAdminFragment, "status">): boolean {
  return (
    applicationRound.status === ApplicationRoundStatusChoice.Handled ||
    applicationRound.status === ApplicationRoundStatusChoice.ResultsSent
  );
}

export const APPLICATION_ROUND_ADMIN_FRAGMENT = gql`
  fragment ApplicationRoundAdmin on ApplicationRoundNode {
    id
    pk
    nameFi
    status
    applicationPeriodBeginsAt
    applicationPeriodEndsAt
    applicationsCount
    isSettingHandledAllowed
    reservationCreationStatus
    reservationUnits {
      id
      pk
      nameFi
      unit {
        id
        pk
        nameFi
      }
    }
  }
`;

export const APPLICATION_ROUND_QUERY = gql`
  query ApplicationRound($id: ID!) {
    applicationRound(id: $id) {
      ...ApplicationRoundAdmin
    }
  }
`;
