import React, { createContext, useContext } from "react";
import { gql } from "@apollo/client";
import type { FeatureFlagName } from "../../gql/gql-types";

const FeatureFlagContext = createContext<ReadonlyArray<FeatureFlagName>>([]);

type FeatureFlagProviderProps = Readonly<{
  activeFeatureFlagList: ReadonlyArray<FeatureFlagName>;
  children: React.ReactNode;
}>;

/// The app fetches the flags once on the server in getInitialProps.
/// A change in the admin shows on the next full page load.
export function FeatureFlagProvider({ activeFeatureFlagList, children }: FeatureFlagProviderProps): React.ReactElement {
  return <FeatureFlagContext.Provider value={activeFeatureFlagList}>{children}</FeatureFlagContext.Provider>;
}

export function useFeatureFlag(name: FeatureFlagName): boolean {
  const activeFeatureFlagList = useContext(FeatureFlagContext);
  return activeFeatureFlagList.includes(name);
}

export const ACTIVE_FEATURE_FLAGS_QUERY = gql`
  query ActiveFeatureFlags {
    activeFeatureFlags
  }
`;
