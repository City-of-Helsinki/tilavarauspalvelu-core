import React from "react";
import type { UseFormReturn } from "react-hook-form";
import { useTranslation } from "next-i18next/pages";
import styled from "styled-components";
import { ControlledSelect } from "ui/src/components/form";
import { AutoGrid } from "ui/src/styled";
import type { ReservationUnitEditFormValues } from "@/schemas";
import { ControlledRichTextInput } from "./ControlledRichTextInput";
import { EditAccordion } from "./styled";

type OptionType = { value: string; label: string };

const StyledRichTextInput = styled(ControlledRichTextInput)`
  grid-column: 1 / -1;
`;

export function TermsSection({
  form,
  options,
}: Readonly<{
  form: UseFormReturn<ReservationUnitEditFormValues>;
  options: {
    service: OptionType[];
    payment: OptionType[];
    cancellation: OptionType[];
  };
}>) {
  const { t } = useTranslation();
  const { control, formState } = form;
  const { errors } = formState;

  const hasErrors =
    errors.notesWhenApplyingFi != null || errors.notesWhenApplyingEn != null || errors.notesWhenApplyingSv != null;

  const termsOptionList = [
    {
      key: "serviceSpecificTerms",
      options: options.service,
    },
    {
      key: "paymentTerms",
      options: options.payment,
    },
    {
      key: "cancellationTerms",
      options: options.cancellation,
    },
  ] as const;

  return (
    <EditAccordion isForcedOpen={hasErrors} heading={t("reservationUnitEditor:termsInstructions")}>
      <AutoGrid $minWidth="20rem">
        {(["serviceSpecificTerms", "paymentTerms", "cancellationTerms"] as const).map((name) => (
          <ControlledSelect
            control={control}
            name={name}
            key={name}
            isClearable
            options={termsOptionList.find((o) => o.key === name)?.options ?? []}
            label={t(`reservationUnitEditor:label.${name}`)}
            placeholder={t(`reservationUnitEditor:termsPlaceholder`)}
            tooltip={t(`reservationUnitEditor:tooltip.${name}`)}
            isSearchEnabled
          />
        ))}
        {(["notesWhenApplyingFi", "notesWhenApplyingEn", "notesWhenApplyingSv"] as const).map((n) => (
          <StyledRichTextInput control={control} fieldName={n} key={n} maxLength={2000} />
        ))}
      </AutoGrid>
    </EditAccordion>
  );
}
