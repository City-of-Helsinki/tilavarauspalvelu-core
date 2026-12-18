import React from "react";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ApplicationSectionSummary } from "./ApplicationSectionSummary";

vi.mock("next-i18next/pages", async (importOriginal) => ({
  ...(await importOriginal<Record<string, unknown>>()),
  useTranslation: () => ({
    t: (str: string, args: unknown) => `${str}${args ? " " + JSON.stringify(args) : ""}`,
    i18n: { language: "fi" },
  }),
  Trans: ({ i18nKey, values }: { i18nKey: string; values?: Record<string, unknown> }) => (
    <>
      {i18nKey}
      {values ? JSON.stringify(values) : null}
    </>
  ),
}));

type SectionOverrides = Partial<{
  begin: string;
  end: string;
  appliedReservationsPerWeek: number;
  minDuration: number;
}>;

function createApplicationSection(overrides: SectionOverrides = {}) {
  return {
    begin: "1.5.2080",
    end: "1.6.2080",
    appliedReservationsPerWeek: 2,
    minDuration: 45 * 60,
    maxDuration: 90 * 60,
    numPersons: 10,
    ...overrides,
  };
}

function weeklyDurationText(duration: string): string {
  return `applicationSectionSummary:weeklyDurationSummary${JSON.stringify({ duration })}`;
}

describe("ApplicationSectionSummary", () => {
  it("shows the total duration of the reservations in one week", () => {
    render(<ApplicationSectionSummary applicationSection={createApplicationSection()} name="Test" />);

    // 2 reservations of at least 45 minutes each give 1 hour 30 minutes in one week.
    expect(
      screen.getByText(weeklyDurationText('common:hour {"count":1} common:minute {"count":30}'))
    ).toBeInTheDocument();
  });

  it("does not multiply the weekly duration by the number of weeks in the season", () => {
    render(
      <ApplicationSectionSummary
        applicationSection={createApplicationSection({
          begin: "1.1.2080",
          end: "31.12.2080",
          appliedReservationsPerWeek: 3,
          minDuration: 60 * 60,
        })}
        name="Test"
      />
    );

    expect(screen.getByText(weeklyDurationText('common:hour {"count":3}'))).toBeInTheDocument();
  });

  it.each([3, 4] as const)("shows the title as a heading of level %i", (level) => {
    render(
      <ApplicationSectionSummary applicationSection={createApplicationSection()} name="Test" headingLevel={level} />
    );

    expect(screen.getByRole("heading", { name: "applicationSectionSummary:title", level })).toBeInTheDocument();
  });
});
