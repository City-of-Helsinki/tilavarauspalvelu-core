import React from "react";
import { Button, ButtonVariant } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import styled from "styled-components";
import type { ApolloQueryResult } from "@apollo/client";
import { CenterSpinner, Flex } from "ui/src/styled";
import type { PageInfo, SearchReservationUnitsQuery } from "@gql/gql-types";

const HitCountSummary = styled.div`
  font-size: var(--fontsize-body-l);
`;

function Content({
  items: itemList,
  isLoadingMore,
  fetchMore,
  shouldShowMore,
}: Readonly<{
  items: React.ReactElement[];
  isLoadingMore: boolean;
  fetchMore: () => void;
  shouldShowMore: boolean;
}>): React.ReactElement | null {
  const { t } = useTranslation();

  const hitCountSummary = t("searchResultList:paginationSummary", {
    count: itemList.length,
  });

  return (
    <Flex data-testid="list-with-pagination__list--container" $alignItems="center">
      {itemList}
      {isLoadingMore ? (
        <div>
          <CenterSpinner data-testid="loading-spinner__pagination" />
        </div>
      ) : itemList.length > 0 ? (
        <Flex $justifyContent="center">
          <HitCountSummary data-testid="list-with-pagination__pagination--summary">{hitCountSummary}</HitCountSummary>
          {shouldShowMore && (
            <Button
              onClick={fetchMore}
              variant={ButtonVariant.Secondary}
              data-testid="list-with-pagination__button--paginate"
            >
              {t("common:showMore")}
            </Button>
          )}
        </Flex>
      ) : null}
    </Flex>
  );
}

const NoResults = styled.div`
  font-size: var(--fontsize-body-l);
`;

type ListWithPaginationProps = Readonly<{
  items: React.ReactElement[];
  fetchMore: (cursor: string) => Promise<ApolloQueryResult<SearchReservationUnitsQuery>>;
  pageInfo?: Pick<PageInfo, "endCursor">;
  hasMoreData: boolean;
  isLoading: boolean;
  sortingComponent?: React.ReactNode;
}>;

export function ListWithPagination({
  items: itemList,
  fetchMore,
  isLoading,
  hasMoreData,
  pageInfo,
  sortingComponent,
}: ListWithPaginationProps): React.ReactElement {
  const { t } = useTranslation();
  const { endCursor } = pageInfo ?? {};
  const handleFetchMore = async () => {
    if (endCursor == null) {
      return;
    }
    await fetchMore(endCursor);
  };

  const isInProcess = isLoading;
  const showSorting = sortingComponent != null && itemList.length > 0;

  return (
    <>
      <div data-testid="list-with-pagination__hit-count">
        {itemList.length === 0 ? <NoResults>{t("searchResultList:noResults")}</NoResults> : <div />}
      </div>
      {showSorting && sortingComponent}
      <Content items={itemList} fetchMore={handleFetchMore} isLoadingMore={isInProcess} shouldShowMore={hasMoreData} />
    </>
  );
}
