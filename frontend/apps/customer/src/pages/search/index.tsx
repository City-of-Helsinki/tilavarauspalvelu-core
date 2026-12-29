import React, { useEffect, useRef } from "react";
import { useMedia } from "react-use";
import type { GetServerSidePropsContext } from "next";
import { gql } from "@apollo/client";
import { Notification, NotificationSize } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import { serverSideTranslations } from "next-i18next/pages/serverSideTranslations";
import { useSearchParams } from "next/navigation";
import { breakpoints } from "ui/src/modules/const";
import { filterNonNullable } from "ui/src/modules/helpers";
import { Flex, H1 } from "ui/src/styled";
import { ReservationKind } from "@gql/gql-types";
import { Breadcrumb } from "@/components/Breadcrumb";
import { ListWithPagination } from "@/components/ListWithPagination";
import { SortingComponent } from "@/components/SortingComponent";
import { useSearchQuery } from "@/hooks/useSearchQuery";
import { SingleSearchCard, SingleSearchForm } from "@/lib/search";
import { createApolloClient } from "@/modules/apolloClient";
import { getSearchOptions, processVariables } from "@/modules/search";

export async function getServerSideProps(ctx: GetServerSidePropsContext) {
  const { locale } = ctx;
  const apolloClient = createApolloClient(ctx);
  const options = await getSearchOptions(apolloClient, "direct", locale ?? "");

  return {
    props: {
      ...(await serverSideTranslations(locale ?? "fi")),
      options,
    },
  };
}

type SearchSingleProps = Readonly<Awaited<ReturnType<typeof getServerSideProps>>["props"]>;

function SearchSingle({ options }: SearchSingleProps): React.ReactElement {
  const { t, i18n } = useTranslation();

  const searchValues = useSearchParams();

  const vars = processVariables({
    values: searchValues,
    language: i18n.language,
    kind: ReservationKind.Direct,
  });
  const query = useSearchQuery(vars);
  const { data, isLoading, error, fetchMore, previousData } = query;

  const currentData = data ?? previousData;
  const reservationUnitList = filterNonNullable(currentData?.reservationUnits?.edges?.map((e) => e?.node));
  const pageInfo = currentData?.reservationUnits?.pageInfo;

  const content = useRef<HTMLElement>(null);

  // scroll on mobile if the search options were selected on the front page already -> we search on landing here
  const isMobile = useMedia(`(max-width: ${breakpoints.m})`, false);
  useEffect(() => {
    if (
      window.location.hash === "#content" &&
      isMobile &&
      currentData?.reservationUnits != null &&
      content?.current?.offsetTop != null
    ) {
      window.scroll({
        top: content.current.offsetTop,
        left: 0,
        behavior: "smooth",
      });
    }
  }, [currentData?.reservationUnits, isMobile]);

  const routeList = [
    {
      title: t("breadcrumb:searchSingle"),
    },
  ] as const;

  return (
    <>
      <Breadcrumb routes={routeList} />
      <H1 $hasNoMargin>{t("search:single.heading")}</H1>
      <SingleSearchForm options={options} isLoading={isLoading} />
      {error ? (
        <Notification size={NotificationSize.Small} type="alert">
          {t("errors:search")}
        </Notification>
      ) : null}
      <Flex as="section" ref={content}>
        <ListWithPagination
          items={filterNonNullable(reservationUnitList).map((ru) => (
            <SingleSearchCard reservationUnit={ru} key={ru.pk} />
          ))}
          isLoading={isLoading}
          pageInfo={pageInfo}
          hasMoreData={query.hasMoreData}
          fetchMore={(cursor) => fetchMore(cursor)}
          sortingComponent={<SortingComponent />}
        />
      </Flex>
    </>
  );
}

export default SearchSingle;

export const SEARCH_RESERVATION_UNITS = gql`
  query SearchReservationUnits(
    $textSearch: String
    $pk: [Int]
    $applicationRound: [Int]
    $personsAllowed: Int
    $unit: [Int]
    $reservationUnitType: [Int]
    $intendedUses: [Int]
    $equipments: [Int]
    $accessType: [AccessType]
    $accessTypeBeginDate: Date
    $accessTypeEndDate: Date
    $reservableDateStart: Date
    $reservableDateEnd: Date
    $reservableTimeStart: Time
    $reservableTimeEnd: Time
    $reservableMinimumDurationMinutes: Int
    $showOnlyReservable: Boolean
    $first: Int
    $before: String
    $after: String
    $orderBy: [ReservationUnitOrderingChoices]
    $reservationKind: ReservationKind
  ) {
    reservationUnits(
      textSearch: $textSearch
      pk: $pk
      applicationRound: $applicationRound
      personsAllowed: $personsAllowed
      unit: $unit
      reservationUnitType: $reservationUnitType
      intendedUses: $intendedUses
      equipments: $equipments
      accessType: $accessType
      accessTypeBeginDate: $accessTypeBeginDate
      accessTypeEndDate: $accessTypeEndDate
      reservableDateStart: $reservableDateStart
      reservableDateEnd: $reservableDateEnd
      reservableTimeStart: $reservableTimeStart
      reservableTimeEnd: $reservableTimeEnd
      reservableMinimumDurationMinutes: $reservableMinimumDurationMinutes
      showOnlyReservable: $showOnlyReservable
      first: $first
      after: $after
      before: $before
      orderBy: $orderBy
      isDraft: false
      isVisible: true
      reservationKind: $reservationKind
      calculateFirstReservableTime: true
    ) {
      edges {
        node {
          ...SingleSearchCard
        }
      }
      pageInfo {
        endCursor
        hasNextPage
      }
      totalCount
    }
  }
`;
