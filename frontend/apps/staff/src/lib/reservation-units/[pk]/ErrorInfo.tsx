import React from "react";
import type { UseFormReturn } from "react-hook-form";
import { useTranslation } from "next-i18next/pages";
import { ErrorListBox } from "ui/src/components/ErrorListBox";
import { filterNonNullable } from "ui/src/modules/helpers";
import { getTranslatedError } from "@/modules/helpers";
import type { ReservationUnitEditFormValues } from "@/schemas";

export function ErrorInfo({
  form,
}: Readonly<{ form: UseFormReturn<ReservationUnitEditFormValues> }>): React.ReactElement | null {
  const { t } = useTranslation();

  const {
    formState: { errors },
  } = form;
  const hasErrors = Object.keys(errors).length > 0;
  const { pricings, accessTypes, ...otherErrors } = errors;

  if (!hasErrors) {
    return null;
  }

  // The error types of access types are too complex, so check them at runtime.
  const nonNullAccessTypeList = accessTypes != null && Array.isArray(accessTypes) ? accessTypes : [];
  const accessTypeErrorList = nonNullAccessTypeList.flatMap((pricing) =>
    filterNonNullable(
      Object.entries(pricing ?? {}).map(([key, value]) => {
        if (value != null && typeof value === "object" && "message" in value) {
          if (value?.message == null || typeof value.message !== "string") {
            return null;
          }
          const label = t(`reservationUnitEditor:label.${key}`);
          const errorMessage = getTranslatedError(t, value.message);
          return `${label} : ${errorMessage}`;
        }
        return null;
      })
    )
  );
  // If there are no access types, then the error is directly in `accessTypes`
  if (accessTypes?.message) {
    const label = t(`reservationUnitEditor:label.accessTypes`);
    const errorMessage = getTranslatedError(t, accessTypes.message);
    accessTypeErrorList.push(`${label} : ${errorMessage}`);
  }
  // If accessType is added, then removed, the error is under `accessTypes.root`
  if (accessTypes?.root?.message) {
    const label = t(`reservationUnitEditor:label.accessTypes`);
    const errorMessage = getTranslatedError(t, accessTypes.root.message);
    accessTypeErrorList.push(`${label} : ${errorMessage}`);
  }

  // The error types of pricings are too complex, so check them at runtime.
  const nonNullPricingList = pricings != null && Array.isArray(pricings) ? pricings : [];
  const pricingErrorList = nonNullPricingList.flatMap((pricing) =>
    filterNonNullable(
      Object.entries(pricing ?? {}).map(([key, value]) => {
        if (value != null && typeof value === "object" && "message" in value) {
          if (value?.message == null || typeof value.message !== "string") {
            return null;
          }
          const label = t(`reservationUnitEditor:label.${key}`);
          const errorMessage = getTranslatedError(t, value.message);
          return `${label} : ${errorMessage}`;
        }
        return null;
      })
    )
  );

  const errorsToPrint: Array<{ key: string; label: string }> = [
    ...Object.entries(otherErrors).map(([key, value]) => ({
      key,
      label: `${t(`reservationUnitEditor:label.${key}`)}: ${getTranslatedError(t, value?.message)}`,
    })),
    ...pricingErrorList.map((error) => ({
      key: error,
      label: error,
    })),
    ...accessTypeErrorList.map((error) => ({
      key: error,
      label: error,
    })),
  ];

  return <ErrorListBox errors={errorsToPrint} label={t("forms:ErrorSummary.label")} />;
}
