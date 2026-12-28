import React, { useState } from "react";
import { Button, ButtonVariant, LoadingSpinner } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import type { ApolloQueryResult } from "@apollo/client";
import { Flex } from "ui/src/styled";
import type { PageInfo, Query } from "@gql/gql-types";

type MoreProps = Readonly<{
  count: number;
  totalCount: number;
  pageInfo: Pick<PageInfo, "hasNextPage" | "endCursor"> | undefined;
  fetchMore: (cursor: string) => Promise<ApolloQueryResult<Query>>;
}>;

export function More({ count, totalCount, pageInfo, fetchMore }: MoreProps): React.ReactElement {
  const { t } = useTranslation();
  const [isFetching, setIsFetching] = useState(false);

  const handleClick = async () => {
    const endCursor = pageInfo?.endCursor;
    setIsFetching(true);
    await fetchMore(endCursor ?? "");
    setIsFetching(false);
  };

  return (
    <Flex $direction="row" $justifyContent="center">
      {totalCount > count ? (
        <Flex style={{ textAlign: "center" }}>
          <div>
            {t("translation:paging.numResults", {
              count,
              totalCount,
            })}
          </div>
          <Button
            variant={isFetching ? ButtonVariant.Clear : ButtonVariant.Secondary}
            iconStart={isFetching ? <LoadingSpinner small /> : undefined}
            disabled={isFetching}
            onClick={handleClick}
          >
            {t("common:showMore")}
          </Button>
        </Flex>
      ) : (
        count > 0 && (
          <div>
            {t("translation:paging.allResults", {
              totalCount,
            })}
          </div>
        )
      )}
    </Flex>
  );
}
