import React from "react";
import type { GetServerSidePropsContext } from "next";
import { gql } from "@apollo/client";
import { useTranslation } from "next-i18next/pages";
import { serverSideTranslations } from "next-i18next/pages/serverSideTranslations";
import { filterNonNullable } from "ui/src/modules/helpers";
import { Flex, H1, H2 } from "ui/src/styled";
import {
  ApplicationRoundOrderingChoices,
  ApplicationRoundStatusChoice,
  ApplicationRoundsUiDocument,
} from "@gql/gql-types";
import type {
  ApplicationRoundFieldsFragment,
  ApplicationRoundsUiQuery,
  ApplicationRoundsUiQueryVariables,
} from "@gql/gql-types";
import { Breadcrumb } from "@/components/Breadcrumb";
import { ApplicationRoundCard } from "@/lib/recurring";
import { createApolloClient } from "@/modules/apolloClient";

type Props = Awaited<ReturnType<typeof getServerSideProps>>["props"];

export async function getServerSideProps(ctx: GetServerSidePropsContext) {
  const now = new Date();
  const { locale } = ctx;
  const apolloClient = createApolloClient(ctx);

  const { data } = await apolloClient.query<ApplicationRoundsUiQuery, ApplicationRoundsUiQueryVariables>({
    query: ApplicationRoundsUiDocument,
    variables: {
      orderBy: [ApplicationRoundOrderingChoices.PkAsc],
    },
  });
  const applicationRoundList = filterNonNullable(data?.applicationRounds?.edges.map((n) => n?.node));

  const filteredApplicationRoundList = applicationRoundList.filter(
    (applicationRound) =>
      new Date(applicationRound.publicDisplayBeginsAt) <= now && new Date(applicationRound.publicDisplayEndsAt) >= now
  );

  return {
    props: {
      applicationRounds: filteredApplicationRoundList,
      ...(await serverSideTranslations(locale ?? "fi")),
    },
  };
}

function RecurringLander({
  applicationRounds: applicationRoundList,
}: Readonly<Pick<Props, "applicationRounds">>): React.ReactElement {
  const { t } = useTranslation();

  const active = applicationRoundList
    .filter((x) => isActiveRound(x))
    .sort((a, b) => compTimeStrings(a.applicationPeriodEndsAt, b.applicationPeriodEndsAt));

  const upcoming = applicationRoundList
    .filter((x) => isFutureRound(x))
    .sort((a, b) => compTimeStrings(a.applicationPeriodBeginsAt, b.applicationPeriodBeginsAt));

  const past = applicationRoundList
    .filter((x) => isPastRound(x))
    .sort((a, b) => compTimeStrings(a.applicationPeriodEndsAt, b.applicationPeriodEndsAt));

  const routeList = [
    {
      title: t("breadcrumb:recurring"),
    },
  ] as const;

  return (
    <>
      <Breadcrumb routes={routeList} />
      <div>
        <H1 $marginTop="none">{t("recurringLander:heading")}</H1>
        <p>{t("recurringLander:subHeading")}</p>
      </div>
      <>
        <Flex data-testid="recurring-lander__application-round-container--active">
          <H2 $hasNoMargin>{t("recurringLander:roundHeadings.active")}</H2>
          {active.length > 0 ? (
            active.map((round) => <ApplicationRoundCard key={round.pk} applicationRound={round} />)
          ) : (
            <p>{t("recurringLander:noRounds")}</p>
          )}
        </Flex>
        {upcoming.length > 0 && (
          <Flex data-testid="recurring-lander__application-round-container--pending">
            <H2 $hasNoMargin>{t("recurringLander:roundHeadings.pending")}</H2>
            {upcoming.map((round) => (
              <ApplicationRoundCard key={round.pk} applicationRound={round} />
            ))}
          </Flex>
        )}
        {past.length > 0 && (
          <Flex data-testid="recurring-lander__application-round-container--past">
            <H2 $hasNoMargin>{t("recurringLander:roundHeadings.past")}</H2>
            {past.map((round) => (
              <ApplicationRoundCard key={round.pk} applicationRound={round} />
            ))}
          </Flex>
        )}
      </>
    </>
  );
}

function isPastRound(round: Pick<ApplicationRoundFieldsFragment, "status">): boolean {
  return round.status !== ApplicationRoundStatusChoice.Open && round.status !== ApplicationRoundStatusChoice.Upcoming;
}

function isFutureRound(round: Pick<ApplicationRoundFieldsFragment, "status">): boolean {
  return round.status === ApplicationRoundStatusChoice.Upcoming;
}

function isActiveRound(round: Pick<ApplicationRoundFieldsFragment, "status">): boolean {
  return round.status === ApplicationRoundStatusChoice.Open;
}

function getDateTime(date: string) {
  return new Date(date).getTime();
}

function compTimeStrings(a: string, b: string) {
  return getDateTime(a) - getDateTime(b);
}

export default RecurringLander;

export const APPLICATION_ROUND_FRAGMENT = gql`
  fragment ApplicationRoundFields on ApplicationRoundNode {
    ...ApplicationRoundCard
    publicDisplayBeginsAt
    publicDisplayEndsAt
    criteriaFi
    criteriaEn
    criteriaSv
    notesWhenApplyingFi
    notesWhenApplyingEn
    notesWhenApplyingSv
    reservationUnits {
      id
      pk
      unit {
        id
        pk
      }
    }
  }
`;

export const APPLICATION_ROUNDS = gql`
  ${APPLICATION_ROUND_FRAGMENT}
  query ApplicationRoundsUi($orderBy: [ApplicationRoundOrderingChoices]) {
    applicationRounds(orderBy: $orderBy) {
      edges {
        node {
          ...ApplicationRoundFields
        }
      }
    }
  }
`;
