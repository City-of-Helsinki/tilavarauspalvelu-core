import React from "react";
import type { UseFormReturn } from "react-hook-form";
import { TextInput } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import styled from "styled-components";
import { z } from "zod";
import { ControlledTextInput } from "@ui/components/form/ControlledTextInput";
import { ControlledNumberInput } from "ui/src/components/form";
import { breakpoints } from "ui/src/modules/const";
import { getTranslatedError } from "@/modules/helpers";

const EditorColumns = styled.div`
  display: grid;
  align-items: baseline;
  grid-template-columns: 1fr;
  gap: var(--spacing-s);
  margin-top: var(--spacing-s);
  padding-bottom: var(--spacing-m);

  @media (min-width: ${breakpoints.m}) {
    grid-template-columns: 1fr 1fr;
  }
  @media (min-width: ${breakpoints.l}) {
    grid-template-columns: 1fr 1fr 1fr;
  }
`;

const EditorRows = styled.div`
  display: grid;
  gap: var(--spacing-s);
  grid-template-columns: 1fr;
`;

export const SpaceUpdateSchema = z.object({
  nameFi: z.string().max(80).min(1, { error: "Required" }),
  nameSv: z.string().max(80),
  nameEn: z.string().max(80),
  surfaceArea: z
    .number()
    .int({ error: "integer" })
    .min(1, { error: "Number must be greater than or equal to 1" })
    .nullish(),
  maxPersons: z
    .number()
    .int({ error: "integer" })
    .min(1, { error: "Number must be greater than or equal to 1" })
    .nullish(),
  unit: z.number(),
  // optional because of TS, update requires it, create can't have it
  pk: z.number().optional(),
  parent: z.number().nullable(),
  code: z.string().nullish(),
});

export type SpaceUpdateForm = z.infer<typeof SpaceUpdateSchema>;

type Props = {
  form: UseFormReturn<SpaceUpdateForm>;
};

export function SpaceForm({ form }: Props): React.ReactElement {
  const { t } = useTranslation();

  const { control, register, formState } = form;
  const { errors } = formState;

  return (
    <div>
      <EditorRows>
        {(["nameFi", "nameEn", "nameSv"] as const).map((fieldName) => (
          <ControlledTextInput
            control={control}
            key={fieldName}
            name={fieldName}
            required={fieldName === "nameFi"}
            id={fieldName}
            label={t(`spaces:SpaceEditor.label.${fieldName}`)}
            max={80}
            errorText={getTranslatedError(t, errors[fieldName]?.message)}
            invalid={errors[fieldName]?.message != null}
          />
        ))}
      </EditorRows>
      <EditorColumns>
        <ControlledNumberInput
          name="surfaceArea"
          control={control}
          label={t("spaces:SpaceEditor.label.surfaceArea")}
          helperText={t("spaces:SpaceModal.page2.surfaceAreaHelperText")}
          min={1}
          integerOnly
          errorText={getTranslatedError(t, errors.surfaceArea?.message)}
        />
        <ControlledNumberInput
          name="maxPersons"
          control={control}
          label={t("spaces:SpaceEditor.label.maxPersons")}
          min={1}
          integerOnly
          helperText={t("spaces:SpaceModal.page2.maxPersonsHelperText")}
          errorText={getTranslatedError(t, errors.maxPersons?.message)}
        />
        <TextInput
          {...register("code")}
          id="code"
          label={t("spaces:SpaceModal.page2.codeLabel")}
          placeholder={t("spaces:SpaceModal.page2.codePlaceholder")}
        />
      </EditorColumns>
    </div>
  );
}
