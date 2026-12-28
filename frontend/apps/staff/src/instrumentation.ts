import * as Sentry from "@sentry/nextjs";
import { warnIfLocalApiUrlMissing } from "@ui/modules/urlBuilder";

export async function register() {
  if (process.env.NEXT_RUNTIME === "nodejs") {
    // A Sentry tunnel request adds a fixed 12 close listeners to one ServerResponse. This is not a leak.
    // With the default limit of 10, Node.js logs a MaxListenersExceededWarning for each tunnel request.
    // Remove this if the tunnel moves out of Next.js or the listener count goes down.
    const { default: events } = await import("node:events");
    events.defaultMaxListeners = 12;
    await import("../sentry.server.config");
    warnIfLocalApiUrlMissing();
  }
}

export const onRequestError = Sentry.captureRequestError;
