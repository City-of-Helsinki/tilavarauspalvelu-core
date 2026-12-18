import React from "react";
import { render, screen } from "@testing-library/react";
import { describe, test, expect, vi, beforeEach } from "vitest";
import { TrackingWrapper } from "./tracking";

const { routerEvents, routeChangeHandlerList } = vi.hoisted(() => {
  const routeChangeHandlerList: Array<() => void> = [];
  return {
    routeChangeHandlerList,
    routerEvents: {
      on: (_event: string, handler: () => void) => {
        routeChangeHandlerList.push(handler);
      },
      off: (_event: string, handler: () => void) => {
        const index = routeChangeHandlerList.indexOf(handler);
        if (index !== -1) {
          routeChangeHandlerList.splice(index, 1);
        }
      },
    },
  };
});

vi.mock("next/router", () => ({
  useRouter: () => ({ events: routerEvents }),
}));

function navigateTo(path: string) {
  window.history.pushState({}, "", path);
  for (const handler of routeChangeHandlerList) {
    handler();
  }
}

function renderWrapper(isMatomoEnabled: boolean) {
  return render(
    <TrackingWrapper isMatomoEnabled={isMatomoEnabled}>
      <div>child content</div>
    </TrackingWrapper>
  );
}

describe("TrackingWrapper", () => {
  beforeEach(() => {
    routeChangeHandlerList.length = 0;
    window._paq = [];
    window.history.pushState({}, "", "/");
  });

  test("renders its children", () => {
    renderWrapper(false);
    expect(screen.getByText("child content")).toBeInTheDocument();
  });

  test("tracks a route change with the new URL and the previous URL as referrer", () => {
    renderWrapper(true);
    navigateTo("/search");

    expect(window._paq).toEqual([
      ["setReferrerUrl", `${window.location.origin}/`],
      ["setCustomUrl", `${window.location.origin}/search`],
      ["trackPageView"],
    ]);
  });

  test("does not track a route change when matomo is disabled", () => {
    renderWrapper(false);
    navigateTo("/search");

    expect(window._paq).toEqual([]);
  });

  test("tracks a route change when matomo is enabled after the first render", () => {
    const view = renderWrapper(false);
    view.rerender(
      <TrackingWrapper isMatomoEnabled>
        <div>child content</div>
      </TrackingWrapper>
    );
    navigateTo("/search");

    expect(window._paq).toContainEqual(["trackPageView"]);
  });

  test("stops tracking when matomo is disabled", () => {
    const view = renderWrapper(true);
    view.rerender(
      <TrackingWrapper isMatomoEnabled={false}>
        <div>child content</div>
      </TrackingWrapper>
    );
    navigateTo("/search");

    expect(window._paq).toEqual([]);
  });
});
