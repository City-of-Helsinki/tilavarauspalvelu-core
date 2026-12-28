import React from "react";
import type { ReactNode } from "react";
import { MockedProvider } from "@apollo/client/testing";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { GraphQLError } from "graphql";
import { describe, expect, test, vi } from "vitest";
import type { MockedResponse } from "@apollo/client/testing";
import { createNodeId } from "ui/src/modules/helpers";
import {
  BannerNotificationLevel,
  BannerNotificationPageDocument,
  BannerNotificationState,
  BannerNotificationTarget,
  BannerNotificationUpdateDocument,
} from "@gql/gql-types";
import Page from "@/pages/notifications/[id]";

vi.mock("next/router", () => ({
  useRouter: () => ({ push: vi.fn() }),
}));

vi.mock("@/components/AuthorizationChecker", () => ({
  AuthorizationChecker: ({ children }: Readonly<{ children: ReactNode }>) => children,
}));

const mockErrorToast = vi.fn();
vi.mock("ui/src/components/toast", () => ({
  errorToast: (...args: unknown[]) => mockErrorToast(...args),
  successToast: vi.fn(),
}));

const PK = 5;
const DAY_MS = 24 * 60 * 60 * 1000;

// The end date is in the past. A draft accepts it and a published notification does not.
const pastNotification = {
  __typename: "BannerNotificationNode",
  id: createNodeId("BannerNotificationNode", PK),
  pk: PK,
  level: BannerNotificationLevel.Normal,
  activeFrom: new Date(Date.now() - 3 * DAY_MS).toISOString(),
  activeUntil: new Date(Date.now() - 2 * DAY_MS).toISOString(),
  messageFi: "<p>Huoltokatko</p>",
  messageEn: "",
  messageSv: "",
  name: "Huoltokatko",
  target: BannerNotificationTarget.All,
  draft: true,
  state: BannerNotificationState.Draft,
};

const mocks: MockedResponse[] = [
  {
    request: { query: BannerNotificationPageDocument, variables: { id: pastNotification.id } },
    result: { data: { bannerNotification: pastNotification } },
  },
  {
    request: { query: BannerNotificationUpdateDocument },
    variableMatcher: () => true,
    result: { errors: [new GraphQLError("Error")] },
  },
];

// HDS shows a field error in an element with the id of the input and an "-error" postfix.
function hasEndDateError(): boolean {
  return document.querySelector("#notification-active-until-error") != null;
}

describe("notification page", () => {
  test("checks the dates of a published notification after a failed draft save", async () => {
    const user = userEvent.setup();
    render(
      <MockedProvider mocks={mocks}>
        <Page pk={PK} />
      </MockedProvider>
    );

    await user.click(await screen.findByTestId("Notification__Page--save-draft-button"));
    await waitFor(() => expect(mockErrorToast).toHaveBeenCalled());
    expect(hasEndDateError()).toBe(false);

    await user.click(screen.getByTestId("Notification__Page--publish-button"));
    await waitFor(() => expect(hasEndDateError()).toBe(true));
  });
});
