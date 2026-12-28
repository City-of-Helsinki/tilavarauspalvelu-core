import { render } from "@testing-library/react";
import { vi, describe, test, expect, afterEach, beforeEach } from "vitest";
import { ApplicationRoundStatusChoice } from "@gql/gql-types";
import RecurringLander from "@/pages/recurring";
import { createMockApplicationRound } from "@test/application-round.mocks";

beforeEach(() => {
  vi.useFakeTimers({
    now: new Date(2024, 0, 1, 0, 0, 0),
  });
});
afterEach(() => {
  vi.runOnlyPendingTimers();
  vi.useRealTimers();
});

describe("RecurringLander", () => {
  test("should render empty recurring lander page", () => {
    const view = render(<RecurringLander applicationRounds={[]} />);
    const title = view.getByRole("heading", {
      name: "recurringLander:heading",
    });
    expect(title).toBeInTheDocument();
    expect(view.getByText("recurringLander:subHeading")).toBeInTheDocument();
    const activeRounds = view.getByRole("heading", {
      name: "recurringLander:roundHeadings.active",
    });
    expect(activeRounds).toBeInTheDocument();
    expect(view.getByText("recurringLander:noRounds")).toBeInTheDocument();
    expect(view.queryByText("recurringLander:roundHeadings.pending")).not.toBeInTheDocument();
    expect(view.queryByText("recurringLander:roundHeadings.past")).not.toBeInTheDocument();
  });

  test("should render recurring lander with only active roudns", () => {
    const roundList = [
      createMockApplicationRound({
        pk: 1,
        applicationPeriod: { beginsAt: new Date("2024-04-01"), endsAt: new Date("2024-05-01") },
        status: ApplicationRoundStatusChoice.Open,
      }),
      createMockApplicationRound({
        pk: 2,
        applicationPeriod: { beginsAt: new Date("2024-01-01"), endsAt: new Date("2024-02-01") },
        status: ApplicationRoundStatusChoice.Open,
      }),
      createMockApplicationRound({
        pk: 3,
        applicationPeriod: { beginsAt: new Date("2024-02-01"), endsAt: new Date("2024-03-01") },
        status: ApplicationRoundStatusChoice.Open,
      }),
    ];
    const view = render(<RecurringLander applicationRounds={roundList} />);
    expect(view.getByRole("heading", { name: "recurringLander:heading" })).toBeInTheDocument();
    expect(view.getByText("recurringLander:subHeading")).toBeInTheDocument();
    expect(
      view.getByRole("heading", {
        name: "recurringLander:roundHeadings.active",
      })
    ).toBeInTheDocument();
    expect(view.queryByText("recurringLander:noRounds")).not.toBeInTheDocument();
    expect(view.queryByText("recurringLander:roundHeadings.pending")).not.toBeInTheDocument();
    expect(view.queryByText("recurringLander:roundHeadings.past")).not.toBeInTheDocument();

    const startLinkList = view.queryAllByRole("link", {
      name: "applicationRound:startNewApplication",
    });
    expect(startLinkList).toHaveLength(3);
    const criteriaLinkList = view.queryAllByRole("link", {
      name: "applicationRound:card.criteria",
    });
    expect(criteriaLinkList).toHaveLength(3);
  });

  test("should render recurring lander with one of each status", () => {
    const roundList = [
      createMockApplicationRound({
        pk: 1,
        applicationPeriod: { beginsAt: new Date("2024-04-01"), endsAt: new Date("2024-05-01") },
        status: ApplicationRoundStatusChoice.Upcoming,
      }),
      createMockApplicationRound({
        pk: 2,
        applicationPeriod: { beginsAt: new Date("2024-01-01"), endsAt: new Date("2024-02-01") },
        status: ApplicationRoundStatusChoice.Handled,
      }),
      createMockApplicationRound({
        pk: 3,
        applicationPeriod: { beginsAt: new Date("2024-02-01"), endsAt: new Date("2024-03-01") },
        status: ApplicationRoundStatusChoice.Open,
      }),
    ];
    const view = render(<RecurringLander applicationRounds={roundList} />);
    expect(view.getByRole("heading", { name: "recurringLander:heading" })).toBeInTheDocument();
    expect(view.getByText("recurringLander:subHeading")).toBeInTheDocument();
    expect(
      view.getByRole("heading", {
        name: "recurringLander:roundHeadings.active",
      })
    ).toBeInTheDocument();
    expect(view.queryByText("recurringLander:noRounds")).not.toBeInTheDocument();
    expect(view.queryByText("recurringLander:roundHeadings.pending")).toBeInTheDocument();
    expect(view.queryByText("recurringLander:roundHeadings.past")).toBeInTheDocument();

    const startLinkList = view.queryAllByRole("link", {
      name: "applicationRound:startNewApplication",
    });
    expect(startLinkList).toHaveLength(1);
    const criteriaLinkList = view.queryAllByRole("link", {
      name: "applicationRound:card.criteria",
    });
    expect(criteriaLinkList).toHaveLength(3);
  });

  test.todo("should render recurring lander with only upcoming rounds");
  test.todo("should render recurring lander with only past rounds");
});
