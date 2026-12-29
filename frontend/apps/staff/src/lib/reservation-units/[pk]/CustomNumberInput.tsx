import React from "react";
import type { UseFormReturn } from "react-hook-form";
import { useTranslation } from "next-i18next/pages";
import { ControlledNumberInput } from "ui/src/components/form";
import { getTranslatedError } from "@/modules/helpers";
import type { ReservationUnitEditFormValues } from "@/schemas";

export function CustomNumberInput({
  name,
  form,
  max,
  min,
  required,
}: Readonly<{
  name: "maxPersons" | "minPersons" | "surfaceArea" | "reservationsMinDaysBefore" | "maxReservationsPerUser";
  form: UseFormReturn<ReservationUnitEditFormValues>;
  max?: number;
  min?: number;
  required?: boolean;
}>) {
  const { t } = useTranslation();

  const { formState, control } = form;
  const { errors } = formState;

  const errorMessage = errors[name]?.message;
  const translatedErrorMessage = getTranslatedError(t, errorMessage);

  const label = t(`reservationUnitEditor:label.${name}`);
  const tooltipText = t(`reservationUnitEditor:tooltip.${name}`);
  const helperText = t(`reservationUnitEditor:${name}HelperText`);

  return (
    <ControlledNumberInput
      control={control}
      name={name}
      min={min}
      max={max}
      isInteger
      required={required}
      label={label}
      tooltipText={tooltipText}
      helperText={helperText}
      errorText={translatedErrorMessage}
    />
  );
}
