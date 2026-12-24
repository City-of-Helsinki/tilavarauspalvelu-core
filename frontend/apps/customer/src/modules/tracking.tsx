import React, { useEffect } from "react";
import { useRouter } from "next/router";

type TrackingWrapperProps = Readonly<{
  children: React.ReactNode;
  isMatomoEnabled: boolean;
}>;

export function TrackingWrapper({ children, isMatomoEnabled }: TrackingWrapperProps): React.ReactElement {
  const { events } = useRouter();

  useEffect(() => {
    if (!isMatomoEnabled) {
      return;
    }
    // The Matomo guide for single page apps says to set the URL and the referrer before each page view
    let previousUrl = window.location.href;
    const trackPageView = () => {
      const currentUrl = window.location.href;
      window._paq = window._paq || [];
      window._paq.push(["setReferrerUrl", previousUrl]);
      window._paq.push(["setCustomUrl", currentUrl]);
      window._paq.push(["trackPageView"]);
      previousUrl = currentUrl;
    };
    events.on("routeChangeComplete", trackPageView);
    return () => {
      events.off("routeChangeComplete", trackPageView);
    };
  }, [isMatomoEnabled, events]);

  // eslint-disable-next-line react/jsx-no-useless-fragment -- return type issues
  return <>{children}</>;
}
