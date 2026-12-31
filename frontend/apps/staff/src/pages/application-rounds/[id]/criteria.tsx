import React, { useEffect } from "react";
import type { GetServerSidePropsContext } from "next";
import { gql } from "@apollo/client";
import { useTranslation } from "next-i18next/pages";
import { serverSideTranslations } from "next-i18next/pages/serverSideTranslations";
import styled from "styled-components";
import { errorToast } from "ui/src/components/toast";
import { breakpoints } from "ui/src/modules/const";
import { formatDate, parseValidDateObject, parseApiDate } from "ui/src/modules/date-utils";
import { createNodeId, filterNonNullable, ignoreMaybeArray, toNumber } from "ui/src/modules/helpers";
import { H1, H3, SemiBold, Strong, CenterSpinner, Flex, TitleSection } from "ui/src/styled";
import { useApplicationRoundCriteriaQuery, UserPermissionChoice } from "@gql/gql-types";
import { Accordion as AccordionBase } from "@/components/Accordion";
import { AuthorizationChecker } from "@/components/AuthorizationChecker";
import { NOT_FOUND_SSR_VALUE } from "@/modules/const";
import { TimeframeStatus } from "@lib/application-rounds";

const Accordion = styled(AccordionBase)`
  && > div > h2 {
    --header-padding: 0;
  }
`;

const ReservationUnits = styled.div`
  display: grid;
  grid-template-columns: 1fr;
  font-size: var(--fontsize-heading-xs);

  @media (min-width: ${breakpoints.m}) {
    grid-template-columns: 1fr 1fr;
    gap: var(--spacing-l);
  }
`;

const ReservationUnit = styled.div`
  margin-bottom: var(--spacing-3-xl);

  div {
    margin-bottom: var(--spacing-2-xs);
  }
`;

function Criteria({ applicationRoundPk }: Readonly<{ applicationRoundPk: number }>): React.ReactElement {
  const { t } = useTranslation();

  const { data, loading, error } = useApplicationRoundCriteriaQuery({
    variables: { id: createNodeId("ApplicationRoundNode", applicationRoundPk) },
    skip: !applicationRoundPk,
  });

  useEffect(() => {
    if (error == null) return;
    errorToast({ text: t("errors:errorFetchingData") });
  }, [error, t]);

  const { applicationRound } = data ?? {};
  const reservationUnitList = filterNonNullable(applicationRound?.reservationUnits);

  if (loading) {
    return <CenterSpinner />;
  }
  if (applicationRound == null) {
    return <div>{t("errors:errorFetchingData")}</div>;
  }

  return (
    <>
      <TitleSection>
        <H1 $hasNoMargin>{applicationRound.nameFi}</H1>
        <Flex $direction="row" $justifyContent="space-between" $wrap="wrap">
          <TimeframeStatus
            applicationPeriodBeginsAt={applicationRound.applicationPeriodBeginsAt}
            applicationPeriodEndsAt={applicationRound.applicationPeriodEndsAt}
          />
          <span>
            <SemiBold>{applicationRound.reservationUnitCount}</SemiBold>{" "}
            <span>{t("applicationRound:attachedReservationUnits")}</span>
          </span>
        </Flex>
      </TitleSection>
      <Accordion heading={t("applicationRound:searchAndUsageTimeRanges")} isInitiallyOpen>
        <div>
          <H3>{t("applicationRound:applicationPeriodTitle")}</H3>
          <div>
            {t("common:begins")} {formatDate(parseValidDateObject(applicationRound.applicationPeriodBeginsAt))}
          </div>
          <div>
            {t("common:ends")} {formatDate(parseValidDateObject(applicationRound.applicationPeriodEndsAt))}
          </div>
        </div>
        <div>
          <H3>{t("applicationRound:reservationPeriodTitle")}</H3>
          <div>
            {t("common:begins")} {formatDate(parseApiDate(applicationRound.reservationPeriodBeginDate))}
          </div>
          <div>
            {t("common:ends")} {formatDate(parseApiDate(applicationRound.reservationPeriodEndDate))}
          </div>
        </div>
      </Accordion>
      <Accordion heading={t("applicationRound:usedReservationUnits")} isInitiallyOpen>
        <ReservationUnits>
          {reservationUnitList?.map((reservationUnit) => (
            <ReservationUnit key={reservationUnit.pk}>
              <div>
                <Strong>{reservationUnit.unit?.nameFi ?? "-"}</Strong>
              </div>
              <div>{reservationUnit.nameFi}</div>
            </ReservationUnit>
          ))}
        </ReservationUnits>
      </Accordion>
    </>
  );
}

type ServerSideProps = Awaited<ReturnType<typeof getServerSideProps>>["props"];
type ApplicationRoundRoutedProps = Readonly<Exclude<ServerSideProps, { notFound: boolean }>>;
export default function ApplicationRoundRouted(props: ApplicationRoundRoutedProps): React.ReactElement {
  return (
    <AuthorizationChecker permission={UserPermissionChoice.CanManageApplications}>
      <Criteria applicationRoundPk={props.pk} />
    </AuthorizationChecker>
  );
}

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

export const APPLICATION_ROUND_QUERY = gql`
  query ApplicationRoundCriteria($id: ID!) {
    applicationRound(id: $id) {
      id
      pk
      nameFi
      reservationUnitCount
      applicationPeriodBeginsAt
      applicationPeriodEndsAt
      reservationPeriodBeginDate
      reservationPeriodEndDate
      reservationUnits {
        id
        pk
        nameFi
        spaces {
          id
          nameFi
        }
        unit {
          id
          nameFi
        }
      }
    }
  }
`;
