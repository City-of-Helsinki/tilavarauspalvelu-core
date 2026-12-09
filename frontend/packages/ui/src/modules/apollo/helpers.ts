import type { IncomingMessage, IncomingHttpHeaders } from "node:http";
import { ApolloError } from "@apollo/client";
import { onError } from "@apollo/client/link/error";
import { getOperationName } from "@apollo/client/utilities";
import * as Sentry from "@sentry/nextjs";
import { print } from "graphql";
import { Roarr as log } from "roarr";
import { getCookie } from "typescript-cookie";
import type { ServerError, ServerParseError, Operation } from "@apollo/client";
import type { GraphQLFormattedError, DocumentNode } from "graphql";
import { toast } from "../../components/toast";
import { CsrfTokenNotFound } from "../errors";
import { getLocalizationLang, isBrowser } from "../helpers";
import { getClientOrigin } from "../urlBuilder";
import type { LocalizationLanguages } from "../urlBuilder";

type ErrorCode = string;

export interface ApiError {
  code: ErrorCode;
}

export interface ValidationError extends ApiError {
  message: string | null;
  field: string | null;
  validation_code: string | null;
}

export interface OverlappingError extends ApiError {
  overlapping: Array<{ begin: string; end: string }>;
}

export type QueryErrorT =
  | {
      type: "GRAPHQL_ERROR";
      message: string;
      details: ApiError[];
      errors?: GraphQLFormattedError[];
    }
  | {
      type: "NETWORK_ERROR";
      code: string;
      message: string;
      details?: string;
    }
  | {
      type: "ECONNREFUSED"; // separate connection refused since it has different handling
      message: string;
    }
  | {
      type: "CSRF_ERROR";
      message: string;
    }
  | {
      type: "NON_API_ERROR";
      message: string;
      details?: string;
    };

function mapValidationError(gqlError: GraphQLFormattedError): ValidationError[] {
  const { extensions } = gqlError;
  const code = getExtensionCode(gqlError);
  if (extensions != null && "errors" in extensions && Array.isArray(extensions.errors)) {
    // field errors
    const { errors } = extensions;
    const errs = errors.map((err: unknown) => {
      if (typeof err !== "object" || err == null) {
        return null;
      }
      if (code != null && "message" in err && "field" in err) {
        const { message, field } = err ?? {};
        const validation_code = "code" in err && err.code !== "" ? err.code : null;
        return {
          code,
          message: typeof message !== "string" ? null : message,
          field: typeof field !== "string" ? null : field,
          validation_code,
        };
      }
      return null;
    });
    return errs.filter((e): e is ValidationError => e != null);
  } else if (code != null) {
    return [
      {
        code,
        message: null,
        field: null,
        validation_code: null,
      },
    ];
  }
  return [];
}

const PERMISSION_ERROR_CODES = [
  "UPDATE_PERMISSION_DENIED",
  "CREATE_PERMISSION_DENIED",
  "DELETE_PERMISSION_DENIED",
  "MUTATION_PERMISSION_DENIED",
  "NODE_PERMISSION_DENIED",
  "FILTER_PERMISSION_DENIED",
];

export function getPermissionErrors(error: unknown): ValidationError[] {
  if (error == null) {
    return [];
  }

  if (error instanceof ApolloError) {
    const { graphQLErrors } = error;
    if (graphQLErrors.length > 0) {
      const hasExtension = (e: (typeof graphQLErrors)[0]) => {
        const code = getExtensionCode(e);
        return PERMISSION_ERROR_CODES.some((x) => x === code);
      };
      return graphQLErrors.filter((err) => hasExtension(err)).flatMap((err) => mapValidationError(err));
    }
  }
  return [];
}

export function getValidationErrors(error: unknown): ValidationError[] {
  if (error == null) {
    return [];
  }

  const MUTATION_ERROR_CODE = "MUTATION_VALIDATION_ERROR";

  if (error instanceof ApolloError) {
    const { graphQLErrors } = error;
    if (graphQLErrors.length > 0) {
      const isMutationError = (e: (typeof graphQLErrors)[0]) => {
        const code = getExtensionCode(e);
        return code === MUTATION_ERROR_CODE;
      };
      return graphQLErrors.filter((err) => isMutationError(err)).flatMap((err) => mapValidationError(err));
    }
  }
  return [];
}

