import { ApolloLink, Observable, execute, gql } from "@apollo/client";
import { beforeEach, describe, expect, test, vi } from "vitest";
import type { FetchResult } from "@apollo/client";
import { CsrfTokenNotFound } from "../errors";
import { errorLink } from "./helpers";
import type { ExpectedErrorContext } from "./helpers";

const mockCaptureMessage = vi.fn();
vi.mock("@sentry/nextjs", () => ({ captureMessage: (...args: unknown[]) => mockCaptureMessage(...args) }));

const QUERY = gql`
  query FilterOptions {
    unitGroups {
      edges {
        node {
          id
        }
      }
    }
  }
`;

function createErrorResult(errorCode: string): FetchResult {
  return {
    data: null,
    errors: [{ message: "Denied", path: ["unitGroups"], extensions: { error_code: errorCode } }],
  };
}

/// The result of a mutation that the backend rejected with one validation code.
function createValidationErrorResult(validationCode: string): FetchResult {
  return {
    data: null,
    errors: [
      {
        message: "Mutation was unsuccessful.",
        path: ["createReservation"],
        extensions: {
          code: "MUTATION_VALIDATION_ERROR",
          errors: [{ field: "nonFieldErrors", message: "Validation failed.", code: validationCode }],
        },
      },
    ],
  };
}

/// Runs the query through the error link. The last link gives the result, instead of a request to the backend.
function runQuery(
  result: FetchResult,
  { context, variables }: { context?: ExpectedErrorContext; variables?: Record<string, unknown> } = {}
): Promise<void> {
  const resultLink = new ApolloLink(() => Observable.of(result));
  const link = ApolloLink.from([errorLink, resultLink]);
  return new Promise((resolve) => {
    execute(link, { query: QUERY, context, variables }).subscribe({ complete: resolve, error: () => resolve() });
  });
}

function createVariables(): Record<string, unknown> {
  return {
    textSearch: "Matti",
    input: {
      pk: 1,
      beginsAt: "2026-12-01T10:00:00+02:00",
      state: "CONFIRMED",
      isFreeOfCharge: true,
      reserveeFirstName: "Matti",
      contactPersonEmail: "matti@example.com",
      applicationSections: [
        {
          name: "Matin vuoro",
          reservationsBeginDate: "2027-01-01",
          suitableTimeRanges: [{ dayOfTheWeek: "MONDAY", beginTime: "10:00", notes: "Soita 040 123 4567" }],
        },
      ],
    },
  };
}

function getSentVariables(): unknown {
  const context = mockCaptureMessage.mock.calls[0]?.[1] as { extra: { variables: string } };
  return JSON.parse(context.extra.variables);
}

/// Runs the query through the error link. The last link fails as enchancedFetch does when the csrftoken cookie is missing.
function runQueryWithoutCsrfToken(): Promise<void> {
  const failingLink = new ApolloLink(
    () =>
      new Observable<FetchResult>((observer) => {
        observer.error(new CsrfTokenNotFound());
      })
  );
  const link = ApolloLink.from([errorLink, failingLink]);
  return new Promise((resolve) => {
    execute(link, { query: QUERY }).subscribe({ complete: resolve, error: () => resolve() });
  });
}

describe("errorLink", () => {
  beforeEach(() => {
    mockCaptureMessage.mockClear();
  });

  test("sends a permission error to Sentry", async () => {
    await runQuery(createErrorResult("FILTER_PERMISSION_DENIED"));

    expect(mockCaptureMessage).toHaveBeenCalledTimes(1);
    expect(mockCaptureMessage.mock.calls[0]?.[0]).toBe("GraphQL error: FilterOptions FILTER_PERMISSION_DENIED");
  });

  test("sends an error to Sentry in a browser without iterator helpers", async () => {
    // Safari 16.4 is a supported browser, and it has no Iterator.prototype.toArray.
    const iteratorPrototype = Object.getPrototypeOf(Object.getPrototypeOf([].keys()));
    const toArray = iteratorPrototype.toArray;
    Reflect.deleteProperty(iteratorPrototype, "toArray");
    try {
      await runQuery(createErrorResult("FILTER_PERMISSION_DENIED"));
    } finally {
      iteratorPrototype.toArray = toArray;
    }

    expect(mockCaptureMessage).toHaveBeenCalledTimes(1);
    expect(mockCaptureMessage.mock.calls[0]?.[0]).toBe("GraphQL error: FilterOptions FILTER_PERMISSION_DENIED");
  });

  test("does not send an error code that the query context expects", async () => {
    await runQuery(createErrorResult("FILTER_PERMISSION_DENIED"), {
      context: { expectedErrorCodeList: ["FILTER_PERMISSION_DENIED"] },
    });

    expect(mockCaptureMessage).not.toHaveBeenCalled();
  });

  test("sends an error code that the query context does not expect", async () => {
    await runQuery(createErrorResult("NODE_PERMISSION_DENIED"), {
      context: { expectedErrorCodeList: ["FILTER_PERMISSION_DENIED"] },
    });

    expect(mockCaptureMessage).toHaveBeenCalledTimes(1);
    expect(mockCaptureMessage.mock.calls[0]?.[0]).toBe("GraphQL error: FilterOptions NODE_PERMISSION_DENIED");
  });

  test("does not send a reservation that begins in the past", async () => {
    await runQuery(createValidationErrorResult("RESERVATION_BEGIN_IN_PAST"));

    expect(mockCaptureMessage).not.toHaveBeenCalled();
  });

  test("sends a validation code that is not expected", async () => {
    await runQuery(createValidationErrorResult("RESERVATION_DURATION_INVALID"));

    expect(mockCaptureMessage).toHaveBeenCalledTimes(1);
    expect(mockCaptureMessage.mock.calls[0]?.[0]).toBe(
      "GraphQL error: FilterOptions MUTATION_VALIDATION_ERROR,RESERVATION_DURATION_INVALID"
    );
  });

  test("masks the string values of the variables that are not on the safe list", async () => {
    await runQuery(createErrorResult("FILTER_PERMISSION_DENIED"), { variables: createVariables() });

    expect(getSentVariables()).toEqual({
      textSearch: "*****",
      input: {
        pk: 1,
        beginsAt: "2026-12-01T10:00:00+02:00",
        state: "CONFIRMED",
        isFreeOfCharge: true,
        reserveeFirstName: "*****",
        contactPersonEmail: "*****",
        applicationSections: [
          {
            name: "*****",
            reservationsBeginDate: "2027-01-01",
            suitableTimeRanges: [{ dayOfTheWeek: "MONDAY", beginTime: "10:00", notes: "*****" }],
          },
        ],
      },
    });
  });

  test("does not change the variables of the query", async () => {
    const variables = createVariables();

    await runQuery(createErrorResult("FILTER_PERMISSION_DENIED"), { variables });

    expect(mockCaptureMessage).toHaveBeenCalledTimes(1);
    expect(variables).toEqual(createVariables());
  });

  test("sends a missing csrftoken cookie as a CSRF error", async () => {
    await runQueryWithoutCsrfToken();

    expect(mockCaptureMessage).toHaveBeenCalledTimes(1);
    expect(mockCaptureMessage.mock.calls[0]?.[0]).toBe("CSRF_ERROR");
    expect(mockCaptureMessage.mock.calls[0]?.[1]).toMatchObject({
      fingerprint: ["csrf_error", "The request has no csrftoken cookie."],
    });
  });
});
