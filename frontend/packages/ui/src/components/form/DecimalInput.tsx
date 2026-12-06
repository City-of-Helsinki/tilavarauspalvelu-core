// A decimal number input that accepts a comma or a dot as the decimal separator.
// It is a text input, because a number input does not accept a comma in all browsers.
// With isInteger, it accepts only whole numbers. In a form that uses number inputs, use ControlledNumberInput with integerOnly.
// In a react-hook-form form, use ControlledDecimalInput.
import React, { useState } from "react";
import { TextInput, Tooltip } from "hds-react";
import { filterEmpty, toNumber } from "@ui/modules/helpers";

export type DecimalInputProps = Readonly<{
  id: string;
  value: number | null | undefined;
  onChange: (value: number | null) => void;
  // a minus sign is allowed only if min is negative or not set
  min?: number;
  // ignore the decimal separators
  isInteger?: boolean;
  required?: boolean;
  label: string;
  tooltipText?: string;
  helperText?: string;
  errorText?: string;
  placeholder?: string;
  style?: React.CSSProperties;
  className?: string;
}>;

const DECIMAL_PATTERN = /^\d*([.,]\d*)?$/;
const SIGNED_DECIMAL_PATTERN = /^-?\d*([.,]\d*)?$/;
const INTEGER_PATTERN = /^\d*$/;
const SIGNED_INTEGER_PATTERN = /^-?\d*$/;

function parseDecimal(text: string): number | null {
  return toNumber(text.replace(",", "."));
}

// Show a value with a decimal comma, the same as Finnish users write it.
function formatDecimal(value: number | null | undefined): string {
  if (value == null || Number.isNaN(value)) {
    return "";
  }
  return String(value).replace(".", ",");
}

function getPattern(isInteger: boolean, isNegativeAllowed: boolean): RegExp {
  if (isInteger) {
    return isNegativeAllowed ? SIGNED_INTEGER_PATTERN : INTEGER_PATTERN;
  }
  return isNegativeAllowed ? SIGNED_DECIMAL_PATTERN : DECIMAL_PATTERN;
}

export function DecimalInput({
  id,
  value,
  onChange,
  min,
  isInteger = false,
  required,
  label,
  helperText,
  errorText,
  placeholder,
  style,
  className,
  tooltipText,
}: DecimalInputProps) {
  // Keep the text that the user typed, so that "12," does not become "12" while the user types.
  const [text, setText] = useState(formatDecimal(value));
  // When the value changes from outside, for example on a form reset, show the new value.
  const [syncedValue, setSyncedValue] = useState(value);
  if (value !== syncedValue) {
    setSyncedValue(value);
    if (parseDecimal(text) !== value) {
      setText(formatDecimal(value));
    }
  }

  const isNegativeAllowed = min == null || min < 0;
  const pattern = getPattern(isInteger, isNegativeAllowed);

  // A change that does not give a decimal number is ignored, so typing and pasting work the same way.
  const handleChange = (evt: React.ChangeEvent<HTMLInputElement>) => {
    const newText = evt.target.value.trim();
    if (!pattern.test(newText)) {
      return;
    }
    setText(newText);
    onChange(parseDecimal(newText));
  };

  return (
    <TextInput
      value={text}
      onChange={handleChange}
      inputMode={isInteger ? "numeric" : "decimal"}
      required={required}
      id={id}
      label={label}
      helperText={helperText}
      placeholder={placeholder}
      errorText={filterEmpty(errorText) ?? undefined}
      invalid={filterEmpty(errorText) != null}
      style={style}
      className={className}
      tooltip={tooltipText != null && tooltipText !== "" ? <Tooltip>{tooltipText}</Tooltip> : undefined}
    />
  );
}
