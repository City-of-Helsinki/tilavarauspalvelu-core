import React from "react";
import { Controller } from "react-hook-form";
import type { UseFormReturn } from "react-hook-form";
import { gql } from "@apollo/client";
import { useTranslation } from "next-i18next/pages";
import dynamic from "next/dynamic";
import { ControlledSelect } from "ui/src/components/form";
import { filterNonNullable } from "ui/src/modules/helpers";
import { AutoGrid } from "ui/src/styled";
import type {
  DescriptionSectionEquipmentFieldsFragment,
  DescriptionSectionIntendedUseFieldsFragment,
  DescriptionSectionReservationUnitTypeFieldsFragment,
} from "@gql/gql-types";
import { getTranslatedError } from "@/modules/helpers";
import type { ReservationUnitEditFormValues } from "@/schemas";
import { ImageEditor } from "./ImageEditor";
import { EditAccordion } from "./styled";
import { getTranslatedTooltipTex } from "./utils";

const RichTextInput = dynamic(async () => (await import("@/components/RichTextInput")).RichTextInput, {
  ssr: false,
});

export function DescriptionSection({
  form,
  equipmentList,
  intendedUseList,
  reservationUnitTypeList,
}: Readonly<{
  form: UseFormReturn<ReservationUnitEditFormValues>;
  equipmentList: ReadonlyArray<DescriptionSectionEquipmentFieldsFragment> | null | undefined;
  intendedUseList: ReadonlyArray<DescriptionSectionIntendedUseFieldsFragment> | undefined;
  reservationUnitTypeList: ReadonlyArray<DescriptionSectionReservationUnitTypeFieldsFragment> | undefined;
}>) {
  const { t } = useTranslation();
  const { control, formState } = form;
  const { errors } = formState;

  const equipmentOptionList = filterNonNullable(equipmentList).map((n) => ({
    value: n.pk ?? -1,
    label: n.nameFi ?? "no-name",
  }));

  const intendedUsesOptionList = filterNonNullable(intendedUseList).map((n) => ({
    value: n.pk ?? -1,
    label: n.nameFi ?? "no-name",
  }));
  const reservationUnitTypeOptionList = filterNonNullable(reservationUnitTypeList).map((n) => ({
    value: n.pk ?? -1,
    label: n.nameFi ?? "no-name",
  }));

  const hasErrors =
    errors.reservationUnitType != null ||
    errors.descriptionFi != null ||
    errors.descriptionEn != null ||
    errors.descriptionSv != null;

  return (
    <EditAccordion isForcedOpen={hasErrors} heading={t("reservationUnitEditor:typesProperties")}>
      <AutoGrid $minWidth="20rem">
        <ControlledSelect
          control={control}
          name="reservationUnitType"
          required
          label={t(`reservationUnitEditor:label.reservationUnitType`)}
          placeholder={t(`reservationUnitEditor:reservationUnitTypePlaceholder`)}
          options={reservationUnitTypeOptionList}
          helper={t("reservationUnitEditor:reservationUnitTypeHelperText")}
          error={getTranslatedError(t, errors.reservationUnitType?.message)}
          tooltip={t("reservationUnitEditor:tooltip.reservationUnitType")}
          isSearchEnabled
        />
        <ControlledSelect
          control={control}
          name="intendedUses"
          isMultiselect
          label={t("reservationUnitEditor:intendedUsesLabel")}
          placeholder={t("reservationUnitEditor:intendedUsesPlaceholder")}
          options={intendedUsesOptionList}
          tooltip={t("reservationUnitEditor:tooltip.intendedUses")}
          isSearchEnabled
          isClearable
        />
        <ControlledSelect
          control={control}
          name="equipments"
          isMultiselect
          label={t("reservationUnitEditor:equipmentsLabel")}
          placeholder={t("reservationUnitEditor:equipmentsPlaceholder")}
          options={equipmentOptionList}
          tooltip={t("reservationUnitEditor:tooltip.equipments")}
          isSearchEnabled
          isClearable
        />
        {(["descriptionFi", "descriptionEn", "descriptionSv"] as const).map((fieldName) => (
          <Controller
            control={control}
            name={fieldName}
            key={fieldName}
            render={({ field: { ...field } }) => (
              <RichTextInput
                {...field}
                required
                style={{ gridColumn: "1 / -1" }}
                id={fieldName}
                label={t(`reservationUnitEditor:label.${fieldName}`)}
                errorText={getTranslatedError(t, errors[fieldName]?.message)}
                tooltipText={getTranslatedTooltipTex(t, fieldName)}
                maxLength={4000}
              />
            )}
          />
        ))}
        <Controller
          control={control}
          name="images"
          render={({ field: { value, onChange } }) => (
            <ImageEditor images={value} setImages={onChange} style={{ gridColumn: "1 / -1" }} />
          )}
        />
      </AutoGrid>
    </EditAccordion>
  );
}

export const DESCRIPTION_SECTION_EQUIPMENT_FRAGMENT = gql`
  fragment DescriptionSectionEquipmentFields on EquipmentAllNode {
    id
    pk
    nameFi
  }
`;

export const DESCRIPTION_SECTION_INTENDED_USE_FRAGMENT = gql`
  fragment DescriptionSectionIntendedUseFields on IntendedUseNode {
    id
    pk
    nameFi
  }
`;

export const DESCRIPTION_SECTION_RESERVATION_UNIT_TYPE_FRAGMENT = gql`
  fragment DescriptionSectionReservationUnitTypeFields on ReservationUnitTypeNode {
    id
    pk
    nameFi
  }
`;
