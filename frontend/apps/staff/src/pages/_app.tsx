import React, { useState } from "react";
import type { FC } from "react";
import { ApolloProvider } from "@apollo/client";
import { appWithTranslation } from "next-i18next/pages";
import App from "next/app";
import type { AppContext, AppInitialProps, AppProps } from "next/app";
import type { Router } from "next/router";
import { ErrorTrigger, triggerServerError } from "@ui/components/ErrorTrigger";
import { logGraphQLError, logGraphQLQuery, transformQueryError } from "@ui/modules/apollo/helpers";
import "ui/src/styles/global.scss";
import { initialiseLogWrite } from "@ui/modules/browserHelpers";
import {
  BannerNotificationTarget,
  CurrentUserDocument,
  HandlingDataDocument,
  ShowNotificationsListDocument,
} from "@gql/gql-types";
import type {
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

function MyApp<T>(props: Readonly<AppProps<T> & AppOwnProps & ErrorPageProps>): React.ReactElement {
  const { Component, pageProps, currentUser, handlingData, notificationsData, envConfig } = props;
  const { isConsoleLoggingEnabled, version } = envConfig;

  if (isConsoleLoggingEnabled) {
    initialiseLogWrite();
  }

  // Keep one client, otherwise every render drops the cache and fetches all active queries again
  const [apolloClient] = useState(() => createClient());

  // Write currentUser to the cache during the render, so the page does not flash an unauthenticated state.
  // Do not use useEffect here, because it runs after the first render.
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
        <ModalContextProvider>
          <Layout version={version}>
            <PageWrapper>
              <Component {...pageProps} />
            </PageWrapper>
            <ErrorTrigger isEnabled={envConfig.isErrorTriggerEnabled} isErrorPage={props.err != null} />
          </Layout>
        </ModalContextProvider>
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
  envConfig: StaffEnvConfig;
};

// Every page needs currentUser and the permission list, so fetch them for the whole app.
// This turns off automatic static page generation.
MyApp.getInitialProps = async (context: AppContext): Promise<AppOwnProps & AppInitialProps> => {
  const initialProps = await App.getInitialProps(context);

  // Next.js runs this in the browser on client navigation to a page without getServerSideProps.
  // Server env is empty in the browser, so reuse the env of the first server render.
  // The Apollo cache already has the user and navigation data, so do not query them again.
  if (typeof window !== "undefined") {
    return {
      ...initialProps,
      envConfig: window.__NEXT_DATA__.props.envConfig,
      currentUser: undefined,
      handlingData: null,
      handlingVariables: null,
      notificationsData: null,
    };
  }

  const commonProps = await getCommonServerSideProps();
  triggerServerError({ enabled: commonProps.isErrorTriggerEnabled, ctx: context.ctx });

  // The proxy shows 503 when the backend is down, so do not query it
  if (context.router.pathname === "/503") {
    return {
      ...initialProps,
      envConfig: commonProps,
      currentUser: null,
      handlingData: null,
      handlingVariables: null,
      notificationsData: null,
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

    const resolved = await Promise.all([userPromise, handlingPromise, notificationPromise]);
    logGraphQLQuery(performance.now() - startTime, urlPathString, [
      CurrentUserDocument,
      HandlingDataDocument,
      ShowNotificationsListDocument,
    ]);

    const { data: currentUserData } = resolved[0];
    const { data: handlingData } = resolved[1];
    const { data: notificationsData } = resolved[2];

    return {
      ...initialProps,
      envConfig: commonProps,
      currentUser: currentUserData.currentUser,
      handlingData,
      handlingVariables,
      notificationsData: notificationsData,
    };
  } catch (err) {
    const error = transformQueryError(err);
    logGraphQLError(error);
  }

  return {
    ...initialProps,
    envConfig: commonProps,
    currentUser: null,
    handlingData: null,
    notificationsData: null,
    handlingVariables: null,
  };
};

// The inferred type is wrong, so cast to FC.
export default appWithTranslation(MyApp) as FC;
