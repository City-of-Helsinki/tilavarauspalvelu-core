import React, { useEffect } from "react";
import { gql } from "@apollo/client";
import { useTranslation } from "next-i18next/pages";
import { errorToast } from "ui/src/components/toast";
import { filterEmptyArray, filterNonNullable } from "ui/src/modules/helpers";
import { CenterSpinner } from "ui/src/styled";
import { ApplicationOrderingChoices, useApplicationsQuery } from "@gql/gql-types";
import { More } from "@/components/More";
import { useGetFilterSearchParams } from "@/hooks";
import { useSort } from "@/hooks/useSort";
import { LIST_PAGE_SIZE } from "@/modules/const";
import { ApplicationsTable, SORT_KEYS } from "./ApplicationsTable";

type ApplicationDataLoaderProps = Readonly<{
  applicationRoundPk: number;
}>;

export function ApplicationDataLoader({ applicationRoundPk }: ApplicationDataLoaderProps): React.ReactElement {
  const { t } = useTranslation();
  const [orderBy, handleSortChanged] = useSort(SORT_KEYS);

  const { textFilter, unitFilter, unitGroupFilter, applicationStatusFilter, applicantTypeFilter } =
    useGetFilterSearchParams();

  const { fetchMore, previousData, loading, data, error } = useApplicationsQuery({
    skip: !applicationRoundPk,
    variables: {
      first: LIST_PAGE_SIZE,
      applicationRound: applicationRoundPk,
      orderBy: filterEmptyArray(transformOrderBy(orderBy)),
      textSearch: textFilter,
      unit: unitFilter,
      unitGroup: unitGroupFilter,
      status: applicationStatusFilter ?? [],
      applicantType: applicantTypeFilter,
    },
    fetchPolicy: "cache-and-network",
    nextFetchPolicy: "cache-first",
  });

  useEffect(() => {
    if (error == null) return;
    errorToast({ text: t("errors:errorFetchingData") });
  }, [error, t]);

  const dataToUse = data ?? previousData;
  if (loading && !dataToUse) {
    return <CenterSpinner />;
  }

  const applicationList = filterNonNullable(dataToUse?.applications?.edges?.map((edge) => edge?.node));
  const totalCount = dataToUse?.applications?.totalCount ?? 0;

  return (
    <>
      <span>
        <b>
          {totalCount} {t("applicationRound:applicationCount")}
        </b>
      </span>
      <ApplicationsTable
        isLoading={loading}
        applications={applicationList}
        sort={orderBy}
        sortChanged={handleSortChanged}
      />
      <More
        totalCount={totalCount}
        count={applicationList.length}
        pageInfo={dataToUse?.applications?.pageInfo}
        fetchMore={(after) => fetchMore({ variables: { after } })}
      />
    </>
  );
}

function transformOrderBy(orderBy: string | null): ApplicationOrderingChoices[] {
  if (orderBy == null) {
    return [];
  }
  const description = orderBy.startsWith("-");
  const rest = description ? orderBy.slice(1) : orderBy;
  switch (rest) {
    case "applicantType":
      return description
        ? [ApplicationOrderingChoices.ApplicantTypeDesc]
        : [ApplicationOrderingChoices.ApplicantTypeAsc];
    case "applicant":
      return description ? [ApplicationOrderingChoices.ApplicantDesc] : [ApplicationOrderingChoices.ApplicantAsc];
    case "pk":
      return description ? [ApplicationOrderingChoices.PkDesc] : [ApplicationOrderingChoices.PkAsc];
    case "preferredUnitNameFi":
      return description
        ? [ApplicationOrderingChoices.PreferredUnitNameFiDesc]
        : [ApplicationOrderingChoices.PreferredUnitNameFiAsc];
    case "application_status":
      return description ? [ApplicationOrderingChoices.StatusDesc] : [ApplicationOrderingChoices.StatusAsc];
    default:
      return [];
  }
}

export const APPLICATIONS_QUERY = gql`
  query Applications(
    $applicationRound: Int!
    $unit: [Int]
    $unitGroup: [Int]
    $applicantType: [ReserveeType]
    $status: [ApplicationStatusChoice]!
    $textSearch: String
    $orderBy: [ApplicationOrderingChoices]
    $first: Int
    $after: String
  ) {
    applications(
      applicationRound: $applicationRound
      unit: $unit
      unitGroup: $unitGroup
      applicantType: $applicantType
      status: $status
      textSearch: $textSearch
      orderBy: $orderBy
      first: $first
      after: $after
    ) {
      edges {
        node {
          ...ApplicationsTableElement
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
