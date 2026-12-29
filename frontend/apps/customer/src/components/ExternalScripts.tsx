import React from "react";
import Script from "next/script";
import { isBrowser } from "@/modules/const";

type ExternalScriptsProps = Readonly<{
  isMatomoEnabled: boolean;
  isHotjarEnabled: boolean;
}>;

export function ExternalScripts({ isMatomoEnabled, isHotjarEnabled }: ExternalScriptsProps): React.ReactElement | null {
  if (!isBrowser) {
    return null;
  }
  if (!isMatomoEnabled && !isHotjarEnabled) {
    return null;
  }

  return (
    <>
      {isMatomoEnabled && <MatomoScript />}
      {isHotjarEnabled && <HotjarScript />}
    </>
  );
}

function MatomoScript(): React.ReactElement {
  return <Script id="matomo" strategy="afterInteractive" src="/scripts/init-matomo.cjs" />;
}

function HotjarScript(): React.ReactElement {
  return (
    <Script
      id="hotjar"
      strategy="afterInteractive"
      /* oxlint-disable-next-line react/no-danger */
      dangerouslySetInnerHTML={{
        __html: `
(function(h,o,t,j,a,r){
  h.hj=h.hj||function(){(h.hj.q=h.hj.q||[]).push(arguments)};
  h._hjSettings={hjid:2913591,hjsv:6};
  a=o.getElementsByTagName('head')[0];
  r=o.createElement('script');r.async=1;
  r.src=t+h._hjSettings.hjid+j+h._hjSettings.hjsv;
  a.appendChild(r);
})(window,document,'https://static.hotjar.com/c/hotjar-','.js?sv=');
          `,
      }}
    />
  );
}
