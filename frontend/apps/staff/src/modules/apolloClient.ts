import type { IncomingMessage } from "node:http";
import { ApolloClient, HttpLink, InMemoryCache, from } from "@apollo/client";
import { loadErrorMessages, loadDevMessages } from "@apollo/client/dev";
import { relayStylePagination } from "@apollo/client/utilities";
// eslint-disable-next-line @typescript-eslint/ban-ts-comment
// @ts-ignore -- types require nodenext which breaks bundler option that breaks the build
import createUploadLink from "apollo-upload-client/createUploadLink.mjs";
import type { ApolloLink, NormalizedCacheObject } from "@apollo/client";
import { enchancedFetch, errorLink } from "@ui/modules/apollo/helpers";
import { keepLoadedPages, keyArgsWithoutPaging } from "@ui/modules/apollo/pagination";
import { createSentryContextLink } from "@ui/modules/apollo/sentryLink";
import { buildGraphQLUrl, getBrowserApiBaseUrl } from "@ui/modules/urlBuilder";
import { env } from "@/env.mjs";

if (process.env.NODE_ENV === "development") {
  loadDevMessages();
  loadErrorMessages();
}

/// The server connects to the backend with TILAVARAUS_API_URL. The browser uses getBrowserApiBaseUrl.
export function createClient(request?: IncomingMessage): ApolloClient<NormalizedCacheObject> {
  const isServer = typeof window === "undefined";
  const uri = buildGraphQLUrl(isServer ? (env.TILAVARAUS_API_URL ?? "") : getBrowserApiBaseUrl());
  const uploadLinkOptions = {
    uri,
    credentials: "include",
    fetch: enchancedFetch(request),
  };

  const uploadLink: ApolloLink = createUploadLink(uploadLinkOptions);
  const sentryLink = createSentryContextLink();
  const httpLink = new HttpLink({
    uri,
    credentials: "include",
    fetch: enchancedFetch(request),
  });

  return new ApolloClient({
    ssrMode: isServer,
    link: from([sentryLink, errorLink, isServer ? httpLink : uploadLink]),
    defaultOptions: {
      query: {
        fetchPolicy: isServer ? "no-cache" : "cache-first",
      },
      // The client lives for the whole session, so fetch on mount to not show old data from an earlier page
      watchQuery: {
        fetchPolicy: "cache-and-network",
      },
    },
    cache: new InMemoryCache({
      typePolicies: {
        Query: {
          fields: {
            reservationUnits: keepLoadedPages(relayStylePagination(keyArgsWithoutPaging)),
            units: keepLoadedPages(relayStylePagination(keyArgsWithoutPaging)),
            reservations: keepLoadedPages(relayStylePagination(keyArgsWithoutPaging)),
            applications: keepLoadedPages(relayStylePagination(keyArgsWithoutPaging)),
            // The allocation page polls this field to see the allocations of other staff users, so refetch all pages
            applicationSections: relayStylePagination(keyArgsWithoutPaging),
            allocatedTimeSlots: keepLoadedPages(relayStylePagination(keyArgsWithoutPaging)),
            bannerNotifications: keepLoadedPages(relayStylePagination(keyArgsWithoutPaging)),
            rejectedOccurrences: keepLoadedPages(relayStylePagination(keyArgsWithoutPaging)),
          },
        },
      },
    }),
  });
}
