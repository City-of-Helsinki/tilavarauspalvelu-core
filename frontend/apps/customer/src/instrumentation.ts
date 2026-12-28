import * as Sentry from "@sentry/nextjs";
import { warnIfLocalApiUrlMissing } from "@ui/modules/urlBuilder";

export async function register() {
  if (process.env.NEXT_RUNTIME === "nodejs") {
    // A Sentry tunnel request adds a fixed 12 close listeners to one ServerResponse (Next.js, httpxy and Sentry).
    // It is not a leak, but the default limit of 10 logs a MaxListenersExceededWarning for each tunnel request.
    const { default: events } = await import("node:events");
    events.defaultMaxListeners = 12;
    await import("../sentry.server.config");
    warnIfLocalApiUrlMissing();
  }
}

export const onRequestError = Sentry.captureRequestError;
