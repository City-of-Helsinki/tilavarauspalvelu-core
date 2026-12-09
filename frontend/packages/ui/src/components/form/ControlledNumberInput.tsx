// The number input for a react-hook-form form. It sends null for an empty field, never NaN.
// With isInteger, it is a number input that blocks the keys and the pasted text that give a non-integer.
// With isInteger={false}, it is a DecimalInput that accepts a comma or a dot as the decimal separator.
// Use this for all number fields in forms. isInteger is required, so that each field selects its input.
import React from "react";
import { useController } from "react-hook-form";
import type { FieldPath, FieldValues, UseControllerProps } from "react-hook-form";
import { NumberInput, Tooltip } from "hds-react";
import { filterEmpty, toNumber } from "@ui/modules/helpers";
import { DecimalInput } from "./DecimalInput";

interface ControllerProps<T extends FieldValues> extends UseControllerProps<T> {
  id?: string;
  // a minus sign is allowed only if min is negative or not set
  min?: number;
  // only for isInteger. The schema must check the max of a decimal value.
  max?: number;
  isInteger: boolean;
  required?: boolean;
  // the fields to validate again when this field changes, for example the other end of a range
  deps?: Array<FieldPath<T>>;
  label: string;
  tooltipText?: string;
  helperText?: string;
  errorText?: string;
  placeholder?: string;
  afterChange?: (value: number | null) => void;
  style?: React.CSSProperties;
  className?: string;
}

export function ControlledNumberInput<T extends FieldValues>({
  id,
  control,
  name,
  min,
  max,
  isInteger,
  required,
  deps,
  label,
  helperText,
  errorText,
  placeholder,
  afterChange,
  style,
  className,
  tooltipText,
}: ControllerProps<T>) {
  const {
    field: { value, onChange },
  } = useController({ control, name, rules: { required, deps } });

  const handleValue = (val: number | null) => {
    onChange(val);
    afterChange?.(val);
  };

  if (!isInteger) {
    return (
      <DecimalInput
        id={id ?? name}
        value={value}
        onChange={handleValue}
        min={min}
        required={required}
        label={label}
        helperText={helperText}
        errorText={errorText}
        placeholder={placeholder}
        style={style}
        className={className}
        tooltipText={tooltipText}
      />
    );
  }

  return (
    <IntegerInput
      id={id ?? name}
      value={value}
      onChange={handleValue}
      min={min}
      max={max}
      required={required}
      label={label}
      helperText={helperText}
      errorText={errorText}
      placeholder={placeholder}
      style={style}
      className={className}
      tooltipText={tooltipText}
    />
  );
}

type IntegerInputProps = Readonly<{
  id: string;
  value: number | null | undefined;
  onChange: (value: number | null) => void;
  min?: number;
  max?: number;
  required?: boolean;
  label: string;
  tooltipText?: string;
  helperText?: string;
  errorText?: string;
  placeholder?: string;
  style?: React.CSSProperties;
  className?: string;
}>;

// It has no step prop, because HDS then shows the -/+ buttons and they do not help the user.
function IntegerInput({
  id,
  value,
  onChange,
  min,
  max,
  required,
  label,
  helperText,
  errorText,
  placeholder,
  style,
  className,
  tooltipText,
}: IntegerInputProps) {
  const isNegativeAllowed = min == null || min < 0;

  const handleChange = (evt: React.ChangeEvent<HTMLInputElement>) => {
    onChange(toNumber(evt.target.value));
  };

  const handleKeyDown = (evt: React.KeyboardEvent<HTMLInputElement>) => {
    const blockedKeys = [".", ",", "e", "E", "+"];
    if (!isNegativeAllowed) {
      blockedKeys.push("-");
    }
    if (blockedKeys.includes(evt.key)) {
      evt.preventDefault();
    }
  };

  // The key handler does not see pasted text, so check it here.
  // The schema must still check the value, because autofill and URL params get past both handlers.
  const handlePaste = (evt: React.ClipboardEvent<HTMLInputElement>) => {
    const pattern = isNegativeAllowed ? /^-?\d+$/ : /^\d+$/;
    // Do not trim. The browser inserts the text as it is, and a number input does not accept spaces.
    if (!pattern.test(evt.clipboardData.getData("text"))) {
      evt.preventDefault();
    }
  };

  // NOTE the value must be "" for an empty field, otherwise it defaults to 0
  // The HDS type leaves out placeholder, but the component gives it to the input element.
  // The search filters need it, because their range inputs have no label text.
  const inputProps = { placeholder };
  return (
    <NumberInput
      {...inputProps}
      value={value ?? ""}
      onChange={handleChange}
      onKeyDown={handleKeyDown}
      onPaste={handlePaste}
      required={required}
      id={id}
      label={label}
      type="number"
      min={min}
      max={max}
      helperText={helperText}
      errorText={filterEmpty(errorText) ?? undefined}
      invalid={filterEmpty(errorText) != null}
      style={style}
      className={className}
      tooltip={tooltipText != null && tooltipText !== "" ? <Tooltip>{tooltipText}</Tooltip> : undefined}
    />
  );
}
