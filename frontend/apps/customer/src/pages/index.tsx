import React from "react";
import type { GetServerSidePropsContext } from "next";
import { gql } from "@apollo/client";
import { useTranslation } from "next-i18next/pages";
import { serverSideTranslations } from "next-i18next/pages/serverSideTranslations";
import { filterNonNullable } from "@ui/modules/helpers";
import { IntendedUseOrderingChoices, UnitOrderingChoices, FrontPageDocument } from "@gql/gql-types";
import type { FrontPageQuery, FrontPageQueryVariables } from "@gql/gql-types";
import { Head, IntendedUses, SearchGuides, Units } from "@/lib/index";
import { createApolloClient } from "@/modules/apolloClient";

function Home({ intendedUses: intendedUseList, units: unitList }: HomeProps): React.ReactElement {
  const { t } = useTranslation();

  return (
    <>
      <Head heading={t("home:head.heading")} text={t("home:head.text")} />
      <IntendedUses intendedUses={intendedUseList} />
      <Units units={unitList} />
      <SearchGuides />
    </>
  );
}

type HomeProps = Readonly<Awaited<ReturnType<typeof getServerSideProps>>["props"]>;

export async function getServerSideProps(ctx: GetServerSidePropsContext) {
  const { locale } = ctx;
  const apolloClient = createApolloClient(ctx);

  const { data } = await apolloClient.query<FrontPageQuery, FrontPageQueryVariables>({
    query: FrontPageDocument,
    variables: {
      orderBy: [IntendedUseOrderingChoices.RankAsc],
      orderUnitsBy: [UnitOrderingChoices.RankAsc],
    },
  });
  const intendedUseList = filterNonNullable(data?.intendedUses?.edges.map((edge) => edge?.node));
  const unitList = filterNonNullable(data?.units?.edges.map((edge) => edge?.node));

  return {
    props: {
      intendedUses: intendedUseList,
      units: unitList,
      ...(await serverSideTranslations(locale ?? "fi")),
    },
  };
}

export default Home;

export const FRONT_PAGE_QUERY = gql`
  query FrontPage($orderBy: [IntendedUseOrderingChoices], $orderUnitsBy: [UnitOrderingChoices]) {
    intendedUses(orderBy: $orderBy) {
      edges {
        node {
          ...IntendedUseCard
        }
      }
    }
    units(publishedReservationUnits: true, orderBy: $orderUnitsBy) {
      edges {
        node {
          ...UnitListFields
        }
      }
    }
  }
`;
