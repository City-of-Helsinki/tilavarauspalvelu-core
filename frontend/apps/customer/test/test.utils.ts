import { render, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect } from "vitest";

// The default list of vitest also fakes performance. This list leaves it out.
export const TIMERS_TO_FAKE = [
  "setTimeout",
  "clearTimeout",
  "setInterval",
  "clearInterval",
  "setImmediate",
  "clearImmediate",
  "Date",
] as const;

// HDS Select ignores an open / close toggle that comes less than 200 ms after the previous one.
// Without a wait the option is selected but the list stays open, and on the next render
// HDS moves focus back to the select button. Then the next user.type goes to the wrong element.
const HDS_SELECT_TOGGLE_DEBOUNCE_MS = 200;

async function waitForSelectToggleDebounce(openedAt: number) {
  const remaining = HDS_SELECT_TOGGLE_DEBOUNCE_MS - (Date.now() - openedAt);
  if (remaining > 0) {
    await new Promise((resolve) => setTimeout(resolve, remaining + 1));
  }
}

export async function selectOption(
  view: ReturnType<typeof render> | ReturnType<typeof within>,
  listLabel: RegExp | string,
  optionLabel: RegExp | string
) {
  const user = userEvent.setup();
  const btn = view.getByLabelText(listLabel, {
    selector: "button",
  });
  if (btn == null) {
    throw new Error("Select button not found");
  }

  expect(btn).not.toHaveAttribute("aria-disabled", "true");
  await user.click(btn);
  const openedAt = Date.now();
  // HDS shows the listbox only after the click, so there is only one even with many selects.
  const listbox = view.getByRole("listbox");
  // The translation mocks can give options the same label, so take the first match.
  const opts = within(listbox).getAllByText(optionLabel);
  const opt = opts[0];
  if (opt == null) {
    throw new Error("Option not found");
  }
  expect(opt).toBeInTheDocument();
  await waitForSelectToggleDebounce(openedAt);
  await user.click(opt);
}

/** The labels of the options an HDS select offers. Opens the list to read them, and closes it again. */
export async function getSelectOptionLabels(
  view: ReturnType<typeof render> | ReturnType<typeof within>,
  listLabel: RegExp | string
): Promise<string[]> {
  const user = userEvent.setup();
  const btn = view.getByLabelText(listLabel, {
    selector: "button",
  });
  await user.click(btn);
  const openedAt = Date.now();
  const labelList = within(view.getByRole("listbox"))
    .getAllByRole("option")
    .map((option) => option.textContent ?? "");
  await waitForSelectToggleDebounce(openedAt);
  await user.click(btn);
  // Wait out the debounce again, so the select can be opened straight after this.
  await waitForSelectToggleDebounce(Date.now());
  return labelList;
}

/** The options a select offers, by their labels, and whether each is disabled. */
export async function getSelectOptions(
  view: ReturnType<typeof render> | ReturnType<typeof within>,
  listLabel: RegExp | string
): Promise<Array<{ label: string; disabled: boolean }>> {
  const user = userEvent.setup();
  const btn = view.getByLabelText(listLabel, {
    selector: "button",
  });
  await user.click(btn);
  const openedAt = Date.now();
  const options = within(view.getByRole("listbox"))
    .getAllByRole("option")
    .map((option) => ({
      label: option.textContent ?? "",
      disabled: option.getAttribute("aria-disabled") === "true",
    }));
  await waitForSelectToggleDebounce(openedAt);
  await user.click(btn);
  // Wait out the debounce again, so the select can be opened straight after this.
  await waitForSelectToggleDebounce(Date.now());
  return options;
}

export async function selectFirstOption(
  view: ReturnType<typeof render> | ReturnType<typeof within>,
  listLabel: RegExp | string
) {
  const user = userEvent.setup();
  const btn = view.getByLabelText(listLabel, {
    selector: "button",
  });
  if (btn == null) {
    throw new Error("Select button not found");
  }

  expect(btn).not.toHaveAttribute("aria-disabled", "true");
  await user.click(btn);
  const openedAt = Date.now();
  // HDS shows the listbox only after the click, so there is only one even with many selects.
  const listbox = view.getByRole("listbox");
  const opt = within(listbox).getAllByRole("option")[0];
  if (opt == null) {
    throw new Error("Option not found");
  }
  expect(opt).toBeInTheDocument();
  await waitForSelectToggleDebounce(openedAt);
  await user.click(opt);
}

export function formatHtmlElement(e: HTMLElement): string {
  return e.textContent ?? "";
}
