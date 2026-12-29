import React from "react";
import { useController } from "react-hook-form";
import type { Control } from "react-hook-form";
import { useMedia } from "react-use";
import { useTranslation } from "next-i18next/pages";
import { ControlledRadioGroup } from "ui/src/components/form";
import { breakpoints } from "ui/src/modules/const";
import { getTranslatedError } from "@/modules/helpers";
import type { ReservationUnitEditFormValues } from "@/schemas";

export function SpecializedRadioGroup({
  name,
  options,
  control,
  direction,
  required,
  hasNoLabel,
  hasNoTooltip,
  hasNoTranslation,
}: Readonly<{
  name: "reservationKind" | "bufferType" | "cancellationRule";
  options: ReadonlyArray<string> | ReadonlyArray<{ label: string; value: number }>;
  control: Control<ReservationUnitEditFormValues>;
  direction?: "horizontal" | "vertical";
  required?: boolean;
  hasNoLabel?: boolean;
  hasNoTooltip?: boolean;
  hasNoTranslation?: boolean;
}>): React.ReactElement {
  const { t } = useTranslation();
  const { fieldState } = useController({ name, control });
  const { error } = fieldState;

  const isMobile = useMedia(`(max-width: ${breakpoints.m})`, false);

  const groupLabel = !hasNoLabel ? t(`reservationUnitEditor:label.${name}`) : undefined;
  const tooltip = !hasNoTooltip ? t(`reservationUnitEditor:tooltip.${name}`) : undefined;

  const optionList = options.map((opt) => {
    const prefix = `reservationUnitEditor:label.options.${name}`;
    const label = typeof opt === "string" ? `${prefix}.${opt}` : opt.label;
    const value = typeof opt === "string" ? opt : opt.value;
    return {
      value,
      label,
    };
  });

  // HDS has no auto scaling for selection group and since it's a prop and not CSS we can't use styled-components
  const correctDirection = isMobile ? "vertical" : direction;

  return (
    <ControlledRadioGroup
      name={name}
      control={control}
      label={groupLabel}
      tooltip={tooltip}
      required={required}
      direction={correctDirection}
      error={getTranslatedError(t, error?.message)}
      options={optionList}
      hasNoTranslation={hasNoTranslation}
    />
  );
}
