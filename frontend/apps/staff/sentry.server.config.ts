import * as Sentry from "@sentry/nextjs";
import { beforeSend, beforeSendTransaction, parseSampleRate } from "ui/src";
import { NON_PAGE_PATH, PUBLIC_FILE_PATH } from "ui/src/middlewareHelpers";
import { env } from "./src/env.mjs";
import { getStaffRelease } from "./src/modules/baseUtils";

if (env.SENTRY_DSN) {
  const release = getStaffRelease();

  Sentry.init({
    dsn: env.SENTRY_DSN,
    environment: env.SENTRY_ENVIRONMENT,
    release,
    tracesSampleRate: parseSampleRate(env.SENTRY_TRACES_SAMPLE_RATE),
    normalizeDepth: 3,
    integrations: [Sentry.extraErrorDataIntegration({ depth: 3 })],
    beforeSend,
    beforeSendTransaction,
    // Drop the server transactions that only add noise.
    // Their names do not contain the path, so match on the http.target attribute.
    // The SDK already drops the transactions for /_next/static/ files.
    ignoreSpans: [
      // The proxy runs on every request. Its transaction is named "middleware GET" for every path.
      { name: /^middleware /, attributes: { "http.target": NON_PAGE_PATH } },
      // Public files, such as /favicon.svg. Their transaction is named "GET /*".
      { op: "http.server", attributes: { "http.target": PUBLIC_FILE_PATH } },
    ],
    debug: false,
  });
}
