import React from "react";
import { render, screen } from "@testing-library/react";
import { describe, expect, test, vi } from "vitest";
import { Toolbar } from "./Toolbar";

function renderToolbar(view: string) {
  return render(<Toolbar onNavigate={vi.fn()} onView={vi.fn()} view={view} date={new Date(2020, 5, 10)} />);
}

describe("Toolbar", () => {
  test("shows the days of the week in the week view", () => {
    renderToolbar("week");
    expect(screen.getByText(/^8\..*14\.6\.2020$/)).toBeInTheDocument();
  });

  test("shows the day in the day view", () => {
    renderToolbar("day");
    expect(screen.getByText(/10\.6/)).toBeInTheDocument();
  });
});
