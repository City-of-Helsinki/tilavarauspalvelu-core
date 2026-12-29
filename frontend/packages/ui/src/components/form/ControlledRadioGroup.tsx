import React from "react";
import type { ReactElement } from "react";
import { useController } from "react-hook-form";
import type { Control, FieldValues, Path, UseControllerProps } from "react-hook-form";
import { RadioButton, SelectionGroup, Tooltip } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import { filterEmpty } from "../../modules/helpers";

type ControlledRadioGroupProps<T extends FieldValues> = Readonly<
  UseControllerProps<T> & {
    name: Path<T>;
    control: Control<T>;
    options: Array<{ label: string; value: string | number }>;
    direction?: "horizontal" | "vertical";
    required?: boolean;
    tooltip?: string;
    label?: string;
    hasNoTranslation?: boolean; // Prevent translation of labels
    error?: string;
  }
>;

export function ControlledRadioGroup<T extends FieldValues>({
  name,
  options,
  control,
  direction,
  required,
  label,
  hasNoTranslation,
  tooltip,
  error,
}: ControlledRadioGroupProps<T>): ReactElement {
  const { t } = useTranslation();
  const { field } = useController({ name, control });

  const errorText = filterEmpty(error) ?? undefined;
  return (
    <SelectionGroup
      label={label}
      required={required}
      direction={direction}
      errorText={errorText}
      tooltip={tooltip != null && tooltip !== "" ? <Tooltip>{tooltip}</Tooltip> : undefined}
    >
      {options.map((opt) => (
        <RadioButton
          id={`${name}.${opt.label}`}
          key={opt.label}
          style={{ margin: 0 }}
          label={hasNoTranslation ? opt.label : t(opt.label)}
          onChange={() => field.onChange(opt.value)}
          checked={field.value === opt.value}
        />
      ))}
    </SelectionGroup>
  );
}
