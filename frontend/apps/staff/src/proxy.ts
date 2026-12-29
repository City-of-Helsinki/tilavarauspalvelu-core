import * as Sentry from "@sentry/nextjs";
import { NextResponse } from "next/server";
import z from "zod";
import type { NextRequest } from "next/server";
import { logError } from "@ui/modules/errors";
import {
  isLinkPreviewBot,
  isPageRequest,
  gqlQueryFetch,
  linkPreviewResponse,
  redirectCsrfToken,
} from "ui/src/middlewareHelpers";
import type { GqlQuery } from "ui/src/middlewareHelpers";
import { env } from "@/env.mjs";
import { PUBLIC_URL } from "./modules/const";

const API_BASE_URL = env.TILAVARAUS_API_URL ?? "";

const CurrentUserSchema = z.object({
  pk: z.number(),
});
const QueryResultSchema = z.object({
  currentUser: CurrentUserSchema.nullable(),
});
const CurrentUserQuerySchema = z.object({
  data: QueryResultSchema,
});

type QueryResultType = z.infer<typeof QueryResultSchema>;

async function fetchUserData(req: NextRequest): Promise<QueryResultType | null> {
  const { cookies } = req;
  const sessionid = cookies.get("sessionid");

  if (sessionid == null) {
    return null;
  }
  const userQuery: GqlQuery = {
    query: `
      query GetCurrentUser {
        currentUser {
          pk
        }
      }
    `,
    variables: {},
  };

  const data = await gqlQueryFetch(req, userQuery, API_BASE_URL);
  return CurrentUserQuerySchema.parse(data).data;
}

async function handleRequest(req: NextRequest) {
  if (!isPageRequest(new URL(req.url), PUBLIC_URL)) {
    return NextResponse.next();
  }
  const csrfRedirectUrl = redirectCsrfToken(req);
  if (csrfRedirectUrl) {
    if (isLinkPreviewBot(req)) {
      return linkPreviewResponse(req, "Tilavarauskäsittely");
    }
    // Stop an infinite redirect loop.
    if (req.url.includes("redirect_to")) {
      logError("Middleware: Infinite redirect loop detected");
      return NextResponse.next();
    }
    return NextResponse.redirect(csrfRedirectUrl);
  }

  // The user query checks that the backend is up. If it is not, show the 503 page and not a 500.
  try {
    const data = await fetchUserData(req);
    const response = NextResponse.next();
    response.headers.set("x-session-is-valid", String(data?.currentUser?.pk != null));
    return response;
  } catch (err) {
    logError(err);
    const rewriteUrl = new URL(`${env.NEXT_PUBLIC_BASE_URL ?? ""}/503`, req.url);
    return NextResponse.rewrite(rewriteUrl);
  }
}

// Turbopack does not add the Sentry wrapper automatically.
// The wrapper adds the request data to the middleware span and to errors.
export const proxy = Sentry.wrapMiddlewareWithSentry(handleRequest);

export const config = {
  matcher: [
    {
      // Match all paths and filter inside the middleware. A regex for page patterns is error prone.
      source: "/:path*",
    },
  ],
};
