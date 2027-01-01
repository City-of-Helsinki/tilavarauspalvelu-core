import React from "react";
import { InMemoryCache } from "@apollo/client";
import { MockedProvider } from "@apollo/client/testing";
import { relayStylePagination } from "@apollo/client/utilities";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { GraphQLError } from "graphql";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { MockedResponse } from "@apollo/client/testing";
import { RejectedOccurrencesDocument, RejectionReadinessChoice, ReserveeType, Weekday } from "@gql/gql-types";
import type { RejectedOccurrencesTableElementFragment } from "@gql/gql-types";
import { RejectedOccurrencesDataLoader } from "./RejectedOccurrencesDataLoader";

vi.mock("next-i18next/pages", () => ({
  useTranslation: () => ({
    t: (key: string) => key,
  }),
}));

vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams(),
}));

vi.mock("next/router", () => ({
  useRouter: () => ({ push: vi.fn(), asPath: "/" }),
}));

const mockErrorToast = vi.fn();
vi.mock("ui/src/components/toast", () => ({
  errorToast: (...args: unknown[]) => mockErrorToast(...args),
}));

vi.mock("@ui/modules/apollo/helpers", () => ({
  getPermissionErrors: () => [],
}));

function createRejectedOccurrence(
  overrides: Partial<RejectedOccurrencesTableElementFragment> = {}
): RejectedOccurrencesTableElementFragment {
  return {
    id: "rejected-occurrence-1",
    pk: 1,
    beginDatetime: "2024-06-15T09:00:00Z",
    endDatetime: "2024-06-15T10:00:00Z",
    rejectionReason: RejectionReadinessChoice.ReservationUnitClosed,
    reservationSeries: {
      id: "reservation-series-1",
      allocatedTimeSlot: {
        id: "allocated-time-slot-1",
        pk: 1,
        dayOfTheWeek: Weekday.Saturday,
        beginTime: "12:00:00",
        endTime: "13:00:00",
        reservationUnitOption: {
          id: "reservation-unit-option-1",
          applicationSection: {
            id: "application-section-1",
            name: "Section Name",
            application: {
              id: "application-1",
              pk: 100,
              applicantType: ReserveeType.Individual,
              contactPersonFirstName: "Applicant",
              contactPersonLastName: "Name",
              organisationName: "",
            },
          },
          reservationUnit: {
            id: "reservation-unit-1",
            nameFi: "Reservation Unit Name",
            pk: 1,
            unit: { id: "unit-1", nameFi: "Unit Name" },
          },
        },
      },
      reservations: [],
    },
    ...overrides,
  };
}

function listMock(
  rejectedOccurrenceList: RejectedOccurrencesTableElementFragment[],
  totalCount: number,
  { hasNextPage = false }: Readonly<{ hasNextPage?: boolean }> = {}
): MockedResponse {
  return {
    request: { query: RejectedOccurrencesDocument },
    variableMatcher: () => true,
    result: {
      data: {
        rejectedOccurrences: {
          __typename: "RejectedOccurrenceNodeConnection",
          edges: rejectedOccurrenceList.map((rejectedOccurrence) => ({
            __typename: "RejectedOccurrenceNodeEdge",
            node: { __typename: "RejectedOccurrenceNode", ...rejectedOccurrence },
          })),
          pageInfo: {
            __typename: "PageInfo",
            endCursor: "cursor-1",
            hasNextPage,
          },
          totalCount,
        },
      },
    },
  };
}

function errorMock(): MockedResponse {
  return {
    request: { query: RejectedOccurrencesDocument },
    variableMatcher: () => true,
    result: { errors: [new GraphQLError("Error")] },
  };
}

// Mirrors the `rejectedOccurrences` merge policy from src/modules/apolloClient.ts so
// fetchMore pagination behaves the same way in tests as it does in the app.
function createCache(): InMemoryCache {
  return new InMemoryCache({
    typePolicies: {
      Query: {
        fields: {
          rejectedOccurrences: relayStylePagination(),
        },
      },
    },
  });
}

function renderLoader(mocks: MockedResponse[]) {
  return render(
    <MockedProvider mocks={mocks} cache={createCache()}>
      <RejectedOccurrencesDataLoader applicationRoundPk={1} unitOptions={[]} />
    </MockedProvider>
  );
}

beforeEach(() => {
  mockErrorToast.mockReset();
});

describe("RejectedOccurrencesDataLoader", () => {
  it("shows the loading spinner until the query resolves", () => {
    renderLoader([listMock([createRejectedOccurrence()], 1)]);
    expect(screen.queryByTestId("hds-table-sorting-header-applicant")).not.toBeInTheDocument();
  });

  it("renders the rejected occurrences table once the query resolves", async () => {
    renderLoader([listMock([createRejectedOccurrence()], 1)]);
    expect(await screen.findByTestId("hds-table-sorting-header-applicant")).toBeInTheDocument();
  });

  it("shows the empty state when there are no rejected occurrences", async () => {
    renderLoader([listMock([], 0)]);
    expect(await screen.findByText("common:noFilteredResults")).toBeInTheDocument();
  });

  it("shows an error toast when the query returns a GraphQL error", async () => {
    renderLoader([errorMock()]);
    await waitFor(() =>
      expect(mockErrorToast).toHaveBeenCalledWith({
        text: "errors:errorFetchingData",
      })
    );
  });

  it("shows the More button when there are more results, and fetches the next page on click", async () => {
    const user = userEvent.setup();
    const secondPageMatcher = vi.fn().mockReturnValue(true);
    renderLoader([
      listMock([createRejectedOccurrence({ pk: 1, id: "rejected-occurrence-1" })], 2, { hasNextPage: true }),
      {
        ...listMock([createRejectedOccurrence({ pk: 2, id: "rejected-occurrence-2" })], 2),
        variableMatcher: secondPageMatcher,
      },
    ]);

    expect(await screen.findByTestId("hds-table-sorting-header-applicant")).toBeInTheDocument();
    const moreButton = screen.getByRole("button", { name: "common:showMore" });
    expect(moreButton).toBeInTheDocument();

    await user.click(moreButton);

    // The next page uses the cursor of the first page.
    await waitFor(() => {
      expect(secondPageMatcher).toHaveBeenCalledWith(expect.objectContaining({ after: "cursor-1" }));
    });
  });

  it("shows the all-results message when every rejected occurrence has been loaded", async () => {
    renderLoader([listMock([createRejectedOccurrence()], 1, { hasNextPage: false })]);
    expect(await screen.findByText("translation:paging.allResults")).toBeInTheDocument();
  });
});
