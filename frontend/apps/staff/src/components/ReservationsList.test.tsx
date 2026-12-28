import React from "react";
import { render } from "@testing-library/react";
import { addDays } from "date-fns";
import { describe, test, expect } from "vitest";
import { formatDate } from "ui/src/modules/date-utils";
import { ReservationList } from "./ReservationsList";

const today = new Date();

describe("ReservationsList", () => {
  test("Render reservations list", async () => {
    const itemList = [
      {
        date: new Date(),
        startTime: "19:00",
        endTime: "20:00",
      },
    ];

    const screen = render(<ReservationList items={itemList} />);

    const dstring = formatDate(today);
    expect(await screen.findByText(/19:00/)).toBeInTheDocument();
    expect(await screen.findByText(/20:00/)).toBeInTheDocument();
    expect(await screen.findByText(new RegExp(dstring))).toBeInTheDocument();
  });

  test("Render reservations list", async () => {
    const N_DAYS = 5;
    const itemList = Array.from({ length: N_DAYS }).map((_, i) => ({
      date: addDays(new Date(), i),
      startTime: "19:00",
      endTime: "20:00",
    }));

    const screen = render(<ReservationList items={itemList} />);

    const dstring = formatDate(today);
    expect(await screen.findAllByText(/19:00/)).toHaveLength(N_DAYS);
    expect(await screen.findAllByText(/20:00/)).toHaveLength(N_DAYS);
    expect(await screen.findByText(new RegExp(dstring))).toBeInTheDocument();
  });

  test("Error message is translated correctly", async () => {
    const itemList = [
      {
        date: new Date(),
        error: "ApolloError: Overlapping reservations are not allowed.",
        startTime: "19:00",
        endTime: "20:00",
      },
    ];

    const screen = render(<ReservationList items={itemList} />);
    expect(await screen.findAllByText(/19:00/)).toHaveLength(1);
    expect(screen.getByText(/overlap/)).toBeInTheDocument();
  });

  test("Error message that has no translation has a default message", async () => {
    const itemList = [
      {
        date: new Date(),
        error: "failExistsOnPurpose",
        startTime: "19:00",
        endTime: "20:00",
      },
    ];

    const screen = render(<ReservationList items={itemList} />);
    expect(await screen.findAllByText(/19:00/)).toHaveLength(1);
    expect(screen.getByText(/default/)).toBeInTheDocument();
  });
});
