import React, { useEffect } from "react";
import { useRouter } from "next/router";

const trackPageView = () => {
  if (typeof window === "undefined") {
    return;
  }
  try {
    window._paq = window._paq || [];
    window._paq.push(["trackPageView"]);
  } catch {
    // ignore
  }
};

type TrackingWrapperProps = Readonly<{
  children: React.ReactNode;
  isMatomoEnabled: boolean;
}>;

export function TrackingWrapper({ children, isMatomoEnabled }: TrackingWrapperProps): React.ReactElement {
  const router = useRouter();

  useEffect(() => {
    if (isMatomoEnabled) {
      router.events.on("routeChangeComplete", trackPageView);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // eslint-disable-next-line react/jsx-no-useless-fragment -- return type issues
  return <>{children}</>;
}
