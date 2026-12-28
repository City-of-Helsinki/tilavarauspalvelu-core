import { renderHook, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, test, vi } from "vitest";
import { useToastIfQueryParam } from "./useToastIfQueryParam";

const mockReplace = vi.fn(() => Promise.resolve(true));
const mockRouter = {
  pathname: "/reservations/[id]",
  query: {} as Record<string, string | string[]>,
  replace: mockReplace,
};
vi.mock("next/router", () => ({
  useRouter: () => mockRouter,
}));

const mockToast = vi.fn();
vi.mock("../components/toast", () => ({
  toast: (...args: unknown[]) => mockToast(...args),
}));

beforeEach(() => {
  mockReplace.mockClear();
  mockToast.mockReset();
});

describe("useToastIfQueryParam", () => {
  test("removes only the toast key and keeps a repeated param", async () => {
    mockRouter.query = { id: "5", tag: ["a", "b"], deleted: "true" };
    renderHook(() => useToastIfQueryParam({ key: "deleted", message: "Poistettu" }));

    await waitFor(() => expect(mockReplace).toHaveBeenCalledTimes(1));
    expect(mockToast).toHaveBeenCalledWith(expect.objectContaining({ text: "Poistettu" }));
    expect(mockReplace).toHaveBeenCalledWith(
      { pathname: "/reservations/[id]", query: { id: "5", tag: ["a", "b"] } },
      undefined,
      { shallow: true, scroll: false }
    );
  });

  test("shows no toast without the key", () => {
    mockRouter.query = { id: "5" };
    renderHook(() => useToastIfQueryParam({ key: ["deleted", "pk"], message: "Poistettu" }));

    expect(mockToast).not.toHaveBeenCalled();
    expect(mockReplace).not.toHaveBeenCalled();
  });
});
