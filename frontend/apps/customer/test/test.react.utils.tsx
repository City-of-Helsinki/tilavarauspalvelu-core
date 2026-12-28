import React from "react";
import { MockedProvider } from "@apollo/client/testing";
import { CreateGraphQLMocksReturn } from "./test.gql.utils";

export function MockedGraphQLProvider({
  mocks,
  children,
}: Readonly<{
  mocks: CreateGraphQLMocksReturn;
  children: React.ReactNode;
}>) {
  return (
    <MockedProvider
      mocks={mocks}
      // Bypass the cache, because an InMemoryCache alone is not enough.
      // A fetchPolicy that a query sets overrides these defaults.
      defaultOptions={{
        watchQuery: { fetchPolicy: "no-cache" },
        query: { fetchPolicy: "no-cache" },
        mutate: { fetchPolicy: "no-cache" },
      }}
    >
      {children}
    </MockedProvider>
  );
}
