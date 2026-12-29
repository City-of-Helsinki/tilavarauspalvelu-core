import React from "react";
import { useFieldArray } from "react-hook-form";
import type { UseFormReturn } from "react-hook-form";
import { gql } from "@apollo/client";
import { Button, ButtonVariant, IconPlus, IconTrash } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import styled from "styled-components";
import { ControlledDateInput, ControlledSelect } from "ui/src/components/form";
import { StatusLabel } from "ui/src/components/StatusLabel";
import { formatDate, parseUIDate, parseApiDate } from "ui/src/modules/date-utils";
import { AutoGrid, Flex, H6 } from "ui/src/styled";
import { AccessType } from "@gql/gql-types";
import type { AccessTypeSectionFieldsFragment } from "@gql/gql-types";
import { NotificationInline } from "@/components/NotificationInline";
import { getTranslatedError } from "@/modules/helpers";
import type { ReservationUnitEditFormValues } from "@/schemas";
import { KVWrapper, Label, Value } from "@/styled";
import { EditAccordion } from "./styled";

const CurrentAccessTypeContainer = styled(Flex).attrs({
  $gap: "s",
  $alignItems: "center",
  $justifyContent: "space-between",
  $direction: "row",
})`
  background-color: var(--color-black-5);
  padding: var(--spacing-m);
`;

const WidthLimitedContainer = styled(Flex)`
  max-width: calc(var(--tilavaraus-page-max-width) * 0.6);
`;

function CurrentAccessType({ currentAccessType }: Readonly<{ currentAccessType?: AccessTypeSectionFieldsFragment }>) {
  const { t } = useTranslation();

  const accessType = currentAccessType?.accessType;
  const beginDate = currentAccessType?.beginDate;

  return (
    <div>
      <H6 $marginBottom="s">{t("accessType:validity.currentlyActive")}</H6>
      <CurrentAccessTypeContainer>
        <KVWrapper>
          <Label>{t("accessType:accessTypeLabel")}:</Label>
          <Value>{accessType ? t(`accessType:type.${accessType}`) : "-"}</Value>
        </KVWrapper>
        <KVWrapper>
          <Label>{t("accessType:validity.activeFrom")}:</Label>
          <Value>{beginDate ? formatDate(parseApiDate(beginDate)) : "-"}</Value>
        </KVWrapper>
        <StatusLabel type={beginDate ? "success" : "error"}>
          {beginDate ? t(`accessType:status.active`) : t(`accessType:status.inactive`)}
        </StatusLabel>
      </CurrentAccessTypeContainer>
    </div>
  );
}

function AccessTypePart({
  form,
  index,
  removeSelf,
}: Readonly<{
  form: UseFormReturn<ReservationUnitEditFormValues>;
  index: number;
  removeSelf: () => void;
}>) {
  const { t } = useTranslation();
  const {
    control,
    getValues,
    formState: { errors, dirtyFields },
  } = form;

  // Remove ACCESS_CODE option when creating a new reservation unit
  const reservationUnitPk = getValues("pk");
  const accessTypeOptionList = Object.values(AccessType)
    .filter((option) => !(reservationUnitPk === 0 && option === AccessType.AccessCode))
    .map((option) => {
      return {
        value: option,
        label: t(`accessType:type.${option}`),
      };
    });

  const firstAccessType = getValues("accessTypes")[0];
  const isAccessTypeStarted =
    firstAccessType?.pk &&
    firstAccessType?.beginDate &&
    (parseUIDate(firstAccessType.beginDate) || new Date()) <= new Date();
  // Only the first access type can be active, and it must have already started.
  const isActiveAccessType = !!(
    index === 0 &&
    isAccessTypeStarted &&
    // If the beginDate is changed to Today, don't recognize it as active until it's saved
    !(dirtyFields.accessTypes && dirtyFields.accessTypes[0]?.beginDate)
  );

  return (
    <AutoGrid>
      <ControlledSelect
        control={control}
        name={`accessTypes.${index}.accessType`}
        required
        label={t(`accessType:accessTypeLabel`)}
        options={accessTypeOptionList}
      />
      <ControlledDateInput
        control={control}
        name={`accessTypes.${index}.beginDate`}
        label={t("accessType:validity.activeFrom")}
        error={getTranslatedError(t, errors.accessTypes?.[index]?.beginDate?.message)}
        disabled={isActiveAccessType}
        disableConfirmation
      />
      {!isActiveAccessType && (
        <div style={{ marginTop: "auto" }}>
          <Button variant={ButtonVariant.Secondary} iconStart={<IconTrash />} onClick={removeSelf}>
            {t("common:remove")}
          </Button>
        </div>
      )}
    </AutoGrid>
  );
}

export function AccessTypeSection({
  form,
  accessTypes: accessTypeList,
}: Readonly<{
  form: UseFormReturn<ReservationUnitEditFormValues>;
  accessTypes: ReadonlyArray<AccessTypeSectionFieldsFragment>;
}>) {
  const { t } = useTranslation();
  const {
    control,
    formState: { errors },
  } = form;
  const {
    fields: fieldList,
    append,
    remove,
  } = useFieldArray({
    control,
    name: "accessTypes",
  });

  const handleAddNewAccessType = () => {
    append({
      accessType: AccessType.Unrestricted,
      beginDate: "",
    });
  };

  return (
    <EditAccordion heading={t("accessType:accessTypeLabel")} isForcedOpen={!!errors?.accessTypes}>
      <WidthLimitedContainer>
        <CurrentAccessType currentAccessType={accessTypeList[0]} />

        {errors?.accessTypes && fieldList.length === 0 && (
          <NotificationInline type="error">
            {getTranslatedError(t, errors?.accessTypes?.message ?? errors?.accessTypes?.root?.message)}
          </NotificationInline>
        )}

        {fieldList.map((accessType, index) => (
          <AccessTypePart key={accessType.id} form={form} index={index} removeSelf={() => remove(index)} />
        ))}

        <div style={{ marginTop: "var(--spacing-s)" }}>
          <Button onClick={handleAddNewAccessType} variant={ButtonVariant.Secondary} iconStart={<IconPlus />}>
            {t("accessType:actions.addNewAccessType")}
          </Button>
        </div>
      </WidthLimitedContainer>
    </EditAccordion>
  );
}

export const ACCESS_TYPE_SECTION_FRAGMENT = gql`
  fragment AccessTypeSectionFields on ReservationUnitAccessTypeNode {
    id
    pk
    accessType
    beginDate
  }
`;
