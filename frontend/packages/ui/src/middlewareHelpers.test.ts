import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { NextRequest } from "next/server";
import {
  NON_PAGE_PATH,
  PUBLIC_FILE_PATH,
  getClientUrl,
  isLinkPreviewBot,
  isPageRequest,
  linkPreviewResponse,
  redirectCsrfToken,
} from "./middlewareHelpers";

function createRequest(
  url: string,
  cookies: Record<string, string> = {},
  headers: Record<string, string> = {}
): NextRequest {
  return {
    url,
    headers: new Headers(headers),
    cookies: {
      has: (name: string) => name in cookies,
    },
  } as unknown as NextRequest;
}

describe("getClientUrl", () => {
  it("returns the request url without a host header", () => {
    const request = createRequest("http://localhost:3000/search?x=1");
    expect(getClientUrl(request).href).toBe("http://localhost:3000/search?x=1");
  });

  it("uses the host header in a container", () => {
    const request = createRequest("http://0.0.0.0:3000/search?x=1", {}, { host: "localhost:3000" });
    expect(getClientUrl(request).href).toBe("http://localhost:3000/search?x=1");
  });

  it("keeps the https protocol of the request without a gateway", () => {
    const request = createRequest("https://0.0.0.0:3000/search?x=1", {}, { host: "localhost:3000" });
    expect(getClientUrl(request).href).toBe("https://localhost:3000/search?x=1");
  });

  it("uses the forwarded headers behind a gateway", () => {
    const request = createRequest(
      "http://0.0.0.0:3000/kasittely/units?x=1",
      {},
      { host: "0.0.0.0:3000", "x-forwarded-host": "varaamo.hel.fi", "x-forwarded-proto": "https" }
    );
    expect(getClientUrl(request).href).toBe("https://varaamo.hel.fi/kasittely/units?x=1");
  });
});

describe("redirectCsrfToken", () => {
  beforeEach(() => {
    vi.stubEnv("NEXT_PUBLIC_LOCAL_API_URL", "");
  });

  afterEach(() => {
    vi.unstubAllEnvs();
  });

  it("redirects to NEXT_PUBLIC_LOCAL_API_URL with the full client url", () => {
    vi.stubEnv("NEXT_PUBLIC_LOCAL_API_URL", "http://localhost:8000");
    const request = createRequest("http://0.0.0.0:3000/search?textSearch=sauna", {}, { host: "localhost:3000" });
    const url = redirectCsrfToken(request);
    expect(url?.origin).toBe("http://localhost:8000");
    expect(url?.pathname).toBe("/csrf/");
    expect(url?.searchParams.get("redirect_to")).toBe("http://localhost:3000/search?textSearch=sauna");
  });

  it("returns undefined if csrftoken cookie exists", () => {
    const request = createRequest("https://example.com/search", { csrftoken: "token" });
    expect(redirectCsrfToken(request)).toBeUndefined();
  });

  it("redirects to the csrf endpoint on the same origin with the path", () => {
    const request = createRequest("https://example.com/en/search");
    const url = redirectCsrfToken(request);
    expect(url?.origin).toBe("https://example.com");
    expect(url?.pathname).toBe("/csrf/");
    expect(url?.searchParams.get("redirect_to")).toBe("/en/search");
  });

  it("keeps the query string in redirect_to", () => {
    const request = createRequest("https://example.com/search?textSearch=sauna&units=1&units=2");
    const url = redirectCsrfToken(request);
    expect(url?.searchParams.get("redirect_to")).toBe("/search?textSearch=sauna&units=1&units=2");
    expect(url?.searchParams.has("textSearch")).toBe(false);
  });

  it("uses the client origin in a container", () => {
    const request = createRequest("http://0.0.0.0:3000/search?textSearch=sauna", {}, { host: "localhost:8080" });
    const url = redirectCsrfToken(request);
    expect(url?.origin).toBe("http://localhost:8080");
    expect(url?.searchParams.get("redirect_to")).toBe("/search?textSearch=sauna");
  });

  it("uses the client origin behind a gateway", () => {
    const request = createRequest(
      "http://0.0.0.0:3000/search",
      {},
      { "x-forwarded-host": "varaamo.hel.fi", "x-forwarded-proto": "https" }
    );
    const url = redirectCsrfToken(request);
    expect(url?.origin).toBe("https://varaamo.hel.fi");
    expect(url?.searchParams.get("redirect_to")).toBe("/search");
  });

  it("keeps the base path of the staff UI in redirect_to", () => {
    const request = createRequest("http://localhost:8080/kasittely/reservations?x=1");
    const url = redirectCsrfToken(request);
    expect(url?.pathname).toBe("/csrf/");
    expect(url?.searchParams.get("redirect_to")).toBe("/kasittely/reservations?x=1");
  });
});

