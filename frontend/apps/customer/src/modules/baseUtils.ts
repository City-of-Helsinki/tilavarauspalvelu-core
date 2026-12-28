// @ts-check
import { getReleaseVersion, getVersion as gitVersion } from "ui/src/modules/baseUtils";
import { env } from "../env.mjs";

/// Marks our own code in the browser bundle for thirdPartyErrorFilterIntegration.
/// The build and the client init must use the same value, so do not read it from the env.
export const SENTRY_APPLICATION_KEY = "varaamo-customer";

/** The version string from the git branch name or commit. */
export function getVersion() {
  return gitVersion(env.NEXT_PUBLIC_SOURCE_BRANCH_NAME, env.NEXT_PUBLIC_SOURCE_VERSION);
}

/** The Sentry release name of the customer app, in the format "app@version". */
export function getCustomerRelease() {
  // Use SENTRY_PROJECT for consistency with Sentry config and runtime
  const app = env.SENTRY_PROJECT || "tilavarauspalvelu-customer-ui";
  const version = getReleaseVersion(env.NEXT_PUBLIC_SOURCE_BRANCH_NAME, env.NEXT_PUBLIC_SOURCE_VERSION);
  return `${app}@${version}`;
}
