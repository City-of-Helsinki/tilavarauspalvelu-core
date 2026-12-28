import React from "react";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { AccordionWithState } from "./Accordion";

describe("Accordion", () => {
  it("keeps the heading in the accessibility tree, with the button inside it", () => {
    render(
      <AccordionWithState heading="Section name" headingLevel={3}>
        {"Content"}
      </AccordionWithState>
    );

    const heading = screen.getByRole("heading", { name: "Section name", level: 3 });
    expect(heading).toContainElement(screen.getByRole("button", { name: "Section name" }));
  });

  it("tells whether it is open", async () => {
    const user = userEvent.setup();
    render(<AccordionWithState heading="Section name">{"Content"}</AccordionWithState>);

    const button = screen.getByRole("button", { name: "Section name" });
    expect(button).toHaveAttribute("aria-expanded", "false");

    await user.click(button);

    expect(button).toHaveAttribute("aria-expanded", "true");
  });
});
