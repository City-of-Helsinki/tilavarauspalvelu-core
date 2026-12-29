import React from "react";
import { ErrorBoundary } from "react-error-boundary";
import type { GetServerSidePropsContext } from "next";
import { useTranslation } from "next-i18next/pages";
import { serverSideTranslations } from "next-i18next/pages/serverSideTranslations";
import { ButtonLikeLink } from "ui/src/components/ButtonLikeLink";
import { ignoreMaybeArray, toNumber } from "ui/src/modules/helpers";
import { Flex, H1, P } from "ui/src/styled";
import { UserPermissionChoice } from "@gql/gql-types";
import { AuthorizationChecker } from "@/components/AuthorizationChecker";
import { ReservationSeriesView } from "@/components/ReservationSeriesView";
import { useReservationSeries } from "@/hooks";
import { NOT_FOUND_SSR_VALUE } from "@/modules/const";
import { getMyUnitUrl, getReservationUrl } from "@/modules/urls";

function ReservationSeriesDoneInner({ recurringPk }: Readonly<{ recurringPk: number }>) {
  const { t } = useTranslation();

  const { reservations: reservationList, loading } = useReservationSeries(recurringPk);
  const reservationUrl = getReservationUrl(reservationList[0]?.pk);
  const unitPk = reservationList[0]?.reservationUnit.unit.pk;
  const backUrl = getMyUnitUrl(unitPk);

  const title =
    loading || reservationList.length > 0
      ? t(`myUnits:ReservationSeries.Confirmation.title`)
      : t("myUnits:ReservationSeries.Confirmation.allFailedTitle");
  return (
    <>
      <H1 $marginTop="l" $marginBottom="none">
        {title}
      </H1>
      <P $hasNoMargin>{t(`myUnits:ReservationSeries.Confirmation.successInfo`)}</P>
      <ReservationSeriesView reservationSeriesPk={recurringPk} />
      <Flex $direction="row" $justifyContent="flex-end" $wrap="wrap">
        <ButtonLikeLink href={backUrl}>{t(`myUnits:ReservationSeries.Confirmation.buttonToUnit`)}</ButtonLikeLink>
        <ButtonLikeLink disabled={reservationUrl === ""} href={reservationUrl}>
          {t(`myUnits:ReservationSeries.Confirmation.buttonToReservation`)}
        </ButtonLikeLink>
      </Flex>
    </>
  );
}

function ErrorComponent() {
  const { t } = useTranslation();
  return <div>{t("errors:errorReservationSeriesDoneDisplay")}</div>;
}

type ServerSideProps = Awaited<ReturnType<typeof getServerSideProps>>["props"];
type PageProps = Readonly<Exclude<ServerSideProps, { notFound: boolean }>>;
export default function Page({ pk, unitPk }: PageProps) {
  return (
    <AuthorizationChecker permission={UserPermissionChoice.CanCreateStaffReservations} unitPk={unitPk}>
      <ErrorBoundary FallbackComponent={ErrorComponent}>
        <ReservationSeriesDoneInner recurringPk={pk} />
      </ErrorBoundary>
    </AuthorizationChecker>
  );
}

export async function getServerSideProps({ query, locale }: GetServerSidePropsContext) {
  const pk = toNumber(ignoreMaybeArray(query.pk)) ?? 0;
  const unitPk = toNumber(ignoreMaybeArray(query.id)) ?? 0;
  if (pk <= 0 || unitPk <= 0) {
    return NOT_FOUND_SSR_VALUE;
  }
  return {
    props: {
      pk,
      unitPk,
      ...(await serverSideTranslations(locale ?? "fi")),
    },
  };
}
