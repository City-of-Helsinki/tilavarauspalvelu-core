import React from "react";
import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Calendar } from "./Calendar";

function renderWeekCalendar(begin: Date) {
  return render(<Calendar events={[]} begin={begin} eventStyleGetter={() => ({ style: {} })} viewType="week" />);
}

function getFirstGutterHour(container: HTMLElement): string | null | undefined {
  return container.querySelector(".rbc-time-gutter .rbc-label")?.textContent;
}

describe("Calendar", () => {
  it.each([
    ["a normal day", new Date(2026, 9, 21, 12)],
    ["the day summer time ends", new Date(2026, 9, 25, 12)],
    ["the day summer time starts", new Date(2027, 2, 28, 12)],
  ])("starts the day at 6 on %s", (_, begin) => {
    const { container } = renderWeekCalendar(begin);
    expect(getFirstGutterHour(container)).toBe("6");
  });
});
