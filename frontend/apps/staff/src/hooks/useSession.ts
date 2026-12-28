import { useEffect } from "react";
import { isWindowVisible } from "@ui/modules/browserHelpers";
import { useCurrentUserQuery } from "@gql/gql-types";
import { CURRENT_USER_POLL_INTERVAL_MS } from "@/modules/const";

// The SSR writes the current user to the cache, so refetch only on an interval.
// Poll by hand, because Next.js runs all hooks again when a query param changes.
export function useSession() {
  const { data, error, refetch } = useCurrentUserQuery({
    // SSR query is written to cache
    fetchPolicy: "cache-only",
    // Disable updates on hook remounts
    nextFetchPolicy: "standby",
  });

  useEffect(() => {
    if (CURRENT_USER_POLL_INTERVAL_MS > 0) {
      const id = setInterval(() => {
        if (isWindowVisible()) {
          void refetch();
        }
      }, CURRENT_USER_POLL_INTERVAL_MS);
      return () => clearTimeout(id);
    }
  }, [refetch]);

  const user = data?.currentUser ?? null;

  return { isAuthenticated: user != null, user, error };
}
