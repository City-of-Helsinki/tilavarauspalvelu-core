import React, { useEffect, useMemo, useState } from "react";
import type { GetServerSidePropsContext, InferGetServerSidePropsType } from "next";
import { gql } from "@apollo/client";
import { addDays } from "date-fns";
import { Tabs, TabList, Tab, TabPanel } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import { serverSideTranslations } from "next-i18next/pages/serverSideTranslations";
import { useRouter } from "next/router";
import styled from "styled-components";
import { errorToast } from "ui/src/components/toast";
import { formatApiDate } from "ui/src/modules/date-utils";
import { filterNonNullable } from "ui/src/modules/helpers";
import { TabWrapper, H1, CenterSpinner } from "ui/src/styled";
import {
  ReservationStateChoice,
  ReservationOrderingChoices,
  useListReservationsQuery,
  ReservationTypeChoice,
} from "@gql/gql-types";
import { Breadcrumb } from "@/components/Breadcrumb";
import { useSession } from "@/hooks";
import { ReservationCard } from "@/lib/reservation";

const StyledTabPanel = styled(TabPanel)`
  display: flex;
  flex-flow: column nowrap;
  gap: var(--spacing-m);
  margin-top: var(--spacing-m);
`;

const EmptyMessage = styled.div`
  margin-left: var(--spacing-xl);
`;

function Reservations(_props: Readonly<InferGetServerSidePropsType<typeof getServerSideProps>>): React.ReactElement {
  const router = useRouter();
  const { t } = useTranslation();
  const { isAuthenticated, user: currentUser } = useSession();
  const { error: routerError } = router.query;

  const [tab, setTab] = useState<"upcoming" | "past" | "cancelled">("upcoming");

  const today = useMemo(() => new Date(), []);
  const {
    data,
    loading: isLoading,
    error,
  } = useListReservationsQuery({
    skip: !currentUser?.pk,
    variables: {
      state:
        tab === "cancelled"
          ? [ReservationStateChoice.Cancelled]
          : [
              ReservationStateChoice.Confirmed,
              ReservationStateChoice.RequiresHandling,
              ReservationStateChoice.WaitingForPayment,
              ReservationStateChoice.Denied,
            ],
      orderBy:
        tab === "upcoming" ? [ReservationOrderingChoices.BeginsAtAsc] : [ReservationOrderingChoices.BeginsAtDesc],
      user: currentUser?.pk ?? 0,
      // Today's reservations are in upcoming, also the ones that have ended.
      beginDate: tab === "upcoming" ? formatApiDate(today) : undefined,
      endDate: tab === "past" ? formatApiDate(addDays(today, -1)) : undefined,
      reservationType: ReservationTypeChoice.Normal,
    },
  });

  useEffect(() => {
    if (error == null) return;
    errorToast({ text: t("common:error.dataError") });
  }, [error, t]);

  useEffect(() => {
    if (routerError === "order1") {
      errorToast({ text: t("reservation:confirmationError.body") });
    }
  }, [routerError, t]);

  // The middleware redirects a user who is not logged in, so this is only a guard.
  if (!isAuthenticated) {
    return <div>{t("common:error.notAuthenticated")}</div>;
  }

  const reservationList = filterNonNullable(data?.reservations?.edges?.map((edge) => edge?.node));

  const routeList = [
    {
      title: t("breadcrumb:reservations"),
    },
  ] as const;

  return (
    <>
      <Breadcrumb routes={routeList} />
      <H1 $marginTop="none">{t(`navigation:Item.reservations`)}</H1>
      {/* HDS tabs doesn't support data-testid */}
      <TabWrapper data-testid="Reservations--page__tab_container">
        <Tabs>
          <TabList>
            <Tab onClick={() => setTab("upcoming")}>{t("reservation:upcomingReservations")}</Tab>
            <Tab onClick={() => setTab("past")}>{t("reservation:pastReservations")}</Tab>
            <Tab onClick={() => setTab("cancelled")}>{t("reservation:cancelledReservations")}</Tab>
          </TabList>
          <StyledTabPanel>
            {isLoading ? (
              <CenterSpinner />
            ) : reservationList.length === 0 ? (
              <EmptyMessage>{t("reservation:noUpcomingReservations")}</EmptyMessage>
            ) : (
              reservationList?.map((reservation) => (
                <ReservationCard key={reservation.pk} reservation={reservation} type="upcoming" />
              ))
            )}
          </StyledTabPanel>
          <StyledTabPanel>
            {isLoading ? (
              <CenterSpinner />
            ) : reservationList.length === 0 ? (
              <EmptyMessage>{t("reservation:noPastReservations")}</EmptyMessage>
            ) : (
              reservationList?.map((reservation) => (
                <ReservationCard key={reservation.pk} reservation={reservation} type="past" />
              ))
            )}
          </StyledTabPanel>
          <StyledTabPanel>
            {isLoading ? (
              <CenterSpinner />
            ) : reservationList.length === 0 ? (
              <EmptyMessage>{t("reservation:noCancelledReservations")}</EmptyMessage>
            ) : (
              reservationList?.map((reservation) => (
                <ReservationCard key={reservation.pk} reservation={reservation} type="cancelled" />
              ))
            )}
          </StyledTabPanel>
        </Tabs>
      </TabWrapper>
    </>
  );
}

export async function getServerSideProps({ locale }: GetServerSidePropsContext) {
  return {
    props: {
      ...(await serverSideTranslations(locale ?? "fi")),
    },
  };
}

export default Reservations;

export const LIST_RESERVATIONS = gql`
  query ListReservations(
    $beginDate: Date
    $endDate: Date
    $state: [ReservationStateChoice]
    $user: [Int]
    $reservationUnits: [Int]
    $orderBy: [ReservationOrderingChoices]
    $reservationType: [ReservationTypeChoice]!
  ) {
    reservations(
      beginDate: $beginDate
      endDate: $endDate
      state: $state
      user: $user
      reservationUnits: $reservationUnits
      orderBy: $orderBy
      reservationType: $reservationType
    ) {
      edges {
        node {
          ...ReservationCard
        }
      }
    }
  }
`;
