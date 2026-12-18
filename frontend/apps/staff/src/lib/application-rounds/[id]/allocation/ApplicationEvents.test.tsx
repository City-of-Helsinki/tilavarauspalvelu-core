import React from "react";
import { MockedProvider } from "@apollo/client/testing";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ApplicationRoundStatusChoice } from "@gql/gql-types";
import { AllocationPageContent } from "./ApplicationEvents";

vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams(),
}));

vi.mock("next/router", () => ({
  useRouter: () => ({
    replace: vi.fn(),
    query: { id: "1" },
    pathname: "/application-rounds/[id]/allocation",
  }),
}));

function renderContent({ isLoading = false }: { isLoading?: boolean } = {}) {
  return render(
    <MockedProvider mocks={[]}>
      <AllocationPageContent
        applicationSections={[]}
        reservationUnit={{ pk: 1 }}
        refetchApplicationEvents={vi.fn()}
        applicationRoundStatus={ApplicationRoundStatusChoice.InAllocation}
        relatedAllocations={[]}
        isLoading={isLoading}
      />
    </MockedProvider>
  );
}

describe("AllocationPageContent", () => {
  it("orders the headings of the columns without a skipped level", () => {
    renderContent();

    const headingList = screen.getAllByRole("heading").map((heading) => `${heading.tagName} ${heading.textContent}`);
    expect(headingList).toEqual([
      "H2 allocation:inAllocationHeader",
      "H2 allocation:allocatedHeader",
      "H3 allocation:partiallyAllocatedHeader",
      "H3 allocation:allocatedApplicants",
      "H3 allocation:declinedApplicants",
      "H2 allocation:form.legend",
    ]);
  });

  it("covers the old content with a spinner while another reservation unit loads", () => {
    renderContent({ isLoading: true });

    expect(screen.getByText("allocation:loadingReservationUnit")).toBeInTheDocument();
    // The old content takes no input, so no one can act on the cards of the old reservation unit.
    expect(screen.getByRole("grid", { hidden: true }).closest("[inert]")).not.toBeNull();
  });

  it("shows the content without a cover when the data is up to date", () => {
    renderContent();

    expect(screen.queryByText("allocation:loadingReservationUnit")).not.toBeInTheDocument();
    expect(screen.getByRole("grid").closest("[inert]")).toBeNull();
  });
});
