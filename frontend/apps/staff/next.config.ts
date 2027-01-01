import { availableParallelism } from "node:os";
import { join } from "node:path";
import * as url from "node:url";
import type { NextConfig } from "next";
import { withSentryConfig } from "@sentry/nextjs/config";
import { CSP_HEADER } from "ui/src/modules/baseUtils";
import { env } from "./src/env.mjs";
import { SENTRY_APPLICATION_KEY, getStaffRelease } from "./src/modules/baseUtils";

// next-i18next needs this to find a config file that is not .js.
// The config is CommonJS because next-i18next does not support ESM.
process.env.I18NEXT_DEFAULT_CONFIG_PATH = "./next-i18next.config.cjs";

const ROOT_PATH = url.fileURLToPath(new URL(".", import.meta.url));
const HDS_COOKIE_CONSENT_IMPORT = "hds-core/lib/components/cookie-consent/cookieConsent";
const HDS_COOKIE_CONSENT_TARGET = "hds-core/lib/components/cookie-consent/cookieConsent.ts";

// Set NEXT_BUILD_CPUS to limit the build workers in a container.
// The CPU count ignores container CPU limits, and too many workers run out of memory.
const envCores = Number(process.env.NEXT_BUILD_CPUS);
const numberOfCores = envCores > 0 ? envCores : availableParallelism();

const config: NextConfig = {
  agentRules: false,
  reactStrictMode: true,
  experimental: {
    cpus: numberOfCores,
    serverSourceMaps: env.SENTRY_CREATE_RELEASE,
    agentUpgrade: false,
    // A <Link> prefetch loads only the page code. It does not send a data request through the proxy.
    // The default ("flexible") runs the proxy and its backend query for every link in the viewport.
    // The proxy redirects only when the user navigates, so the prefetch does not need its result.
    proxyPrefetch: "strict",
  },
  transpilePackages: ["ui", "hds-core", "hds-react"],
  // create a smaller bundle
  output: "standalone",
  // this includes files from the monorepo base two directories up
  outputFileTracingRoot: join(ROOT_PATH, "../../"),
  // A separate CI step checks the types, so type errors do not block the build.
  typescript: {
    ignoreBuildErrors: true,
  },
  turbopack: {
    resolveAlias: {
      [HDS_COOKIE_CONSENT_IMPORT]: HDS_COOKIE_CONSENT_TARGET,
    },
  },
  sassOptions: {
    includePaths: [join(ROOT_PATH, "src")],
    silenceDeprecations: ["legacy-js-api"],
  },
  i18n: {
    locales: ["fi"],
    defaultLocale: "fi",
  },
  // oxlint-disable-next-line require-await
  async headers() {
    // path-to-regexp does not match the base path with "/(.*)" alone.
    return ["/", "/(.*)"].map((source) => ({
      source,
      headers: [
        {
          key: "Content-Security-Policy",
          value: CSP_HEADER.replaceAll(/\n|\r/g, ""),
        },
      ],
    }));
  },
  // oxlint-disable-next-line require-await
  async redirects() {
    return [
      // old notifications route
      {
        source: "/messaging/notifications/:any*",
        destination: "/notifications/:any*",
        permanent: true,
      },
      // old all reservations route
      {
        source: "/reservations/all",
        destination: "/reservations",
        permanent: true,
      },
      // Fix missing 's' in resources and spaces
      {
        source: "/units/:id/resource/:any*",
        destination: "/units/:id/resources/:any*",
        permanent: true,
      },
    ];
  },
  // oxlint-disable-next-line require-await
  async rewrites() {
    return {
      beforeFiles: [
        {
          source: "/units/:id/reservation-units/new",
          destination: "/reservation-units/new?id=:id",
        },
        // secondary route when accessed through unit pages
        {
          source: "/units/:id/reservation-units/:any*",
          destination: "/reservation-units/:any*",
        },
        {
          source: "/units/:id/space/:any*",
          destination: "/units/:id/spaces/:any*",
        },
        // healthcheck should be a simple 200 response with no resource loading
        {
          source: "/healthcheck",
          destination: "/api/healthcheck",
        },
      ],
    };
  },
  // Sentry upload options don't fully control all emitted chunk sourcemaps.
  // In this app, sourcemap generation is controlled via Next.js/Turbopack config.
  productionBrowserSourceMaps: env.SENTRY_CREATE_RELEASE,
  basePath: env.NEXT_PUBLIC_BASE_URL,
  compiler: {
    styledComponents: {
      ssr: true,
      displayName: true,
    },
  },
};

export default withSentryConfig(config, {
  // org and project are injected via SENTRY_ORG and SENTRY_PROJECT env variables in CI/CD workflows.
  // Do not hard-code them here to avoid mismatches between build and deployment.

  // Suppress all logs from SentryWebpackPlugin during local builds. In CI, logs are enabled for troubleshooting.
  silent: !process.env.CI,
  // Upload a larger set of source maps for prettier stack traces (increases build time)
  widenClientFileUpload: true,
  release: {
    name: getStaffRelease(),
  },
  // Tags our own code, so thirdPartyErrorFilterIntegration does not drop every error.
  applicationKey: SENTRY_APPLICATION_KEY,
  // Route browser requests to Sentry through a Next.js rewrite to circumvent ad-blockers.
  tunnelRoute: "/monitoring",
  // Disable sourcemaps because we use nextjs configuration for it
  sourcemaps: {
    disable: true,
  },
});
