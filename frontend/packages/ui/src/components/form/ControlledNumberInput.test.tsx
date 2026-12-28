import React from "react";
import { useForm, useWatch } from "react-hook-form";
import { render } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, test } from "vitest";
import { ControlledNumberInput } from "./ControlledNumberInput";

type FormValues = { amount: number | null };

type NumberInputFormProps = Readonly<{ isInteger: boolean; min?: number; defaultValue?: number | null }>;

function NumberInputForm({ isInteger, min, defaultValue = null }: NumberInputFormProps) {
  const { control, reset } = useForm<FormValues>({ defaultValues: { amount: defaultValue } });
  const amount = useWatch({ control, name: "amount" });
  return (
    <>
      <ControlledNumberInput control={control} name="amount" label="Amount" isInteger={isInteger} min={min} />
      {/* The value that the form gets */}
      <output aria-label="Form value">{JSON.stringify(amount)}</output>
      <button type="button" onClick={() => reset({ amount: 20.5 })}>
        {"Reset"}
      </button>
    </>
  );
}

function renderForm(props: NumberInputFormProps) {
  const view = render(<NumberInputForm {...props} />);
  return {
    view,
    formValue: () => view.getByRole("status", { name: "Form value" }).textContent,
    user: userEvent.setup(),
  };
}

function renderIntegerInput(props: Omit<NumberInputFormProps, "isInteger"> = {}) {
  const { view, ...rest } = renderForm({ ...props, isInteger: true });
  return { ...rest, input: view.getByRole("spinbutton", { name: "Amount" }) };
}

function renderDecimalInput(props: Omit<NumberInputFormProps, "isInteger"> = {}) {
  const { view, ...rest } = renderForm({ ...props, isInteger: false });
  return { ...rest, view, input: view.getByRole("textbox", { name: "Amount" }) };
}

describe("ControlledNumberInput with isInteger", () => {
  test("blocks the keys that type a non-integer", async () => {
    const { input, user } = renderIntegerInput({ min: 1 });
    await user.type(input, "-2.5e3");
    expect(input).toHaveValue(253);
  });

  test.for(["2.5", "2,5", "-3", "1e3", "abc", " 12 "])("blocks a paste of %s", async (text) => {
    const { input, user } = renderIntegerInput({ min: 1 });
    await user.click(input);
    await user.paste(text);
    expect(input).toHaveValue(null);
  });

  test("allows a paste of a whole number", async () => {
    const { input, user } = renderIntegerInput({ min: 1 });
    await user.click(input);
    await user.paste("12");
    expect(input).toHaveValue(12);
  });

  test("allows a paste of a negative number if min is negative", async () => {
    const { input, user } = renderIntegerInput({ min: -10 });
    await user.click(input);
    await user.paste("-3");
    expect(input).toHaveValue(-3);
  });

  test("clearing the field gives null", async () => {
    const { input, formValue, user } = renderIntegerInput({ min: 0, defaultValue: 30 });
    await user.clear(input);
    expect(formValue()).toBe("null");
  });
});

describe("ControlledNumberInput without isInteger", () => {
  test.for([
    { text: "12,5", value: "12.5" },
    { text: "5,5", value: "5.5" },
    { text: "5,05", value: "5.05" },
    { text: "12.5", value: "12.5" },
    { text: "12,", value: "12" },
    { text: ",", value: "null" },
  ])("typing $text keeps the text and gives the number $value", async ({ text, value }) => {
    const { input, formValue, user } = renderDecimalInput({ min: 0 });
    await user.type(input, text);
    expect(input).toHaveValue(text);
    expect(formValue()).toBe(value);
  });

  test("ignores the keys that do not give a decimal number", async () => {
    const { input, formValue, user } = renderDecimalInput({ min: 0 });
    await user.type(input, "-1a2e,5,6");
    expect(input).toHaveValue("12,56");
    expect(formValue()).toBe("12.56");
  });

  test("allows a minus sign if min is not set", async () => {
    const { input, formValue, user } = renderDecimalInput();
    await user.type(input, "-2,5");
    expect(formValue()).toBe("-2.5");
  });

  test("ignores a paste that is not a decimal number", async () => {
    const { input, formValue, user } = renderDecimalInput({ min: 0 });
    await user.click(input);
    await user.paste("1e3");
    expect(input).toHaveValue("");
    expect(formValue()).toBe("null");
  });

  test("trims the spaces of a pasted number", async () => {
    const { input, formValue, user } = renderDecimalInput({ min: 0 });
    await user.click(input);
    await user.paste(" 12,50 ");
    expect(input).toHaveValue("12,50");
    expect(formValue()).toBe("12.5");
  });

  test("clearing the field gives null", async () => {
    const { input, formValue, user } = renderDecimalInput({ min: 0, defaultValue: 30 });
    await user.clear(input);
    expect(formValue()).toBe("null");
  });

  test("shows a saved value and a reset value with a decimal comma", async () => {
    const { view, input, user } = renderDecimalInput({ min: 0, defaultValue: 12.5 });
    expect(input).toHaveValue("12,5");
    await user.click(view.getByRole("button", { name: "Reset" }));
    expect(input).toHaveValue("20,5");
  });
});
