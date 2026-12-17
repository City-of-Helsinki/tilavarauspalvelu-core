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

describe("AllocationPageContent", () => {
  it("orders the headings of the applicant column without a skipped level", () => {
    render(
      <MockedProvider mocks={[]}>
        <AllocationPageContent
          applicationSections={[]}
          reservationUnit={{ pk: 1 }}
          refetchApplicationEvents={vi.fn()}
          applicationRoundStatus={ApplicationRoundStatusChoice.InAllocation}
          relatedAllocations={[]}
        />
      </MockedProvider>
    );

    const headingList = screen.getAllByRole("heading").map((heading) => `${heading.tagName} ${heading.textContent}`);
    expect(headingList).toEqual([
      "H2 allocation:inAllocationHeader",
      "H2 allocation:allocatedHeader",
      "H3 allocation:partiallyAllocatedHeader",
      "H3 allocation:allocatedApplicants",
      "H3 allocation:declinedApplicants",
    ]);
  });
});
