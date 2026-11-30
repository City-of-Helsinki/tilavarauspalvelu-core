// @vitest-environment node
import type { IncomingMessage, ServerResponse } from "node:http";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import type { AppContext } from "next/app";
import type { NextRouter } from "next/router";
import type { CurrentUserQuery, HandlingDataQuery, ShowNotificationsListQuery } from "@gql/gql-types";
import { FeatureFlagName, UserRoleChoice } from "@gql/gql-types";

vi.hoisted(() => {
  process.env.TILAVARAUS_API_URL = "http://backend.test";
  process.env.NEXT_PUBLIC_BASE_URL = "/kasittely";
});

vi.mock("next-i18next/pages", () => ({
  appWithTranslation: <T>(component: T): T => component,
}));

const { default: MyApp } = await import("./pages/_app");
// _app casts the default export to FC, which hides getInitialProps
const { getInitialProps } = MyApp as unknown as {
  getInitialProps: (context: AppContext) => Promise<Record<string, unknown>>;
};

function createCurrentUser(): NonNullable<CurrentUserQuery["currentUser"]> {
  return {
    id: "VXNlck5vZGU6MQ==",
    pk: 1,
    username: "staff",
    firstName: "Staff",
    lastName: "User",
    email: "staff@example.com",
    isSuperuser: false,
    isAdAuthenticated: true,
    unitRoles: [],
    generalRoles: [{ id: "R2VuZXJhbFJvbGU6MQ==", permissions: [], role: UserRoleChoice.Admin }],
  };
}

const handlingData: HandlingDataQuery = { reservations: { edges: [] }, unitsAll: [] };
const notificationsData: ShowNotificationsListQuery = {
  bannerNotifications: { edges: [] },
  bannerNotificationsAll: { edges: [] },
};

type MockResponses = {
  activeFeatureFlags: Response;
};

/// Answers each GraphQL operation that _app sends, like the backend would.
function mockBackend({ activeFeatureFlags }: MockResponses): void {
  const respond = (operationName: string): Response => {
    switch (operationName) {
      case "CurrentUser":
        return Response.json({ data: { currentUser: createCurrentUser() } satisfies CurrentUserQuery });
      case "HandlingData":
        return Response.json({ data: handlingData });
      case "ShowNotificationsList":
        return Response.json({ data: notificationsData });
      case "ActiveFeatureFlags":
        return activeFeatureFlags;
      default:
        throw new Error(`Unexpected operation ${operationName}`);
    }
  };
  vi.stubGlobal(
    "fetch",
    vi.fn((_url: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
      const { operationName } = JSON.parse(String(init?.body)) as { operationName: string };
      return Promise.resolve(respond(operationName));
    })
  );
}

function createAppContext(): AppContext {
  const req = {
    url: "/kasittely",
    headers: { host: "localhost", cookie: "csrftoken=token; sessionid=session" },
  } as unknown as IncomingMessage;
  const router = { basePath: "/kasittely", pathname: "/", query: {}, asPath: "/" } as unknown as NextRouter;
  return {
    Component: () => null,
    AppTree: () => null,
    router,
    ctx: { req, res: {} as ServerResponse, pathname: "/", query: {}, asPath: "/", AppTree: () => null },
  } as unknown as AppContext;
}

describe("MyApp.getInitialProps", () => {
  beforeEach(() => {
    vi.spyOn(console, "error").mockImplementation(() => {});
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  test("returns the user and the active flags", async () => {
    mockBackend({
      activeFeatureFlags: Response.json({ data: { activeFeatureFlags: [FeatureFlagName.ExampleFlag] } }),
    });

    const props = await getInitialProps(createAppContext());

    expect(props.currentUser).toEqual(createCurrentUser());
    expect(props.activeFeatureFlagList).toEqual([FeatureFlagName.ExampleFlag]);
  });

  test("returns the user and no flags when the flags query fails", async () => {
    mockBackend({
      activeFeatureFlags: Response.json({ errors: [{ message: "Internal server error" }] }, { status: 500 }),
    });

    const props = await getInitialProps(createAppContext());

    expect(props.currentUser).toEqual(createCurrentUser());
    expect(props.handlingData).toEqual(handlingData);
    expect(props.activeFeatureFlagList).toEqual([]);
  });
});