function mapOverlapError(gqlError: GraphQLFormattedError) {
  const { extensions } = gqlError;

  const code = getExtensionCode(gqlError);
  if (extensions != null && "overlapping" in extensions) {
    const { overlapping } = extensions ?? {};
    if (code == null || !Array.isArray(overlapping) || overlapping.length === 0) {
      return [];
    }
    const ov = overlapping.map((o: unknown) => {
      if (typeof o !== "object" || o == null) {
        return null;
      }
      if ("begin" in o && "end" in o) {
        const { begin, end } = o;
        if (typeof begin !== "string" || typeof end !== "string") {
          return null;
        }
        return { begin, end };
      }
      return null;
    });
    const fov = ov.filter((e): e is { begin: string; end: string } => e != null);
    return { overlapping: fov, code };
  }
  return [];
}

export function getSeriesOverlapErrors(error: unknown): OverlappingError[] {
  if (error == null) {
    return [];
  }
  const CODE = "RESERVATION_SERIES_OVERLAPS";

  if (error instanceof ApolloError) {
    const { graphQLErrors } = error;
    if (graphQLErrors.length > 0) {
      const isSpecificError = (e: (typeof graphQLErrors)[0]) => {
        const code = getExtensionCode(e);
        return code === CODE;
      };
      return graphQLErrors.filter((err) => isSpecificError(err)).flatMap((err) => mapOverlapError(err));
    }
  }
  return [];
}

function isPermissionError(code: string | null): boolean {
  return code != null && new Set(PERMISSION_ERROR_CODES).has(code);
}

function mapGraphQLErrors(graphQLErrors: ReadonlyArray<Readonly<GraphQLFormattedError>>): ApiError[] {
  if (graphQLErrors.length > 0) {
    return graphQLErrors.flatMap((err) => {
      const code = getExtensionCode(err);
      if (code === "RESERVATION_SERIES_OVERLAPS") {
        return mapOverlapError(err);
      }
      if (code === "MUTATION_VALIDATION_ERROR") {
        return mapValidationError(err);
      }
      if (isPermissionError(code)) {
        return mapValidationError(err);
      }
      return {
        code: code ?? "UNKNOWN",
      };
    });
  }
  return [];
}

export function getApiErrors(error: unknown): ApiError[] {
  if (error == null) {
    return [];
  }

  if (error instanceof ApolloError) {
    const { graphQLErrors } = error;
    return mapGraphQLErrors(graphQLErrors);
  }
  return [];
}

export function isNotFoundError(e: unknown): boolean {
  const errors = getApiErrors(e);
  if (errors.length > 0) {
    const notFoundErrors = errors.filter((e) => e.code === "NOT_FOUND");
    return notFoundErrors.length > 0;
  }
  return false;
}

function getExtensionCode(e: GraphQLFormattedError): string | null {
  if (e.extensions == null) {
    return null;
  }
  if (e.extensions.error_code != null && typeof e.extensions.error_code === "string") {
    return e.extensions.error_code;
  }
  // old extension name
  if (e.extensions.code != null && typeof e.extensions.code === "string") {
    return e.extensions.code;
  }
  return null;
}

/// Validation codes that are a normal outcome for the user, not a bug.
/// The UI shows these to the user, so they are not sent to Sentry.
/// OVERLAPPING_RESERVATIONS: another reservation took the time first,
/// for example while the user was in the login.
/// RESERVATION_UNIT_MAX_NUMBER_OF_RESERVATIONS_EXCEEDED: the user has the maximum number of reservations
/// for the reservation unit. The UI cannot check this before the login.
/// USER_NOT_INTERNAL_USER: the user signed in with a City employee (AD) account that is not
/// an internal account, for example a guest account. Such an account cannot make reservations.
/// RESERVATION_BEGIN_IN_PAST: the selected time started before the create, for example during the login.
/// The page checks the time only when it renders. An old bookmark of the post login URL also causes it.
const EXPECTED_VALIDATION_CODES = new Set([
  "OVERLAPPING_RESERVATIONS",
  "RESERVATION_BEGIN_IN_PAST",
  "RESERVATION_UNIT_MAX_NUMBER_OF_RESERVATIONS_EXCEEDED",
  "USER_NOT_INTERNAL_USER",
]);