describe("isLinkPreviewBot", () => {
  it.each([
    "WhatsApp/2.23.20.0 A",
    "WhatsApp/2.23.20 i",
    "facebookexternalhit/1.1 (+http://www.facebook.com/externalhit_uatext.php)",
    "Slackbot-LinkExpanding 1.0 (+https://api.slack.com/robots)",
    "TelegramBot (like TwitterBot)",
    "Twitterbot/1.0",
    "LinkedInBot/1.0 (compatible; Mozilla/5.0; Apache-HttpClient +http://www.linkedin.com)",
    "Mozilla/5.0 (compatible; Discordbot/2.0; +https://discordapp.com)",
    "Mozilla/5.0 (Windows NT 6.1; WOW64) SkypeUriPreview Preview/0.5",
  ])("is true for %s", (userAgent) => {
    expect(isLinkPreviewBot(createRequest("http://localhost:3000/", {}, { "user-agent": userAgent }))).toBe(true);
  });

  it.each([
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/148.0.0.0 Safari/537.36",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 18_3_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.3.1 Mobile/15E148 Safari/604.1",
  ])("is false for %s", (userAgent) => {
    expect(isLinkPreviewBot(createRequest("http://localhost:3000/", {}, { "user-agent": userAgent }))).toBe(false);
  });

  it("is false without a user agent", () => {
    expect(isLinkPreviewBot(createRequest("http://localhost:3000/"))).toBe(false);
  });
});

describe("linkPreviewResponse", () => {
  it("returns a page with the title and the client url", async () => {
    const request = createRequest("http://0.0.0.0:3000/search?a=1&b=2", {}, { host: "localhost:3000" });
    const response = linkPreviewResponse(request, "Tilavarauspalvelu");
    expect(response.status).toBe(200);
    expect(response.headers.get("Content-Type")).toBe("text/html; charset=utf-8");
    const html = await response.text();
    expect(html).toContain("<title>Tilavarauspalvelu</title>");
    expect(html).toContain('<meta property="og:url" content="http://localhost:3000/search?a=1&amp;b=2">');
  });

  it("escapes html in the title", async () => {
    const request = createRequest("http://localhost:3000/search");
    const html = await linkPreviewResponse(request, '"><script>').text();
    expect(html).toContain("&quot;&gt;&lt;script&gt;");
    expect(html).not.toContain("<script>");
  });
});

// Page paths. Sentry must keep their transactions and the proxy must run for them.
const PAGE_PATHS = [
  "/",
  "/en",
  "/fi/reservation-unit/1164",
  "/reservations/12/confirmation",
  "/kasittely/reservations/12",
  // A file extension or an /api/ path in the query string must not match
  "/search?x=a.js",
  "/search?next=/api/graphql",
  "/search?next=/monitoring",
  "/monitoring-reports",
  // Catch-all pages accept extra segments. /api/, /_next/ and /monitoring deeper in the path must not match.
  "/reservation-unit/1/reservation/2/api/x",
  "/reservation-unit/1/reservation/2/_next/x",
  "/reservation-unit/1/reservation/2/monitoring",
];

describe("NON_PAGE_PATH", () => {
  it.each([
    "/_next/static/chunks/1ylhy733c1rs4.js",
    "/_next/data/build-id/fi/reservation-unit/1.json",
    "/_next/image?url=%2Flogo.png&w=64&q=75",
    "/kasittely/_next/static/chunks/main.js",
    "/api/graphql",
    "/api/healthcheck",
    "/kasittely/api/healthcheck",
    "/favicon.svg",
    "/favicon-32x32.ico",
    "/manifest.webmanifest",
    "/robots.txt",
    "/main.js?v=1",
    // The Sentry tunnel, with and without the base path
    "/monitoring",
    "/monitoring?o=123&p=456&r=de",
    "/kasittely/monitoring",
  ])("matches %s", (path) => {
    expect(NON_PAGE_PATH.test(path)).toBe(true);
  });

  it.each(PAGE_PATHS)("does not match %s", (path) => {
    expect(NON_PAGE_PATH.test(path)).toBe(false);
  });
});

describe("PUBLIC_FILE_PATH", () => {
  it.each(["/favicon.svg", "/favicon-32x32.ico", "/kasittely/logo.png", "/images/main.jpg?v=1", "/robots.txt"])(
    "matches %s",
    (path) => {
      expect(PUBLIC_FILE_PATH.test(path)).toBe(true);
    }
  );

  it.each([
    ...PAGE_PATHS,
    // Data requests run getServerSideProps. Sentry must keep their transactions.
    "/_next/data/build-id/fi/reservation-unit/1.json",
    "/kasittely/_next/data/build-id/reservations/1.json",
    "/_next/static/chunks/main.js",
    "/api/graphql",
  ])("does not match %s", (path) => {
    expect(PUBLIC_FILE_PATH.test(path)).toBe(false);
  });
});

describe("isPageRequest", () => {
  it.each(PAGE_PATHS)("is true for %s", (path) => {
    expect(isPageRequest(new URL(path, "http://localhost:3000"))).toBe(true);
  });

  it.each(["/_next/static/chunks/main.js", "/api/graphql", "/favicon.svg", "/monitoring", "/healthcheck", "/en/503"])(
    "is false for %s",
    (path) => {
      expect(isPageRequest(new URL(path, "http://localhost:3000"))).toBe(false);
    }
  );

  it("is false for the healthcheck under a base path", () => {
    expect(isPageRequest(new URL("http://localhost:3000/kasittely/healthcheck"), "/kasittely")).toBe(false);
  });
});
