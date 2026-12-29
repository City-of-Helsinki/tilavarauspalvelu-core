import React from "react";
import type { GetServerSidePropsContext } from "next";
import { gql } from "@apollo/client";
import { useTranslation } from "next-i18next/pages";
import { serverSideTranslations } from "next-i18next/pages/serverSideTranslations";
import { TimeZoneNotification } from "ui/src/components/TimeZoneNotification";
import { createNodeId, ignoreMaybeArray, toNumber } from "ui/src/modules/helpers";
import { H1 } from "ui/src/styled";
import { SeriesReservationUnitDocument, UserPermissionChoice } from "@gql/gql-types";
import type { SeriesReservationUnitQuery, SeriesReservationUnitQueryVariables } from "@gql/gql-types";
import { AuthorizationChecker } from "@/components/AuthorizationChecker";
import { LinkPrevious } from "@/components/LinkPrevious";
import { createClient } from "@/modules/apolloClient";
import { NOT_FOUND_SSR_VALUE } from "@/modules/const";
import { ReservationSeriesForm } from "@lib/my-units/[id]/recurring/ReservationSeriesForm";

type ServerSideProps = Awaited<ReturnType<typeof getServerSideProps>>["props"];
type PageProps = Readonly<Exclude<ServerSideProps, { notFound: boolean }>>;
export default function Page({ unitPk, reservationUnits: reservationUnitList }: PageProps): React.ReactElement {
  const { t } = useTranslation();

  const reservationUnitOptionList = reservationUnitList.map((unit) => ({
    label: unit?.nameFi ?? "",
    value: unit?.pk ?? 0,
  }));

  return (
    <AuthorizationChecker permission={UserPermissionChoice.CanCreateStaffReservations} unitPk={unitPk}>
      <TimeZoneNotification />
      <LinkPrevious />
      <H1 $hasNoMargin>{t("myUnits:ReservationSeries.pageTitle")}</H1>
      {reservationUnitOptionList.length > 0 ? (
        <ReservationSeriesForm reservationUnitOptions={reservationUnitOptionList} unitPk={unitPk} />
      ) : (
        <p>{t("myUnits:ReservationSeries.error.notPossibleForThisUnit")}</p>
      )}
    </AuthorizationChecker>
  );
}

export async function getServerSideProps({ query, locale, req }: GetServerSidePropsContext) {
  const unitPk = toNumber(ignoreMaybeArray(query.id)) ?? 0;
  if (unitPk <= 0) {
    return NOT_FOUND_SSR_VALUE;
  }
  const apolloClient = createClient(req);
  const unitData = await apolloClient.query<SeriesReservationUnitQuery, SeriesReservationUnitQueryVariables>({
    query: SeriesReservationUnitDocument,
    variables: { id: createNodeId("UnitNode", unitPk) },
  });
  const reservationUnitList = unitData.data.unit?.reservationUnits ?? [];
  return {
    props: {
      unitPk,
      reservationUnits: reservationUnitList,
      ...(await serverSideTranslations(locale ?? "fi")),
    },
  };
}

export const SERIES_RESERVATION_UNIT_QUERY = gql`
  query SeriesReservationUnit($id: ID!) {
    unit(id: $id) {
      id
      nameFi
      pk
      reservationUnits {
        id
        pk
        nameFi
        reservationStartInterval
        bufferTimeBefore
        bufferTimeAfter
      }
    }
  }
`;
