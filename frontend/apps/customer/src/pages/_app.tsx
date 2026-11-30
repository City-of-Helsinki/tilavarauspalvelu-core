import React, { useEffect, useState } from "react";
import type { FC } from "react";
import { ApolloProvider } from "@apollo/client";
import { CookieBanner, CookieConsentContextProvider } from "hds-react";
import { appWithTranslation, useTranslation } from "next-i18next/pages";
import App from "next/app";
import Head from "next/head";
import type { AppContext, AppInitialProps, AppProps } from "next/app";
import { ErrorTrigger, triggerServerError } from "@ui/components/ErrorTrigger";
import { FeatureFlagProvider } from "@ui/components/FeatureFlagProvider";
import { logGraphQLError, transformQueryError } from "@ui/modules/apollo/helpers";
import { initialiseLogWrite } from "@ui/modules/browserHelpers";
import "ui/src/styles/global.scss";
import { getLocalizationLang } from "@ui/modules/helpers";
import { ToastContainer } from "ui/src/components/toast";
import { ActiveFeatureFlagsDocument } from "@gql/gql-types";
import type { ActiveFeatureFlagsQuery, ActiveFeatureFlagsQueryVariables } from "@gql/gql-types";
import { ExternalScripts } from "@/components/ExternalScripts";
import { PageWrapper } from "@/components/PageWrapper";
import { EnvContextProvider } from "@/context/EnvContext";
import { createApolloClient } from "@/modules/apolloClient";
import { ANALYTICS_COOKIE_GROUP_NAME, isBrowser } from "@/modules/const";
import { getCommonServerSideProps } from "@/modules/serverUtils";
import type { CustomerEnvConfig } from "@/modules/serverUtils";
import { TrackingWrapper } from "@/modules/tracking";
import "../styles/global.scss";
import sitesettings from "./sitesettings.json";

/// check if the user has accepted the statistics cookies
/// only client side
/// the HDS version of this hook doesn't work
function hasUserAcceptedStatistics(): boolean {
  if (!isBrowser) {
    return false;
  }
  const cookies = document.cookie.split(";").map((cookie) => cookie.trim());
  const consentCookie = cookies.find((cookie) => cookie.startsWith("varaamo-cookie-consents="));
  if (consentCookie) {
    const val = consentCookie.split("=")[1];
    if (val == null) {
      return false;
    }
    const des = decodeURIComponent(val);
    const parsed = JSON.parse(des);
    if (parsed) {
      return parsed.groups[ANALYTICS_COOKIE_GROUP_NAME] != null;
    }
  }
  return false;
}

// hook wrap so we can recheck the cookie as a side effect
function useHasUserAcceptedStatistics() {
  const [analyticsAccepted, setAnalyticsAccepted] = useState(false);
  useEffect(() => {
    // oxlint-disable-next-line react/set-state-in-effect -- hydration issues unless we add cookie check on SSR
    setAnalyticsAccepted(hasUserAcceptedStatistics());
  }, [setAnalyticsAccepted]);
  return {
    hasUserAcceptedStatistics: analyticsAccepted,
    recheck: () => setAnalyticsAccepted(hasUserAcceptedStatistics()),
  };
}

function MyApp<T>(props: AppProps<T> & AppOwnProps & ErrorPageProps): React.ReactElement {
  const { Component, envConfig, activeFeatureFlagList, pageProps } = props;
  const { isHotjarEnabled, isMatomoEnabled, isConsoleLoggingEnabled } = envConfig;

  if (isConsoleLoggingEnabled) {
    initialiseLogWrite();
  }

  const { i18n } = useTranslation();
  const { hasUserAcceptedStatistics: statisticsAccepted, recheck } = useHasUserAcceptedStatistics();

  // Keep one client, otherwise every render drops the cache and fetches all active queries again
  const [client] = useState(() => createApolloClient());
  const language = getLocalizationLang(i18n.language);

  const enableMatomo = isMatomoEnabled && statisticsAccepted;
  const enableHotjar = isHotjarEnabled && statisticsAccepted;

  return (
    <>
      <Head>
        <title>Tilavarauspalvelu</title>
        <meta name="version" content={envConfig.version} />
      </Head>
      <TrackingWrapper matomoEnabled={enableMatomo}>
        <EnvContextProvider env={envConfig}>
          <FeatureFlagProvider activeFeatureFlagList={activeFeatureFlagList}>
            <ApolloProvider client={client}>
              <PageWrapper profileLink={envConfig.profileLink} feedbackUrl={envConfig.feedbackUrl}>
                <Component {...pageProps} />
                {/* The provider renders nothing on the server, so it wraps only the banner and not the page */}
                <CookieConsentContextProvider
                  siteSettings={sitesettings}
                  options={{
                    language,
                  }}
                  onChange={recheck}
                >
                  <CookieBanner />
                </CookieConsentContextProvider>
                <ErrorTrigger enabled={envConfig.isErrorTriggerEnabled} isErrorPage={props.err != null} />
              </PageWrapper>
              <ToastContainer />
            </ApolloProvider>
          </FeatureFlagProvider>
        </EnvContextProvider>
      </TrackingWrapper>
      <ExternalScripts enableMatomo={enableMatomo} enableHotjar={enableHotjar} />
    </>
  );
}

/// Next sets err when it renders the error page after a browser error. AppProps does not type it.
type ErrorPageProps = {
  err?: Error;
};

type AppOwnProps = {
  envConfig: CustomerEnvConfig;
  activeFeatureFlagList: ActiveFeatureFlagsQuery["activeFeatureFlags"];
};
MyApp.getInitialProps = async (context: AppContext): Promise<AppOwnProps & AppInitialProps> => {
  const ctx = await App.getInitialProps(context);
  // Next.js runs this in the browser on client navigation to a page without getServerSideProps.
  // Server env is empty in the browser, so reuse the env and the flags of the first server render.
  if (isBrowser) {
    return {
      ...ctx,
      envConfig: window.__NEXT_DATA__.props.envConfig,
      activeFeatureFlagList: window.__NEXT_DATA__.props.activeFeatureFlagList,
    };
  }
  const commonProps = getCommonServerSideProps();
  triggerServerError(commonProps.isErrorTriggerEnabled, context.ctx);

  // The proxy shows 503 when the backend is down, so do not query it
  if (context.router.pathname === "/503") {
    return { ...ctx, envConfig: commonProps, activeFeatureFlagList: [] };
  }

  try {
    const client = createApolloClient(context.ctx);
    const { data } = await client.query<ActiveFeatureFlagsQuery, ActiveFeatureFlagsQueryVariables>({
      query: ActiveFeatureFlagsDocument,
    });
    return { ...ctx, envConfig: commonProps, activeFeatureFlagList: data.activeFeatureFlags };
  } catch (err) {
    const error = transformQueryError(err);
    logGraphQLError(error);
  }
  return { ...ctx, envConfig: commonProps, activeFeatureFlagList: [] };
};

// NOTE infered type problem so casting to FC
export default appWithTranslation(MyApp) as FC;
