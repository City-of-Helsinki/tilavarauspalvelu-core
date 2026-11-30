import React, { useState } from "react";
import type { FC } from "react";
import { ApolloProvider } from "@apollo/client";
import { appWithTranslation } from "next-i18next/pages";
import App from "next/app";
import type { AppContext, AppInitialProps, AppProps } from "next/app";
import type { Router } from "next/router";
import { ErrorTrigger, triggerServerError } from "@ui/components/ErrorTrigger";
import { FeatureFlagProvider } from "@ui/components/FeatureFlagProvider";
import { logGraphQLError, logGraphQLQuery, transformQueryError } from "@ui/modules/apollo/helpers";
import "ui/src/styles/global.scss";
import { initialiseLogWrite } from "@ui/modules/browserHelpers";
import {
  ActiveFeatureFlagsDocument,
  BannerNotificationTarget,
  CurrentUserDocument,
  HandlingDataDocument,
  ShowNotificationsListDocument,
} from "@gql/gql-types";
import type {
  ActiveFeatureFlagsQuery,
  ActiveFeatureFlagsQueryVariables,
  CurrentUserQuery,
  CurrentUserQueryVariables,
  HandlingDataQuery,
  HandlingDataQueryVariables,
  ShowNotificationsListQuery,
  ShowNotificationsListQueryVariables,
} from "@gql/gql-types";
import { Layout } from "@/components/Layout";
import { PageWrapper } from "@/components/PageWrapper";
import { EnvContextProvider } from "@/context/EnvContext";
import { ModalContextProvider } from "@/context/ModalContext";
import { getHandlingDataVariables } from "@/hooks/useHandling";
import { createClient } from "@/modules/apolloClient";
import { getCommonServerSideProps } from "@/modules/serverUtils";
import "../styles/global.scss";
import type { StaffEnvConfig } from "@/modules/serverUtils";

function MyApp<T>(props: AppProps<T> & AppOwnProps & ErrorPageProps): React.ReactElement {
  const { Component, pageProps, currentUser, handlingData, notificationsData, activeFeatureFlagList, envConfig } =
    props;
  const { isConsoleLoggingEnabled, version } = envConfig;

  if (isConsoleLoggingEnabled) {
    initialiseLogWrite();
  }

  // Keep one client, otherwise every render drops the cache and fetches all active queries again
  const [apolloClient] = useState(() => createClient());

  // Manual rehydration of currentUser (otherwise we have flashes of unauthenticated state)
  // DO NOT use useEffect / async here
  // React rendering loop
  // -> render the component without currentUser
  // -> run useEffect
  // -> redraw component with currentUser
  if (currentUser !== undefined) {
    apolloClient.writeQuery({
      query: CurrentUserDocument,
      data: {
        currentUser,
      },
    });
  }
  if (handlingData) {
    apolloClient.writeQuery({
      query: HandlingDataDocument,
      data: handlingData,
      variables: props.handlingVariables,
    });
  }
  if (notificationsData) {
    apolloClient.writeQuery({
      query: ShowNotificationsListDocument,
      data: notificationsData,
      variables: {
        target: BannerNotificationTarget.Staff,
      },
    });
  }

  return (
    <ApolloProvider client={apolloClient}>
      <EnvContextProvider env={envConfig}>
        <FeatureFlagProvider activeFeatureFlagList={activeFeatureFlagList}>
          <ModalContextProvider>
            <Layout version={version}>
              <PageWrapper>
                <Component {...pageProps} />
              </PageWrapper>
              <ErrorTrigger enabled={envConfig.isErrorTriggerEnabled} isErrorPage={props.err != null} />
            </Layout>
          </ModalContextProvider>
        </FeatureFlagProvider>
      </EnvContextProvider>
    </ApolloProvider>
  );
}

function formatUrlPath(router: Router): string {
  return `${router.basePath}${router.pathname}`;
}

/// Next sets err when it renders the error page after a browser error. AppProps does not type it.
type ErrorPageProps = {
  err?: Error;
};

