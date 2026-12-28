import type { FieldPolicy, Reference, StoreObject } from "@apollo/client";

const PAGING_ARGS = new Set(["first", "last", "after", "before"]);

/* Cache key for relayStylePagination. Store a separate list for each set of filters and ordering.
 * The default keyArgs of relayStylePagination is false, so all queries on a field share one list.
 * Then a query with other filters returns the list of the previous query from the cache.
 */
export function keyArgsWithoutPaging(args: Record<string, unknown> | null): string[] | false {
  const keyList = Object.keys(args ?? {}).filter((key) => !PAGING_ARGS.has(key));
  return keyList.length > 0 ? keyList : false;
}

type Connection = {
  edges?: ReadonlyArray<StoreObject | Reference>;
  pageInfo?: { endCursor?: string | null; hasNextPage?: boolean };
};

/* Keep the pages that fetchMore loaded when a list fetches its first page again, for example on mount.
 * relayStylePagination replaces all edges with the first page, so after navigating back only the first page shows.
 * The cached pages stay only if the new first page has the same nodes in the same order and hasNextPage is true.
 * Do not use it for a polled list, because the later pages are not fetched again.
 */
export function keepLoadedPages(policy: FieldPolicy): FieldPolicy {
  return {
    ...policy,
    merge(existing: Connection | undefined, incoming: Connection | undefined, options) {
      const merged: Connection | undefined =
        typeof policy.merge === "function" ? policy.merge(existing, incoming, options) : incoming;
      const { args, readField } = options;
      const isFirstPage = args?.after == null && args?.before == null;
      const existingEdgeList = existing?.edges ?? [];
      const incomingEdgeList = incoming?.edges ?? [];
      if (!isFirstPage || merged == null || incomingEdgeList.length === 0) {
        return merged;
      }
      if (existingEdgeList.length <= incomingEdgeList.length || merged.pageInfo?.hasNextPage !== true) {
        return merged;
      }
      const isSameFirstPage = incomingEdgeList.every((edge, i) => {
        const node = readField<Reference>("node", edge);
        const existingNode = readField<Reference>("node", existingEdgeList[i]);
        return node != null && existingNode != null && node.__ref === existingNode.__ref;
      });
      if (!isSameFirstPage) {
        return merged;
      }
      return {
        ...merged,
        edges: [...(merged.edges ?? []), ...existingEdgeList.slice(incomingEdgeList.length)],
        pageInfo: {
          ...merged.pageInfo,
          endCursor: existing?.pageInfo?.endCursor,
          hasNextPage: existing?.pageInfo?.hasNextPage,
        },
      };
    },
  };
}
