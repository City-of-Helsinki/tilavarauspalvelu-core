import * as Sentry from "@sentry/nextjs";
import { NextResponse } from "next/server";
import z from "zod";
import type { NextRequest } from "next/server";
import { logError } from "@ui/modules/errors";
import {
  getClientUrl,
  gqlQueryFetch,
  isLinkPreviewBot,
  isPageRequest,
  linkPreviewResponse,
  redirectCsrfToken,
} from "ui/src/middlewareHelpers";
import type { GqlQuery } from "ui/src/middlewareHelpers";
import { createNodeId, getLocalizationLang } from "ui/src/modules/helpers";
import { getSignInUrl } from "ui/src/modules/urlBuilder";
import type { LocalizationLanguages } from "ui/src/modules/urlBuilder";
import { ReservationStateChoice, ReservationTypeChoice } from "@gql/gql-types";
import { env } from "@/env.mjs";
import { getReservationInProgressPath } from "./modules/urls";

const API_BASE_URL = env.TILAVARAUS_API_URL ?? "";

type User = {
  pk: number;
  hasAccess: boolean;
};
type Data = {
  reservation: {
    state: ReservationStateChoice | null;
    type: ReservationTypeChoice | null;
    resUnitPk: number | null;
  } | null;
  user: User;
};

const CurrentUserSchema = z.object({
  pk: z.number(),
});
const ReservationSchema = z.object({
  // allow nulls for permission reasons (no permissions results in a null)
  type: z.enum(ReservationTypeChoice).nullable(),
  state: z.enum(ReservationStateChoice).nullable(),
  user: CurrentUserSchema.nullable(),
  reservationUnit: z.object({
    pk: z.number(),
  }),
});
const ApplicationSchema = z.object({
  id: z.string(),
  user: CurrentUserSchema,
});
const QueryResultSchema = z.object({
  currentUser: CurrentUserSchema.nullable(),
  reservation: ReservationSchema.nullish(),
  application: ApplicationSchema.nullish(),
});
const MiddlewareQuerySchema = z.object({
  data: QueryResultSchema,
});

const RESERVATION_QUERY = `
  reservation(id: $reservationId) {
    id
    type
    state
    reservationUnit {
      id
      pk
    }
    user {
      id
      pk
    }
  }`;

const APPLICATION_QUERY = `
  application(id: $applicationId) {
    id
    user {
      id
      pk
    }
  }`;

/// Get the current user from the backend, and the reservation or the application if opts has a pk.
/// Returns null if the user is not logged in.
async function fetchUserData(
  req: NextRequest,
  options?: {
    applicationPk?: number | null;
    reservationPk?: number | null;
  }
): Promise<Data | null> {
  const { cookies } = req;

  const sessionid = cookies.get("sessionid");

  if (sessionid == null) {
    return null;
  }

  const applicationId = options?.applicationPk != null ? createNodeId("ApplicationNode", options.applicationPk) : null;
  const reservationId = options?.reservationPk != null ? createNodeId("ReservationNode", options.reservationPk) : null;

  // Build the query here, because the parameters are optional.
  const params =
    reservationId != null || applicationId != null
      ? `(
${reservationId ? "$reservationId: ID!" : ""}
${applicationId ? "$applicationId: ID!" : ""}
)`
      : "";

  const query: GqlQuery = {
    query: `
      query MiddlewareQuery ${params} {
        currentUser {
          pk
        }
        ${reservationId ? RESERVATION_QUERY : ""}
        ${applicationId ? APPLICATION_QUERY : ""}
      }`,
    variables: {
      ...(reservationId != null ? { reservationId } : {}),
      ...(applicationId != null ? { applicationId } : {}),
    },
  };
  const data = await gqlQueryFetch(req, query, API_BASE_URL);

  const parsed = MiddlewareQuerySchema.parse(data);
  const result = parsed.data;
  if (result.currentUser == null) {
    return null;
  }

  // A missing object is not an access problem. The page shows its own 404.
  // The backend hides the owner of a reservation from users with no access to it.
  // So a null owner means that the current user has no access.
  const currentUserPk = result.currentUser.pk;
  const isOwner = (item: { user: { pk: number } | null } | null | undefined) =>
    item == null || item.user?.pk === currentUserPk;
  return {
    reservation: {
      state: result.reservation?.state ?? null,
      type: result.reservation?.type ?? null,
      resUnitPk: result.reservation?.reservationUnit.pk ?? null,
    },
    user: {
      pk: currentUserPk,
      hasAccess: isOwner(result.reservation) && isOwner(result.application),
    },
  };
}

function getLocalizationFromUrl(url: URL): LocalizationLanguages {
  // frontpage has no trailing slash
  if (url.pathname.startsWith("/en/") || url.pathname === "/en") {
    return "en";
  }
  if (url.pathname.startsWith("/sv/") || url.pathname === "/sv") {
    return "sv";
  }
  return "fi";
}

/// Save the language of the url for a logged in user, if it is not the same as the language cookie.
/// Returns the new language or undefined. The caller must set the language cookie.
async function maybeSaveUserLanguage(req: NextRequest, user: User | null): Promise<string | undefined> {
  const { cookies } = req;
  const url = new URL(req.url);
  if (user == null) {
    return;
  }
  if (isPageRequest(url)) {
    const sessionid = cookies.get("sessionid");
    if (sessionid == null) {
      return;
    }
    const cookieLang = cookies.get("language");
    const language = getLocalizationFromUrl(url);
    if (cookieLang?.value === language) {
      return;
    }

    const query: GqlQuery = {
      query: `
        mutation SaveUserLanguage($preferredLanguage: Language!) {
          updateCurrentUser(
            input:{
              preferredLanguage: $preferredLanguage
            }
          ) {
             pk
          }
        }`,
      variables: {
        preferredLanguage: language.toUpperCase(),
      },
    };

    await gqlQueryFetch(req, query, API_BASE_URL);
    return language;
  }
}

