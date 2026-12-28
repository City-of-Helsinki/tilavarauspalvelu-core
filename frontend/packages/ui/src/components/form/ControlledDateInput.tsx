import React from "react";
import { useController } from "react-hook-form";
import type { FieldValues, UseControllerProps } from "react-hook-form";
import { addYears } from "date-fns";
import { startOfDay } from "date-fns/startOfDay";
import { DateInput } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import { filterEmpty, getLocalizationLang } from "../../modules/helpers";

type ControlledDateInputProps<T extends FieldValues> = Readonly<
  UseControllerProps<T> & {
    error?: string;
    required?: boolean;
    disabled?: boolean;
    id?: string;
    label?: string;
    helperText?: string;
    maxDate?: Date;
    minDate?: Date;
    initialMonth?: Date;
    disableConfirmation?: boolean;
  }
>;

// The value is a string, because a Date value breaks keyboard input.
export function ControlledDateInput<T extends FieldValues>({
  control,
  name,
  error,
  required,
  disabled,
  id,
  label,
  helperText,
  maxDate,
  minDate,
  initialMonth,
  disableConfirmation,
  ...rest
}: ControlledDateInputProps<T>) {
  const {
    field: { value, onChange },
  } = useController({ control, name, rules: { required } });
  const { t, i18n } = useTranslation();

  return (
    <DateInput
      {...rest}
      id={id ?? `controlled-date-input__${name}`}
      label={label ?? t(`common:${name.toString()}`)}
      helperText={helperText}
      minDate={startOfDay(minDate ?? new Date())}
      maxDate={maxDate ?? addYears(new Date(), 2)}
      initialMonth={initialMonth}
      disableConfirmation={disableConfirmation ?? false}
      language={getLocalizationLang(i18n.language)}
      value={value}
      errorText={filterEmpty(error) ?? undefined}
      invalid={filterEmpty(error) != null}
      onChange={(text) => onChange(text)}
      required={required}
      disabled={disabled}
    />
  );
}
