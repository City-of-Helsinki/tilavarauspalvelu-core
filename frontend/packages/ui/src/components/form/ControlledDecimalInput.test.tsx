import React from "react";
import { useForm, useWatch } from "react-hook-form";
import { render } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, test } from "vitest";
import { ControlledDecimalInput } from "./ControlledDecimalInput";

type FormValues = { amount: number | null };

function DecimalInputForm({ min, defaultValue = null }: Readonly<{ min?: number; defaultValue?: number | null }>) {
  const { control, reset } = useForm<FormValues>({ defaultValues: { amount: defaultValue } });
  const amount = useWatch({ control, name: "amount" });
  return (
    <>
      <ControlledDecimalInput control={control} name="amount" label="Amount" min={min} />
      {/* The value that the form gets */}
      <output aria-label="Form value">{JSON.stringify(amount)}</output>
      <button type="button" onClick={() => reset({ amount: 20.5 })}>
        Reset
      </button>
    </>
  );
}

function renderInput(props: { min?: number; defaultValue?: number | null } = {}) {
  const view = render(<DecimalInputForm min={props.min} defaultValue={props.defaultValue} />);
  return {
    view,
    input: view.getByRole("textbox", { name: "Amount" }),
    formValue: () => view.getByRole("status", { name: "Form value" }).textContent,
    user: userEvent.setup(),
  };
}

describe("ControlledDecimalInput", () => {
  test.for([
    { text: "12,5", value: "12.5" },
    { text: "5,5", value: "5.5" },
    { text: "5,05", value: "5.05" },
    { text: "12.5", value: "12.5" },
    { text: "12,", value: "12" },
    { text: ",", value: "null" },
  ])("typing $text keeps the text and gives the number $value", async ({ text, value }) => {
    const { input, formValue, user } = renderInput({ min: 0 });
    await user.type(input, text);
    expect(input).toHaveValue(text);
    expect(formValue()).toBe(value);
  });

  test("ignores the keys that do not give a decimal number", async () => {
    const { input, formValue, user } = renderInput({ min: 0 });
    await user.type(input, "-1a2e,5,6");
    expect(input).toHaveValue("12,56");
    expect(formValue()).toBe("12.56");
  });

  test("allows a minus sign if min is not set", async () => {
    const { input, formValue, user } = renderInput();
    await user.type(input, "-2,5");
    expect(formValue()).toBe("-2.5");
  });

  test("ignores a paste that is not a decimal number", async () => {
    const { input, formValue, user } = renderInput({ min: 0 });
    await user.click(input);
    await user.paste("1e3");
    expect(input).toHaveValue("");
    expect(formValue()).toBe("null");
  });

  test("trims the spaces of a pasted number", async () => {
    const { input, formValue, user } = renderInput({ min: 0 });
    await user.click(input);
    await user.paste(" 12,50 ");
    expect(input).toHaveValue("12,50");
    expect(formValue()).toBe("12.5");
  });

  test("clearing the field gives null", async () => {
    const { input, formValue, user } = renderInput({ min: 0, defaultValue: 30 });
    await user.clear(input);
    expect(formValue()).toBe("null");
  });

  test("shows a saved value and a reset value with a decimal comma", async () => {
    const { view, input, user } = renderInput({ min: 0, defaultValue: 12.5 });
    expect(input).toHaveValue("12,5");
    await user.click(view.getByRole("button", { name: "Reset" }));
    expect(input).toHaveValue("20,5");
  });
});
