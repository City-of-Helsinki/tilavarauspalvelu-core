// oxlint-disable max-classes-per-file
import * as Sentry from "@sentry/nextjs";
import { Roarr as log } from "roarr";
import type { GqlQuery } from "@ui/middlewareHelpers";

export class EconnRefusedError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "ECONNREFUSED";

    if (Error.captureStackTrace) {
      Error.captureStackTrace(this, EconnRefusedError);
    }
  }
}

export class GraphQLFetchError extends Error {
  data: unknown;
  operation: GqlQuery;
  constructor(status: number, statusText: string, operation: GqlQuery, data: unknown) {
    super(`GraphQLFetchError ${status} ${statusText}`);

    this.name = "GraphQLFetchError ";
    this.data = data;
    this.operation = operation;

    if (Error.captureStackTrace) {
      Error.captureStackTrace(this, GraphQLFetchError);
    }
  }
}

export class CsrfTokenNotFound extends Error {
  // Apollo builds its error message from this message. An empty message shows as "Error message not found.".
  constructor(message: string = "The request has no csrftoken cookie.") {
    super(message);
    this.name = "CSRF Token not found";

    if (Error.captureStackTrace) {
      Error.captureStackTrace(this, CsrfTokenNotFound);
    }
  }
}

export class InvalidEnvError extends Error {
  constructor(message: string = "") {
    super(message);
    this.name = "Invalid environment variable";

    if (Error.captureStackTrace) {
      Error.captureStackTrace(this, InvalidEnvError);
    }
  }
}

export class NotBrowserError extends Error {
  constructor(message: string = "") {
    super(message);
    this.name = "Not browser environment";

    if (Error.captureStackTrace) {
      Error.captureStackTrace(this, NotBrowserError);
    }
  }
}

export function logError(error: unknown, level: "warning" | "error" = "error") {
  if (error instanceof GraphQLFetchError) {
    const ctx_extra = {
      data: JSON.stringify(error.data),
      operation: JSON.stringify(error.operation),
    };
    log({ ...ctx_extra, logLevel: level }, error.name);
    Sentry.captureException(error, { extra: ctx_extra, level });
  } else if (typeof error === "string") {
    log({ logLevel: level }, error);
    Sentry.captureMessage(error, level);
  } else {
    log({ logLevel: level }, `Exception: ${String(error)}`);
    Sentry.captureException(error, { level });
  }
}
