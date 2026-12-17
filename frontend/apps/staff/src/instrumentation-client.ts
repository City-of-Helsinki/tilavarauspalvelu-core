// This file configures the initialization of Sentry on the client.
// The added config here will be used whenever a users loads a page in their browser.
// https://docs.sentry.io/platforms/javascript/guides/nextjs/
import { thirdPartyErrorFilterIntegration } from "@sentry/core";
import * as Sentry from "@sentry/nextjs";
import { captureRouterTransitionStart } from "@sentry/nextjs";
import { beforeSend, beforeSendTransaction, parseSampleRate } from "ui/src";
import { env } from "@/env.mjs";
import { SENTRY_APPLICATION_KEY, getStaffRelease } from "./modules/baseUtils";

if (env.SENTRY_DSN) {
  const release = getStaffRelease();

  Sentry.init({
    beforeSend,
    beforeSendTransaction,
    normalizeDepth: 3,
    // Session replay is forbidden in the City's Sentry organisation. Do not add replayIntegration.
    integrations: [
      Sentry.extraErrorDataIntegration({ depth: 3 }),
      // Adds the operation name to the fetch spans and breadcrumbs of GraphQL requests.
      Sentry.graphqlClientIntegration({ endpoints: [/\/graphql\/?$/] }),
      thirdPartyErrorFilterIntegration({
        filterKeys: [SENTRY_APPLICATION_KEY],
        behaviour: "drop-error-if-exclusively-contains-third-party-frames",
        ignoreSentryInternalFrames: true,
      }),
    ],
    dsn: env.SENTRY_DSN,
    environment: env.SENTRY_ENVIRONMENT,
    release,
    ignoreErrors: [
      "ResizeObserver loop completed with undelivered notifications",
      "ResizeObserver loop limit exceeded",
      // hds-react cookie consent monitor reads the bare `indexedDB` global on a timer. Safari throws this
      // when that global is missing. Match the exact type and value.
      /^ReferenceError: Can't find variable: indexedDB$/,
      // Chrome throws this when the user blocks site storage and the hds-react cookie consent monitor reads
      // `caches`. Our code does not use CacheStorage. Match the exact type and value.
      /^SecurityError: Failed to execute 'keys' on 'CacheStorage': An attempt was made to break through the security policy of the user agent\.$/,
    ],
    tracesSampleRate: parseSampleRate(env.SENTRY_TRACES_SAMPLE_RATE),
    tracePropagationTargets: env.SENTRY_TRACE_PROPAGATION_TARGETS
      ? env.SENTRY_TRACE_PROPAGATION_TARGETS.split(",")
          .map((target) => target.trim())
          .filter(Boolean)
      : [],
    debug: false,
  });
}

export const onRouterTransitionStart = captureRouterTransitionStart;
