import React from "react";
import type { GetServerSidePropsContext } from "next";
import { gql } from "@apollo/client";
import { Accordion } from "hds-react";
import { orderBy } from "lodash-es";
import { useTranslation } from "next-i18next/pages";
import { serverSideTranslations } from "next-i18next/pages/serverSideTranslations";
import styled from "styled-components";
import { formatDate, parseValidDateObject } from "ui/src/modules/date-utils";
import { filterNonNullable } from "ui/src/modules/helpers";
import { CenterSpinner, Flex, H1 } from "ui/src/styled";
import { ApplicationRoundStatusChoice, useApplicationRoundListQuery, UserPermissionChoice } from "@gql/gql-types";
import type { ApplicationRoundNode, ApplicationRoundListElementFragment } from "@gql/gql-types";
import { AuthorizationChecker } from "@/components/AuthorizationChecker";
import { Error404 } from "@/components/Error404";
import { CustomTable } from "@/components/Table";
import { truncate } from "@/modules/helpers";
import { getApplicationRoundUrl } from "@/modules/urls";
import { TableLink } from "@/styled";
import { ApplicationRoundCard } from "@lib/application-rounds";

const AccordionWithoutTopPadding = styled(Accordion).attrs({
  closeButton: false,
})`
  & > div > div {
    width: 100%;
  }
  & [class*="Accordion-module_accordionHeader__"] {
    padding-top: 0;
    margin-top: 0;
  }
`;

// Keep the table inside the page on mobile.
const StyledAccordion = styled(AccordionWithoutTopPadding).attrs({
  closeButton: false,
})`
  & > div > div {
    display: grid;
    width: 100%;
  }

  /* more space for the name column in the previous rounds table */
  &.previous-rounds td:first-child {
    width: 50%;
  }
`;

function RoundsAccordion({
  rounds: roundList,
  name,
  shouldHideIfEmpty = false,
  isInitiallyOpen,
  emptyContent,
}: Readonly<{
  rounds: ApplicationRoundListElementFragment[];
  shouldHideIfEmpty?: boolean;
  name: string;
  isInitiallyOpen?: boolean;
  emptyContent?: React.ReactElement;
}>): React.ReactElement | null {
  if (roundList.length === 0 && shouldHideIfEmpty) {
    return null;
  }

  return (
    <AccordionWithoutTopPadding heading={name} initiallyOpen={isInitiallyOpen}>
      <Flex $gap="l">
        {roundList.length === 0
          ? emptyContent
          : roundList.map((round) => <ApplicationRoundCard key={round?.pk ?? 0} applicationRound={round} />)}
      </Flex>
    </AccordionWithoutTopPadding>
  );
}