/// The sign in url if the user is not logged in, or null.
function getRedirectProtectedRoute(req: NextRequest, user: User | null): string | null {
  if (user == null) {
    const url = getClientUrl(req);
    return getSignInUrl({
      callBackUrl: `${url.pathname}${url.search}`,
      language: getLocalizationLang(getLocalizationFromUrl(url)),
      originOverride: url.origin,
      client: "customer",
    });
  }
  return null;
}

// The paths that require authentication. A route is one path segment, such as "reservations".
// Nested routes are not supported.
const RESERVATION_ROUTES = ["reservation", "reservations"];
const APPLICATION_ROUTES = ["applications", "application"];
const AUTHENTICATED_ROUTES = [...RESERVATION_ROUTES, ...APPLICATION_ROUTES, "success"];

function doesUrlMatch(url: string, route: string) {
  const ref: string[] = url.split("/");
  return ref.includes(route);
}

function getLangPrefix(url: URL): "" | "en" | "sv" {
  const capture = url.pathname.match(/^(\/en|\/sv)/);
  const first = capture?.[0] ?? "";
  if (first === "/en") {
    return "en";
  } else if (first === "/sv") {
    return "sv";
  }
  return "";
}

async function handleRequest(req: NextRequest) {
  // don't make unnecessary requests to the backend for every asset
  if (!isPageRequest(new URL(req.url))) {
    return NextResponse.next();
  }

  const csrfRedirectUrl = redirectCsrfToken(req);
  if (csrfRedirectUrl) {
    if (isLinkPreviewBot(req)) {
      return linkPreviewResponse(req, "Tilavarauspalvelu");
    }
    // Stop an infinite redirect loop.
    if (req.url.includes("redirect_to")) {
      logError(`Middleware: Infinite redirect loop detected at ${req.url}`);
      return NextResponse.next();
    }
    return NextResponse.redirect(csrfRedirectUrl);
  }

  const url = new URL(req.url);
  let reservationPk: number | null = null;
  let applicationPk: number | null = null;

  if (RESERVATION_ROUTES.some((route) => doesUrlMatch(req.url, route))) {
    const id = url.pathname.match(/\/reservations?\/(\d+)/)?.[1];
    const pk = Number(id);
    if (pk > 0) {
      reservationPk = pk;
    } else if (id != null && id !== "") {
      logError(`Middleware: Invalid reservation id: ${id} of type ${typeof id} at path ${url.pathname}`, "warning");
    }
  }
  if (APPLICATION_ROUTES.some((route) => doesUrlMatch(req.url, route))) {
    const id = url.pathname.match(/\/applications?\/(\d+)/)?.[1];
    const pk = Number(id);
    if (pk > 0) {
      applicationPk = pk;
    } else if (id != null && id !== "") {
      logError(`Middleware: Invalid application id: ${id} at path ${url.pathname}`, "warning");
    }
  }

  const options = {
    applicationPk,
    reservationPk,
  };

  const langPrefix = getLangPrefix(url);

  try {
    const data = await fetchUserData(req, options);

    const user = data?.user ?? null;
    if (user != null && !user.hasAccess) {
      return NextResponse.error();
    }

    // only check /reservations/:id/* path (not the funnel page)
    const reservationsPath = /^(\/\w+)?\/reservations\/\d+(\/?\w+)?/;
    // listing page has no reservation data
    const checkReservationPage = url.pathname.match(reservationsPath);
    if (data?.reservation != null && checkReservationPage) {
      // The state is null when the user has no access to the reservation.
      if (data.reservation.state == null) {
        return NextResponse.error();
      }

      if (data.reservation.state === ReservationStateChoice.Created) {
        const { resUnitPk } = data.reservation;
        const redirectUrl = new URL(
          `${langPrefix}${getReservationInProgressPath(resUnitPk, reservationPk)}`,
          getClientUrl(req)
        );
        return NextResponse.redirect(redirectUrl);
      }
      // A url rewrite serves Seasonal reservations, so allow both here. The pages check the type on the server.
      if (
        data.reservation.type != null &&
        data.reservation.type !== ReservationTypeChoice.Normal &&
        data.reservation.type !== ReservationTypeChoice.Seasonal
      ) {
        return NextResponse.error();
      }
    }

    if (AUTHENTICATED_ROUTES.some((route) => doesUrlMatch(req.url, route))) {
      const redirect = getRedirectProtectedRoute(req, user);
      if (redirect) {
        return NextResponse.redirect(new URL(redirect, getClientUrl(req)));
      }
    }

    // App is fully functional even if this fails
    try {
      const lang = await maybeSaveUserLanguage(req, user);

      if (lang != null) {
        const response = NextResponse.next();
        response.cookies.set("language", lang);
        return response;
      }
    } catch (err) {
      logError(err);
    }
    return NextResponse.next();
  } catch (err) {
    logError(err);
    // Show the 503 page for all backend errors. The middleware cannot recover from them.
    const rewriteUrl = new URL(`${langPrefix}/503`, req.url);
    return NextResponse.rewrite(rewriteUrl);
  }
}

// Turbopack does not add the Sentry wrapper automatically.
// The wrapper adds the request data to the middleware span and to errors.
export const proxy = Sentry.wrapMiddlewareWithSentry(handleRequest);

export const config = {
  // No matcher. A matcher breaks the i18n locale router of Next.js.
};
