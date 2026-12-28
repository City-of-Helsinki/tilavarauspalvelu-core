import React from "react";
import type { CSSProperties } from "react";
import { useController } from "react-hook-form";
import type { FieldValues, UseControllerProps } from "react-hook-form";
import { TextInput, Tooltip } from "hds-react";
import styled from "styled-components";
import { CharacterCounter } from "@ui/components/form/CharacterCounter";
import { Flex } from "@ui/styled";

const characterCounterStyle = ({ hasTooltip }: Readonly<{ hasTooltip: boolean }>) =>
  ({
    position: "absolute",
    top: "0",
    color: "var(--color-black-50)",
    right: hasTooltip ? "var(--spacing-l)" : "var(--spacing-2-xs)",
  }) satisfies CSSProperties;

const TextInputWrapper = styled(Flex).attrs({ $direction: "column", $gap: "s" })`
  position: relative;
  width: 100%;
`;

type ControlledTextInputProps<T extends FieldValues> = Readonly<
  UseControllerProps<T> & {
    id?: string;
    min?: number;
    max?: number;
    required?: boolean;
    disabled?: boolean;
    label: string;
    tooltipText?: string;
    helperText?: string;
    errorText?: string;
    style?: CSSProperties;
    placeholder?: string;
    invalid?: boolean;
  }
>;

export function ControlledTextInput<T extends FieldValues>({
  id,
  control,
  name,
  min,
  max,
  required,
  disabled,
  placeholder,
  label,
  tooltipText,
  helperText,
  errorText,
  style,
  invalid,
}: ControlledTextInputProps<T>) {
  const {
    field: { value, onChange },
  } = useController({ control, name, rules: { required } });
  return (
    <TextInputWrapper style={style}>
      <TextInput
        value={value ?? ""}
        onChange={(e) => onChange(e.target.value)}
        id={id ?? name}
        name={name}
        label={label}
        required={required}
        disabled={disabled}
        min={min}
        max={max}
        placeholder={placeholder}
        helperText={helperText}
        errorText={errorText}
        invalid={invalid}
        tooltip={tooltipText != null && tooltipText !== "" ? <Tooltip>{tooltipText}</Tooltip> : undefined}
      />
      {max ? (
        <CharacterCounter value={value} maxLength={max} style={characterCounterStyle({ hasTooltip: !!tooltipText })} />
      ) : null}
    </TextInputWrapper>
  );
}
