// The number input for all number fields in forms. It sends null for an empty field.
// isInteger is required. It selects an integer input or a DecimalInput that accepts a comma or a dot.
import React from "react";
import { useController } from "react-hook-form";
import type { FieldPath, FieldValues, UseControllerProps } from "react-hook-form";
import { NumberInput, Tooltip } from "hds-react";
import { filterEmpty, toNumber } from "@ui/modules/helpers";
import { DecimalInput } from "./DecimalInput";

type ControlledNumberInputProps<T extends FieldValues> = Readonly<
  UseControllerProps<T> & {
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
>;

export function ControlledNumberInput<T extends FieldValues>({
  id,
  control,
  name,
  min,
  max,
  isInteger,
  required,
  deps: depList,
  label,
  helperText,
  errorText,
  placeholder,
  afterChange,
  style,
  className,
  tooltipText,
}: ControlledNumberInputProps<T>) {
  const {
    field: { value, onChange },
  } = useController({ control, name, rules: { required, deps: depList } });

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
    const blockedKeyList = [".", ",", "e", "E", "+"];
    if (!isNegativeAllowed) {
      blockedKeyList.push("-");
    }
    if (blockedKeyList.includes(evt.key)) {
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

  // The value must be "" for an empty field, otherwise it defaults to 0.
  return (
    <NumberInput
      // @ts-expect-error The HDS type leaves out placeholder, but the component gives it to the input element
      placeholder={placeholder}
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