/// Apollo context of a query whose caller handles some error codes itself.
/// The error link does not send these codes to Sentry for that query.
/// Use it only where the error is a normal outcome, for example a permission error in an optional SSR query.
export type ExpectedErrorContext = {
  expectedErrorCodeList?: ReadonlyArray<string>;
};

function isExpectedError(error: QueryErrorT, expectedErrorCodeList: ReadonlyArray<string>): boolean {
  if (error.type !== "GRAPHQL_ERROR" || error.details.length === 0) {
    return false;
  }
  return error.details.every((e) => {
    if (expectedErrorCodeList.includes(e.code)) {
      return true;
    }
    return (
      "validation_code" in e &&
      typeof e.validation_code === "string" &&
      EXPECTED_VALIDATION_CODES.has(e.validation_code)
    );
  });
}

/// Capture all graphql errors as warnings in Sentry
/// if some errors are properly handled in the UI add filter here
/// During development log to console
export const errorLink = onError(({ graphQLErrors, networkError, operation }) => {
  // graphQLError can also raise 400 network error
  // don't toast that, but allow 400 errors in case they are not graphql errors
  if (graphQLErrors == null && networkError != null && isBrowser) {
    toastNetworkError(networkError);
  }
  const errors = transformApolloError(new ApolloError({ graphQLErrors, networkError }));
  const { expectedErrorCodeList }: ExpectedErrorContext = operation.getContext();
  if (isExpectedError(errors, expectedErrorCodeList ?? [])) {
    log.info(`expected graphql error in ${operation.operationName}: ${errors.message}`);
    return;
  }
  logGraphQLError(errors, operation);
});

// helper to ignore 403 CSRF errors
// admin ui has no middleware that could redirect to backend when it's missing
// in practice this is not a problem because login sets the CSRF token and login page is static
function isCSRFError(error: Error | ServerParseError | ServerError): boolean {
  const statusCode = "statusCode" in error ? error.statusCode : null;

  if (
    statusCode === 403 &&
    "result" in error &&
    error.result != null &&
    typeof error.result === "object" &&
    "code" in error.result
  ) {
    const code = error.result.code;
    if (code === "CSRF_FAILURE") {
      return true;
    }
  }
  return false;
}

const NETWORK_ERROR_TRANSLATIONS: Record<LocalizationLanguages, string> = {
  en: "Unable to connect to the service. Please try again.",
  fi: "Palveluun ei saada yhteyttä, yritä uudelleen.",
  sv: "Det går inte att ansluta till tjänsten. Försök igen.",
};

/// Toast id for network and other generic errors.
/// Use it for any toast of such an error, so the user sees only one toast for them.
export const NETWORK_ERROR_TOAST_ID = "network_error";

function toastNetworkError(error: Error | ServerParseError | ServerError): void {
  if (!isBrowser) {
    return;
  }
  // don't toast CSRF errors
  if (isCSRFError(error)) {
    return;
  }
  const lang = getLocalizationLang(document.documentElement.lang);
  let errorMsg = NETWORK_ERROR_TRANSLATIONS[lang];

  const errorToastId = NETWORK_ERROR_TOAST_ID;

  // don't create multiple toasts
  if (!document.querySelector(`#${errorToastId}`)) {
    // Not translated because of how difficult it is to pass the translation function here
    if ("statusCode" in error) {
      errorMsg += `: ${error.statusCode}`;
    }
    toast({
      text: errorMsg,
      type: "error",
      options: { toastId: errorToastId },
    });
  }
}

function getServerCookie(headers: IncomingHttpHeaders | undefined, name: string) {
  const cookie = headers?.cookie;
  if (cookie == null) {
    return null;
  }
  const decoded = cookie.split(";").map((x) => x.trim().split("="));
  const line = decoded.find((x) => x[0] === name);
  if (line == null) {
    return null;
  }
  const token = line[1];
  return token;
}

