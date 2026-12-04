// DecimalInput for a react-hook-form form.
import React from "react";
import { useController } from "react-hook-form";
import type { FieldValues, UseControllerProps } from "react-hook-form";
import { DecimalInput } from "./DecimalInput";
import type { DecimalInputProps } from "./DecimalInput";

interface ControllerProps<T extends FieldValues>
  extends UseControllerProps<T>, Omit<DecimalInputProps, "id" | "value" | "onChange"> {
  id?: string;
}

export function ControlledDecimalInput<T extends FieldValues>({
  id,
  control,
  name,
  min,
  required,
  label,
  helperText,
  errorText,
  style,
  className,
  tooltipText,
}: ControllerProps<T>) {
  const {
    field: { value, onChange },
  } = useController({ control, name, rules: { required } });

  return (
    <DecimalInput
      id={id ?? name}
      value={value}
      onChange={onChange}
      min={min}
      required={required}
      label={label}
      helperText={helperText}
      errorText={errorText}
      style={style}
      className={className}
      tooltipText={tooltipText}
    />
  );
}
