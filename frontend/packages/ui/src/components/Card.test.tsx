import React from "react";
import { render, screen } from "@testing-library/react";
import { describe, expect, test } from "vitest";
import { Card } from "./Card";

describe("Card", () => {
  test("links the heading once for keyboard and screen reader users", () => {
    const view = render(<Card heading="Room" link="/reservation-unit/1" imageSrc="/room.jpg" />);

    const headingLink = screen.getByRole("link", { name: "Room" });
    expect(headingLink).toHaveAttribute("href", "/reservation-unit/1");
    expect(headingLink).not.toHaveAttribute("tabindex");
    expect(screen.getAllByRole("link")).toHaveLength(1);

    const imageLink = view.container.querySelector(".card__image a");
    expect(imageLink).toHaveAttribute("tabindex", "-1");
    expect(imageLink).toHaveAttribute("aria-hidden", "true");
  });
});