export function enchancedFetch(req?: IncomingMessage) {
  return (url: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    const isServer = typeof window === "undefined";
    const csrfToken = isServer ? getServerCookie(req?.headers, "csrftoken") : getCookie("csrftoken");

    const headers = new Headers(init?.headers);
    // missing csrf token is a non recoverable error
    if (csrfToken != null) {
      headers.set("X-Csrftoken", csrfToken);
    }

    // NOTE server requests don't include cookies by default
    if (isServer) {
      if (req == null) {
        throw new Error("request is required for server-side fetch");
      }
      if (req?.headers == null) {
        throw new Error("request headers must be defined for server-side fetch");
      }
      if (csrfToken == null) {
        throw new CsrfTokenNotFound();
      }
      headers.append("Cookie", `csrftoken=${csrfToken}`);
      // Django fails with 403 if there is no referer (only on Kubernetes)
      const requestUrl = req.url ?? "";
      // A TLS socket has "encrypted" set to true.
      const isEncrypted = req.socket != null && "encrypted" in req.socket && req.socket.encrypted === true;
      const requestProtocol = isEncrypted ? "https" : "http";
      headers.append("Referer", `${getClientOrigin(req.headers, requestProtocol) ?? ""}${requestUrl}`);
      // Forward the browser values, so backend logs and traces don't show the Node.js fetch defaults
      const userAgent = req.headers["user-agent"];
      if (userAgent != null) {
        headers.set("User-Agent", userAgent);
      }
      const acceptLanguage = req.headers["accept-language"];
      if (acceptLanguage != null) {
        headers.set("Accept-Language", acceptLanguage);
      }

      const sessionCookie = getServerCookie(req?.headers, "sessionid");
      if (sessionCookie != null) {
        headers.append("Cookie", `sessionid=${sessionCookie}`);
      }
    }

    return fetch(url, {
      ...init,
      headers,
    });
  };
}

function extractErrorCode(error: ApiError): string | string[] {
  if ("validation_code" in error && error.validation_code != null && typeof error.validation_code === "string") {
    return [error.code, error.validation_code];
  }
  if (error.code != null) {
    return error.code;
  }
  return [];
}

export function logGraphQLError(error: QueryErrorT, operation?: Operation): void {
  type SentryCtx = {
    level: "error";
    fingerprint?: string[];
    extra?: Record<string, string>;
  };
  const context: SentryCtx = {
    level: "error" as const,
  };
  let errorName: string = error.type;

  switch (error.type) {
    case "GRAPHQL_ERROR":
      {
        const permissionError = error.details.find((x) => isPermissionError(x.code));
        if (permissionError) {
          log.error(`graphql permission error: ${JSON.stringify(permissionError)}`);
        } else {
          log.error(`graphql errors: ${JSON.stringify(error)}`);
        }
        // NOTE in case we have multiple errors in the response this will create separate buckets for those
        const apiErrorCodes = error.details.flatMap((e) => extractErrorCode(e));
        const codes = new Set(apiErrorCodes).keys().toArray();
        context.extra = {
          details: JSON.stringify(error),
        };
        context.fingerprint = ["graphql_error", ...(operation != null ? [operation?.operationName] : []), ...codes];
        errorName = `GraphQL error: ${operation?.operationName ?? ""} ${codes.join(",")}`;
      }
      break;
    case "NETWORK_ERROR":
      log.error(`network error: ${JSON.stringify(error)}`);
      errorName = "NETWORK_ERROR";
      context.extra = {
        details: JSON.stringify(error),
      };
      context.fingerprint = ["network_error", error.code];
      break;
    case "ECONNREFUSED":
      log.error(`connection refused`);
      context.extra = {
        details: JSON.stringify(error),
      };
      context.fingerprint = ["connection_refused"];
      break;
    case "NON_API_ERROR":
      log.error(`other errors: ${JSON.stringify(error)}`);
      context.extra = {
        details: JSON.stringify(error),
      };
      context.fingerprint = ["non_api_error", error.message];
      break;
    case "CSRF_ERROR":
      log.error(`csrf error: ${error.message}`);
      context.fingerprint = ["csrf_error", error.message];
  }
  context.extra = {
    ...context.extra,
    ...(operation != null
      ? {
          operationName: operation.operationName,
          query: print(operation.query),
          variables: JSON.stringify(maskPersonalData(operation.variables, "")),
        }
      : {}),
  };
  Sentry.captureMessage(errorName, context);
}

