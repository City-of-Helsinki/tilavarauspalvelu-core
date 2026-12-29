import React from "react";
import type { GetServerSidePropsContext } from "next";
import { gql } from "@apollo/client";
import { useTranslation } from "next-i18next/pages";
import { serverSideTranslations } from "next-i18next/pages/serverSideTranslations";
import { NOT_FOUND_SSR_VALUE } from "@ui/modules/const";
import { getLocalizationLang, getTranslation, ignoreMaybeArray, toNumber } from "@ui/modules/helpers";
import { H1 } from "ui/src/styled";
import { ApplicationSectionViewDocument, ApplicationStatusChoice } from "@gql/gql-types";
import type { ApplicationSectionViewQuery, ApplicationSectionViewQueryVariables } from "@gql/gql-types";
import { AllReservations } from "@/components/application/ApprovedReservations";
import { Breadcrumb } from "@/components/Breadcrumb";
import { createApolloClient } from "@/modules/apolloClient";
import { applicationsPrefix, getApplicationPath } from "@/modules/urls";

function ViewAll({ applicationSection }: ViewAllProps): React.ReactElement {
  const { t, i18n } = useTranslation();
  const headingPrefix = t("application:view.allReservations");
  const heading = `${applicationSection.name} - ${headingPrefix}`;
  const { application } = applicationSection;
  const { applicationRound } = application;
  const lang = getLocalizationLang(i18n.language);
  const route = [
    {
      slug: applicationsPrefix,
      title: t("breadcrumb:applications"),
    },
    {
      slug: getApplicationPath(application.pk, "view"),
      title: getTranslation(applicationRound, "name", lang),
    },
    {
      title: applicationSection.name,
    },
  ] as const;

  return (
    <>
      <Breadcrumb routes={route} />
      <H1 $hasNoMargin>{heading}</H1>
      <AllReservations applicationSection={applicationSection} application={application} />
    </>
  );
}

type ServerSideProps = Awaited<ReturnType<typeof getServerSideProps>>["props"];
type ViewAllProps = Readonly<Exclude<ServerSideProps, { notFound: boolean }>>;

export const APPLICATION_SECTION_VIEW_QUERY = gql`
  query ApplicationSectionView($pk: Int!, $beginDate: Date = null) {
    applicationSections(pk: [$pk]) {
      edges {
        node {
          ...ApplicationSectionReservation
          application {
            id
            pk
            status
            applicationRound {
              id
              nameEn
              nameFi
              nameSv
            }
          }
        }
      }
    }
  }
`;

export async function getServerSideProps(ctx: GetServerSidePropsContext) {
  const { query, locale } = ctx;
  const apolloClient = createApolloClient(ctx);

  const { section } = query;

  const pk = toNumber(ignoreMaybeArray(section));

  if (pk == null || pk < 1) {
    return NOT_FOUND_SSR_VALUE;
  }

  const { data } = await apolloClient.query<ApplicationSectionViewQuery, ApplicationSectionViewQueryVariables>({
    query: ApplicationSectionViewDocument,
    variables: { pk },
  });

  const applicationSection = data?.applicationSections?.edges[0]?.node;
  if (!applicationSection) {
    return NOT_FOUND_SSR_VALUE;
  }
  const { application } = applicationSection;
  const showReservations = application.status === ApplicationStatusChoice.ResultsSent;
  if (!showReservations) {
    return NOT_FOUND_SSR_VALUE;
  }

  return {
    props: {
      applicationSection,
      ...(await serverSideTranslations(locale ?? "fi")),
    },
  };
}

export default ViewAll;
