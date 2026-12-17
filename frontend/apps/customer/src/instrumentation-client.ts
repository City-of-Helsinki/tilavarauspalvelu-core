// This file configures the initialization of Sentry on the client.
// The added config here will be used whenever a users loads a page in their browser.
// https://docs.sentry.io/platforms/javascript/guides/nextjs/
import { thirdPartyErrorFilterIntegration } from "@sentry/core";
import * as Sentry from "@sentry/nextjs";
import { captureRouterTransitionStart } from "@sentry/nextjs";
import { beforeSend, beforeSendTransaction, parseSampleRate } from "ui/src";
import { env } from "@/env.mjs";
import { SENTRY_APPLICATION_KEY, getCustomerRelease } from "@/modules/baseUtils";
import { ROUTE_CHANGE_CANCELLED_MESSAGE } from "@/modules/const";

if (env.SENTRY_DSN) {
  const release = getCustomerRelease();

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
      // iOS Safari throws this after a suspended background tab wakes up. A string would match any message
      // that contains it, so match the exact type and value.
      /^TypeError: Internal error$/,
      // hds-react cookie consent monitor reads the bare `indexedDB` global on a timer. Safari throws this
      // when that global is missing. Match the exact type and value.
      /^ReferenceError: Can't find variable: indexedDB$/,
      // Chrome throws this when the user blocks site storage and the hds-react cookie consent monitor reads
      // `caches`. Our code does not use CacheStorage. Match the exact type and value.
      /^SecurityError: Failed to execute 'keys' on 'CacheStorage': An attempt was made to break through the security policy of the user agent\.$/,
      // Firefox throws this when the disk of the user is full and a write to browser storage fails.
      // Our code does not write to browser storage, and the event has no stack. The error has no message,
      // so the Sentry SDK sets the value "No error message". Match the exact type and value.
      /^NS_ERROR_FILE_NO_DEVICE_SPACE: No error message$/,
      // Expected when the user cancels a navigation away from a page with unsaved changes.
      new RegExp(`^Error: ${ROUTE_CHANGE_CANCELLED_MESSAGE}$`),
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