/// Variable keys whose string values have no personal data. The error log masks the strings of all other keys.
/// The reservee type and municipality describe the reservee, so they are not here.
/// The staff UI searches reservee names and emails with "textSearch", so it is not here.
const SAFE_STRING_VARIABLE_KEY_SET = new Set([
  // Identifiers and pagination
  "pk",
  "id",
  "unitId",
  "orderUuid",
  "after",
  "before",
  // Searches
  "nameFi",
  // Dates, times, durations and amounts
  "accessTypeBeginDate",
  "accessTypeEndDate",
  "activeFrom",
  "activeUntil",
  "amount",
  "begin",
  "beginDate",
  "begins",
  "beginsAt",
  "beginTime",
  "bufferTimeAfter",
  "bufferTimeBefore",
  "confirmedAt",
  "createdAtGte",
  "createdAtLte",
  "end",
  "endDate",
  "endsAt",
  "endTime",
  "handledAt",
  "maxReservationDuration",
  "minReservationDuration",
  "overrideAmount",
  "publishBeginsAt",
  "publishEndsAt",
  "reservableDateEnd",
  "reservableDateStart",
  "reservableTimeEnd",
  "reservableTimeStart",
  "reservationBeginsAt",
  "reservationEndsAt",
  "reservationMaxDuration",
  "reservationMinDuration",
  "reservationsBeginDate",
  "reservationsEndDate",
  "skipDates",
  "totalPriceGte",
  "totalPriceLte",
  // Enums
  "accessCodeState",
  "accessType",
  "applicantType",
  "applicationSectionStatus",
  "applicationStatus",
  "authentication",
  "cancelReason",
  "dayOfTheWeek",
  "equipmentsOrderBy",
  "imageType",
  "intendedUseOrderBy",
  "level",
  "locationType",
  "orderBy",
  "orderReservationPurposesBy",
  "orderReservationUnitsBy",
  "orderReservationUnitTypeBy",
  "orderStatus",
  "orderUnitsBy",
  "paymentType",
  "permission",
  "priceUnit",
  "priority",
  "publishingState",
  "reservationForm",
  "reservationKind",
  "reservationPurposesOrderBy",
  "reservationStartInterval",
  "reservationType",
  "reservationUnitTypesOrderBy",
  "state",
  "status",
  "target",
  "termsType",
  "type",
  "unitsOrderBy",
  "weekday",
  "weekdays",
]);

const MASKED_VARIABLE_VALUE = "*****";

/// Returns a copy, because Apollo can use the same variables object again, for example in a refetch.
function maskPersonalData(value: unknown, key: string): unknown {
  if (Array.isArray(value)) {
    return value.map((item: unknown) => maskPersonalData(item, key));
  }
  if (typeof value === "object" && value != null) {
    const entryList = Object.entries(value).map(([entryKey, entryValue]) => [
      entryKey,
      maskPersonalData(entryValue, entryKey),
    ]);
    return Object.fromEntries(entryList);
  }
  if (typeof value === "string" && !SAFE_STRING_VARIABLE_KEY_SET.has(key)) {
    return MASKED_VARIABLE_VALUE;
  }
  return value;
}

export function logGraphQLQuery(
  timeMs: number,
  url: string | undefined,
  documents: DocumentNode | DocumentNode[]
): void {
  const operationName = Array.isArray(documents)
    ? documents.map((doc) => getOperationName(doc)).map((x) => x ?? "")
    : (getOperationName(documents) ?? "");
  const t = Math.round(timeMs);
  const queryName = Array.isArray(operationName) ? operationName.join(",") : operationName;
  log.info(
    {
      timeMs: t,
      url,
      operationName,
    },
    `GQL query ${queryName} took: ${t} ms`
  );
}