function AllApplicationRounds(): React.ReactElement | null {
  const { t } = useTranslation();

  const { data, loading, error } = useApplicationRoundListQuery();

  const allApplicationRoundList = filterNonNullable(data?.applicationRounds?.edges?.map((ar) => ar?.node));

  if (loading && allApplicationRoundList == null) {
    return <CenterSpinner />;
  }

  if (allApplicationRoundList == null || error != null) {
    return <Error404 />;
  }

  const currentApplicationRoundList = allApplicationRoundList.filter(
    (ar) => ar.status === ApplicationRoundStatusChoice.InAllocation
  );
  const openApplicationRoundList = allApplicationRoundList.filter(
    (ar) => ar.status === ApplicationRoundStatusChoice.Open
  );
  const sentApplicationRoundList = allApplicationRoundList.filter(
    (ar) => ar.status === ApplicationRoundStatusChoice.ResultsSent
  );
  const upcomingApplicationRoundList = allApplicationRoundList.filter(
    (ar) => ar.status === ApplicationRoundStatusChoice.Upcoming
  );
  const handledApplicationRoundList = allApplicationRoundList.filter(
    (ar) => ar.status === ApplicationRoundStatusChoice.Handled
  );

  const columnList = [
    {
      isSortable: true,
      headerName: t("applicationRound:headings.name"),
      transform: (applicationRound: ApplicationRoundNode) => (
        <TableLink href={getApplicationRoundUrl(applicationRound.pk)}>
          <span title={applicationRound.nameFi ?? ""}>{truncate(applicationRound.nameFi ?? "", 50)}</span>
        </TableLink>
      ),
      key: "nameFi",
    },
    {
      isSortable: true,
      headerName: t("applicationRound:headings.reservationUnitCount"),
      transform: (applicationRound: ApplicationRoundNode) => String(applicationRound.applicationsCount),
      key: "applicationsCount",
    },
    {
      isSortable: true,
      headerName: t("applicationRound:headings.applicationCount"),
      transform: (applicationRound: ApplicationRoundNode) => String(applicationRound.reservationUnitCount),
      key: "reservationUnitCount",
    },
    {
      isSortable: true,
      headerName: t("applicationRound:headings.sent"),
      transform: (applicationRound: ApplicationRoundNode) =>
        applicationRound.statusTimestamp ? formatDate(parseValidDateObject(applicationRound.statusTimestamp)) : "-",
      key: "statusTimestampSort",
    },
  ];

  const rowList = orderBy(sentApplicationRoundList, ["statusTimestamp"], ["desc"]).map((a) => ({
    ...a,
    statusTimestampSort: new Date(a.statusTimestamp || "").getTime(),
  }));

  return (
    <>
      <div>
        <H1 $marginTop="l">{t("navigation:applicationRounds")}</H1>
        <p>{t("applicationRound:description")}</p>
      </div>
      <RoundsAccordion
        isInitiallyOpen
        shouldHideIfEmpty
        name={t("applicationRound:groupLabel.handling")}
        rounds={orderBy(currentApplicationRoundList, ["status", "applicationPeriodEndsAt"], ["asc", "asc"])}
      />
      <RoundsAccordion
        name={t("applicationRound:groupLabel.notSent")}
        rounds={handledApplicationRoundList}
        shouldHideIfEmpty
        isInitiallyOpen
      />
      <RoundsAccordion
        name={t("applicationRound:groupLabel.open")}
        rounds={orderBy(openApplicationRoundList, ["applicationPeriodEndsAt", "asc"], [])}
        shouldHideIfEmpty
        isInitiallyOpen
      />
      <RoundsAccordion
        name={t("applicationRound:groupLabel.opening")}
        rounds={orderBy(upcomingApplicationRoundList, ["applicationPeriodBeginsAt"], ["asc"])}
        emptyContent={
          <div>
            <div>{t("applicationRound:noUpcoming")}</div>
          </div>
        }
      />
      <StyledAccordion heading={t("applicationRound:groupLabel.previousRounds")} className="previous-rounds">
        <CustomTable
          isFrontendSortingEnabled
          initialSortingColumnKey="applicantSort"
          initialSortingOrder="asc"
          cols={columnList}
          indexKey="pk"
          rows={rowList}
          variant="light"
        />
      </StyledAccordion>
    </>
  );
}

type PageProps = Readonly<Awaited<ReturnType<typeof getServerSideProps>>["props"]>;
export default function Page(_props: PageProps): React.ReactElement {
  return (
    <AuthorizationChecker permission={UserPermissionChoice.CanManageApplications}>
      <AllApplicationRounds />
    </AuthorizationChecker>
  );
}

export async function getServerSideProps({ locale }: GetServerSidePropsContext) {
  return {
    props: {
      ...(await serverSideTranslations(locale ?? "fi")),
    },
  };
}

export const APPLICATION_ROUND_LIST_FRAGMENT = gql`
  fragment ApplicationRoundListElement on ApplicationRoundNode {
    ...ApplicationRoundCard
    statusTimestamp
  }
`;

export const APPLICATION_ROUND_LIST_QUERY = gql`
  query ApplicationRoundList {
    applicationRounds(onlyWithPermissions: true) {
      edges {
        node {
          ...ApplicationRoundListElement
        }
      }
    }
  }
`;
