import { availableParallelism } from "node:os";
import { join } from "node:path";
import * as url from "node:url";
import type { NextConfig } from "next";
import { withSentryConfig } from "@sentry/nextjs/config";
import { CSP_HEADER } from "ui/src/modules/baseUtils";
import { SENTRY_APPLICATION_KEY, getCustomerRelease } from "@/modules/baseUtils";
import i18nconfig from "./next-i18next.config.cjs";
import { env } from "./src/env.mjs";

// next-i18next finds a config file that is not .js only through this. The config is CommonJS, because next-i18next does not support ESM.
process.env.I18NEXT_DEFAULT_CONFIG_PATH = "./next-i18next.config.cjs";

const ROOT_PATH = url.fileURLToPath(new URL(".", import.meta.url));
const HDS_COOKIE_CONSENT_IMPORT = "hds-core/lib/components/cookie-consent/cookieConsent";
const HDS_COOKIE_CONSENT_TARGET = "hds-core/lib/components/cookie-consent/cookieConsent.ts";

// NEXT_BUILD_CPUS limits the build workers. The default count uses os.cpus(), which ignores container CPU limits,
// so a memory limited container can run out of memory.
const envCores = Number(process.env.NEXT_BUILD_CPUS);
const numberOfCores = envCores > 0 ? envCores : availableParallelism();

const { i18n } = i18nconfig;

const nextConfig: NextConfig = {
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
  output: "standalone",
  // The monorepo root, so that the trace includes the shared packages.
  outputFileTracingRoot: join(ROOT_PATH, "../../"),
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
  i18n,
  basePath: env.NEXT_PUBLIC_BASE_URL,
  // eslint-disable-next-line require-await
  async redirects() {
    return [
      {
        // Old search url
        source: "/search/single",
        destination: "/search",
        permanent: true,
      },
    ];
  },
  // eslint-disable-next-line require-await
  async rewrites() {
    return [
      {
        // webstore callback
        source: "/reservation/cancel",
        destination: "/callbacks/webstore/cancel",
      },
      {
        // webstore callback
        source: "/success",
        destination: "/callbacks/webstore/success",
      },
      {
        source: "/reservation/confirmation/:id",
        destination: "/reservations/:id/confirmation",
      },
      {
        source: "/applications/:id/view/:reservationId/cancel",
        destination: "/reservations/:reservationId/cancel",
      },
      {
        source: "/applications/:id/reservations/:reservationId/cancel",
        destination: "/reservations/:reservationId/cancel",
      },
      // healthcheck should be a simple 200 response with no resource loading
      {
        source: "/healthcheck",
        destination: "/api/healthcheck",
      },
    ];
  },
  // oxlint-disable-next-line require-await
  async headers() {
    // path-to-regexp matches the base path in an unexpected way, so "/" is listed on its own.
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
  // The Sentry upload options do not control all chunk source maps, so Next.js makes them.
  productionBrowserSourceMaps: env.SENTRY_CREATE_RELEASE,
  compiler: {
    styledComponents: {
      ssr: true,
      displayName: true,
    },
  },
};

export default withSentryConfig(nextConfig, {
  // org and project are injected via SENTRY_ORG and SENTRY_PROJECT env variables in CI/CD workflows.
  // Do not hard-code them here to avoid mismatches between build and deployment.

  // Suppress all logs from SentryWebpackPlugin during local builds. In CI, logs are enabled for troubleshooting.
  silent: !process.env.CI,
  // For all available options, see:
  // https://docs.sentry.io/platforms/javascript/guides/nextjs/manual-setup/
  // Upload a larger set of source maps for prettier stack traces (increases build time)
  widenClientFileUpload: true,
  release: {
    name: getCustomerRelease(),
  },
  // Tags our own code, so thirdPartyErrorFilterIntegration does not drop every error.
  applicationKey: SENTRY_APPLICATION_KEY,
  // Route browser requests to Sentry through a Next.js rewrite to circumvent ad-blockers.
  tunnelRoute: "/monitoring",
  // Next.js makes the source maps. See productionBrowserSourceMaps.
  sourcemaps: {
    disable: true,
  },
});