// This only returns one error from the ApolloError, technically it could include both network and graphql errors
// but in what case that would happen? a fetch fail + parse error maybe.
function transformApolloError(error: ApolloError): QueryErrorT {
  const { graphQLErrors } = error;
  const ERROR_400_STRING = "Response not successful: Received status code 400";
  const isUserError = error.message.includes(ERROR_400_STRING);
  if (isUserError) {
    return {
      type: "GRAPHQL_ERROR",
      message: error.message,
      details: [{ code: "INVALID_GRAPHQL_QUERY" }],
      errors: [...graphQLErrors],
    };
  }
  const gqlErrors = getApiErrors(error);
  if (gqlErrors.length > 0) {
    const codes = new Set(gqlErrors.map((e) => e.code)).keys().toArray();
    const hasCode = codes.some((x) => x !== "UNKNOWN");
    const message = hasCode ? `Graphql VALIDATION errors: ${codes.join(",")}` : error.message;
    return {
      type: "GRAPHQL_ERROR",
      message,
      details: hasCode ? gqlErrors : [],
      errors: [...graphQLErrors],
    };
  }

  // NOTE have to process GraphQL errors first becasue they might raise 400 user error
  if (error.networkError != null) {
    // enchancedFetch throws this before it sends the request, so the error has no status code.
    if (error.networkError instanceof CsrfTokenNotFound) {
      return {
        type: "CSRF_ERROR",
        message: error.networkError.message,
      };
    }
    if (isCSRFError(error.networkError)) {
      return {
        type: "CSRF_ERROR",
        message: "CSRF verfiication failed.",
      };
    }
    const { networkError } = error;
    const { cause } = error.networkError;
    if (
      typeof cause === "object" &&
      cause != null &&
      "code" in cause &&
      cause.code != null &&
      typeof cause.code === "string"
    ) {
      // The backend is down (nodejs version)
      if (cause.code === "ECONNREFUSED") {
        return {
          type: "ECONNREFUSED",
          message: "Connection refused (backend down).",
        };
      }
      return {
        type: "NETWORK_ERROR",
        code: cause.code,
        message: `${cause.code} fetch error`,
      };
    } else if (cause == null) {
      if (networkError instanceof TypeError) {
        const terror = networkError;
        // Browser errors have zero info why it failed outside of message
        const BROWSER_ECONREFUSED_MSG = "Failed to fetch";
        if (terror.message.startsWith(BROWSER_ECONREFUSED_MSG)) {
          return {
            type: "ECONNREFUSED",
            message: "Connection refused (backend down).",
          };
        }
        return {
          type: "NETWORK_ERROR",
          code: "UNKNOWN",
          message: `${terror.name} fetch error with message ${terror.message}`,
        };
      }
      if ("statusCode" in networkError) {
        return {
          type: "NETWORK_ERROR",
          code: String(networkError.statusCode),
          message: `${networkError.statusCode} fetch error ""`,
          details: JSON.stringify(networkError),
        };
      }
      return {
        type: "NETWORK_ERROR",
        code: "UNKNOWN",
        message: `Unknown fetch error without a cause`,
        details: JSON.stringify(networkError),
      };
    }
    return {
      type: "NETWORK_ERROR",
      code: "UNKNOWN",
      message: `Unknown fetch error with cause "${cause.toString()}"`,
      details: JSON.stringify(networkError),
    };
  }

  return {
    type: "GRAPHQL_ERROR",
    message: "GraphQL error",
    details: [],
    errors: [...graphQLErrors],
  };
}

export function transformQueryError(error: unknown): QueryErrorT {
  if (error instanceof ApolloError) {
    return transformApolloError(error);
  }
  if (typeof error === "object" && error != null && "message" in error && typeof error.message === "string") {
    return {
      type: "NON_API_ERROR",
      message: error.message,
      details: JSON.stringify(error),
    };
  }
  return {
    type: "NON_API_ERROR",
    message: `Unknown fetch error with details "${JSON.stringify(error)}"`,
  };
}
