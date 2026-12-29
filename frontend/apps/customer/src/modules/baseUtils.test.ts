// eslint-disable require-await, @typescript-eslint/no-explicit-any
import { describe, expect, it, vi } from "vitest";

async function withMockedEnv(env: Record<string, any>, callback: (utils: any) => Promise<void>) {
  vi.resetModules();
  vi.doMock("../env.mjs", () => ({ env }));
  // vi.doMock affects only modules imported after it, so import baseUtils here with the current mocked env.
  const utils = await import("./baseUtils");
  await callback(utils);
}

describe("getCustomerRelease", () => {
  it("returns correct app version string", async () => {
    // Default app name, branch name present
    await withMockedEnv(
      {
        NEXT_PUBLIC_SOURCE_BRANCH_NAME: "feature-branch",
        NEXT_PUBLIC_SOURCE_VERSION: "abcdef12",
      },
      async ({ getCustomerRelease }) => {
        expect(getCustomerRelease()).toBe("tilavarauspalvelu-customer-ui@feature-branch");
      }
    );

    // Default app name, only version present
    await withMockedEnv(
      {
        NEXT_PUBLIC_SOURCE_BRANCH_NAME: undefined,
        NEXT_PUBLIC_SOURCE_VERSION: "12345678deadbeef",
      },
      async ({ getCustomerRelease }) => {
        expect(getCustomerRelease()).toBe("tilavarauspalvelu-customer-ui@12345678");
      }
    );

    // Default app name, neither branch nor version present
    await withMockedEnv(
      {
        NEXT_PUBLIC_SOURCE_BRANCH_NAME: undefined,
        NEXT_PUBLIC_SOURCE_VERSION: undefined,
      },
      async ({ getCustomerRelease }) => {
        expect(getCustomerRelease()).toBe("tilavarauspalvelu-customer-ui@local");
      }
    );
  });

  it("uses Sentry project override if set", async () => {
    await withMockedEnv(
      {
        SENTRY_PROJECT: "custom-sentry-project",
        NEXT_PUBLIC_SOURCE_BRANCH_NAME: "main",
        NEXT_PUBLIC_SOURCE_VERSION: "abcdef12",
      },
      async ({ getCustomerRelease }) => {
        expect(getCustomerRelease()).toBe("custom-sentry-project@abcdef12");
      }
    );
  });

  it("replaces '/' with '-' in version string", async () => {
    await withMockedEnv(
      {
        NEXT_PUBLIC_SOURCE_BRANCH_NAME: "feature/with/slash",
        NEXT_PUBLIC_SOURCE_VERSION: "abcdef12",
      },
      async ({ getCustomerRelease }) => {
        expect(getCustomerRelease()).toBe("tilavarauspalvelu-customer-ui@feature-with-slash");
      }
    );
    await withMockedEnv(
      {
        SENTRY_PROJECT: "custom-sentry-project",
        NEXT_PUBLIC_SOURCE_BRANCH_NAME: "release/2026/05",
        NEXT_PUBLIC_SOURCE_VERSION: "abcdef12",
      },
      async ({ getCustomerRelease }) => {
        expect(getCustomerRelease()).toBe("custom-sentry-project@release-2026-05");
      }
    );
  });
});
