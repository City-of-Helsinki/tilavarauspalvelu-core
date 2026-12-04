import React from "react";
import { useForm } from "react-hook-form";
import { render } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, test } from "vitest";
import { ControlledNumberInput } from "./ControlledNumberInput";

type FormValues = { amount: number | null };

function NumberInputForm({ integerOnly, min }: Readonly<{ integerOnly?: boolean; min?: number }>) {
  const { control } = useForm<FormValues>({ defaultValues: { amount: null } });
  return <ControlledNumberInput control={control} name="amount" label="Amount" integerOnly={integerOnly} min={min} />;
}

function renderInput(props: { integerOnly?: boolean; min?: number } = {}) {
  const view = render(<NumberInputForm integerOnly={props.integerOnly} min={props.min} />);
  return { input: view.getByRole("spinbutton", { name: "Amount" }), user: userEvent.setup() };
}

describe("ControlledNumberInput", () => {
  test("integerOnly blocks the keys that type a non-integer", async () => {
    const { input, user } = renderInput({ integerOnly: true, min: 1 });
    await user.type(input, "-2.5e3");
    expect(input).toHaveValue(253);
  });

  test.for(["2.5", "2,5", "-3", "1e3", "abc", " 12 "])("integerOnly blocks a paste of %s", async (text) => {
    const { input, user } = renderInput({ integerOnly: true, min: 1 });
    await user.click(input);
    await user.paste(text);
    expect(input).toHaveValue(null);
  });

  test("integerOnly allows a paste of a whole number", async () => {
    const { input, user } = renderInput({ integerOnly: true, min: 1 });
    await user.click(input);
    await user.paste("12");
    expect(input).toHaveValue(12);
  });

  test("integerOnly allows a paste of a negative number if min is negative", async () => {
    const { input, user } = renderInput({ integerOnly: true, min: -10 });
    await user.click(input);
    await user.paste("-3");
    expect(input).toHaveValue(-3);
  });

  test("without integerOnly a paste of a decimal number is allowed", async () => {
    const { input, user } = renderInput();
    await user.click(input);
    await user.paste("2.5");
    expect(input).toHaveValue(2.5);
  });
});