type AppOwnProps = {
  // undefined when getInitialProps runs in the browser, so the cached user is kept
  currentUser: CurrentUserQuery["currentUser"] | undefined;
  handlingData: HandlingDataQuery | null;
  handlingVariables: HandlingDataQueryVariables | null;
  notificationsData: ShowNotificationsListQuery | null;
  activeFeatureFlagList: ActiveFeatureFlagsQuery["activeFeatureFlags"];
  envConfig: StaffEnvConfig;
};

// Override the data fetching for the whole app
// this is done because we need currentUser and ACL list on every page
// NOTE this is not recommended but the alternative is to migrate to app router
// it disables automatic static page generation (we don't care) but might disable other optimizations
MyApp.getInitialProps = async (context: AppContext): Promise<AppOwnProps & AppInitialProps> => {
  const ctx = await App.getInitialProps(context);

  // Next.js runs this in the browser on client navigation to a page without getServerSideProps.
  // Server env is empty in the browser, so reuse the env of the first server render.
  // The Apollo cache already has the user and navigation data, so do not query them again.
  if (typeof window !== "undefined") {
    return {
      ...ctx,
      envConfig: window.__NEXT_DATA__.props.envConfig,
      currentUser: undefined,
      handlingData: null,
      handlingVariables: null,
      notificationsData: null,
      activeFeatureFlagList: window.__NEXT_DATA__.props.activeFeatureFlagList,
    };
  }

  const commonProps = await getCommonServerSideProps();
  triggerServerError(commonProps.isErrorTriggerEnabled, context.ctx);

  // The proxy shows 503 when the backend is down, so do not query it
  if (context.router.pathname === "/503") {
    return {
      ...ctx,
      envConfig: commonProps,
      currentUser: null,
      handlingData: null,
      handlingVariables: null,
      notificationsData: null,
      activeFeatureFlagList: [],
    };
  }

  const client = createClient(context.ctx.req);

  try {
    const startTime = performance.now();
    const urlPathString = formatUrlPath(context.router);
    const userPromise = client.query<CurrentUserQuery, CurrentUserQueryVariables>({
      query: CurrentUserDocument,
    });

    // Need to fetch all data required by the Navigation component otherwise it flashes
    const handlingVariables = getHandlingDataVariables();
    const handlingPromise = client.query<HandlingDataQuery, HandlingDataQueryVariables>({
      query: HandlingDataDocument,
      variables: handlingVariables,
    });

    const notificationPromise = client.query<ShowNotificationsListQuery, ShowNotificationsListQueryVariables>({
      query: ShowNotificationsListDocument,
      variables: {
        target: BannerNotificationTarget.Staff,
      },
    });

    const featureFlagPromise = fetchActiveFeatureFlags(client);

    const resolved = await Promise.all([userPromise, handlingPromise, notificationPromise, featureFlagPromise]);
    logGraphQLQuery(performance.now() - startTime, urlPathString, [
      CurrentUserDocument,
      HandlingDataDocument,
      ShowNotificationsListDocument,
      ActiveFeatureFlagsDocument,
    ]);

    const { data: currentUserData } = resolved[0];
    const { data: handlingData } = resolved[1];
    const { data: notificationsData } = resolved[2];
    const activeFeatureFlagList = resolved[3];

    return {
      ...ctx,
      envConfig: commonProps,
      currentUser: currentUserData.currentUser,
      handlingData,
      handlingVariables,
      notificationsData: notificationsData,
      activeFeatureFlagList,
    };
  } catch (err) {
    const error = transformQueryError(err);
    logGraphQLError(error);
  }

  return {
    ...ctx,
    envConfig: commonProps,
    currentUser: null,
    handlingData: null,
    notificationsData: null,
    handlingVariables: null,
    activeFeatureFlagList: [],
  };
};

/// A failed flags query must not hide the user and the navigation data, so it catches its own error
async function fetchActiveFeatureFlags(
  client: ReturnType<typeof createClient>
): Promise<ActiveFeatureFlagsQuery["activeFeatureFlags"]> {
  try {
    const { data } = await client.query<ActiveFeatureFlagsQuery, ActiveFeatureFlagsQueryVariables>({
      query: ActiveFeatureFlagsDocument,
    });
    return data.activeFeatureFlags;
  } catch (err) {
    logGraphQLError(transformQueryError(err));
    return [];
  }
}

// NOTE inferred type problem so casting to FC
export default appWithTranslation(MyApp) as FC;
