import React, { Fragment } from "react";
import type { CSSProperties } from "react";
import { useFormContext } from "react-hook-form";
import { gql } from "@apollo/client";
import { useTranslation } from "next-i18next/pages";
import styled from "styled-components";
import { ControlledCheckbox, ControlledNumberInput, ControlledSelect } from "@ui/components/form";
import { CharacterCounter } from "@ui/components/form/CharacterCounter";
import { isNumPersonsRequired } from "@ui/schemas";
import type { ReservationFormValueT } from "@ui/schemas";
import { H4, H5 } from "@ui/styled";
import type { OptionsRecord } from "@ui/types";
import { MunicipalityChoice, ReserveeType } from "../../../gql/gql-types";
import type { ReservationUnitNode } from "../../../gql/gql-types";
import { CustomerTypeSelector } from "./CustomerTypeSelector";
import { ReservationFormField } from "./ReservationFormField";
import { ReservationSubventionSection } from "./ReservationSubventionSection";
import { StyledAutoGrid, StyledCheckboxWrapper, StyledTextArea, StyledTextInput } from "./styled";
import {
  constructReservationFieldId,
  constructReservationFieldLabel,
  doesFormContainField,
  RESERVATION_FIELD_MAX_TEXT_LENGTH,
  translateReserveeFormError,
  getReservationFormFields,
  getFilteredGeneralFields,
} from "./utils";

type CommonWithFields = {
  reservationUnit: Pick<ReservationUnitNode, "reservationForm" | "minPersons" | "maxPersons">;
};

type ReservationFormGeneralSectionProps = Readonly<
  CommonWithFields & {
    options: Readonly<OptionsRecord>;
    data?:
      | {
          isSubventionEnabled: false;
        }
      | {
          termsForDiscount: React.ReactElement | string;
          isSubventionEnabled: true;
        };
  }
>;

type ReservationFormReserveeSectionProps = Readonly<
  CommonWithFields & {
    style?: React.CSSProperties;
    className?: string;
  }
>;

const GroupHeading = styled(H5)`
  grid-column: 1 / -1;
  margin-bottom: 0;
  margin-top: 0;
`;

const Subheading = styled(H4).attrs({ as: "h2" })`
  grid-column: 1 / -1;
  margin: 0;
`;

const DescriptionWrapper = styled.div`
  position: relative;
  grid-column: 1 / -1;
`;

const charCountStyle = {
  position: "absolute",
  top: "0",
  right: "var(--spacing-2-xs)",
  color: "var(--color-black-50)",
} satisfies CSSProperties;

export function ReservationFormGeneralSection({
  reservationUnit,
  options,
  data,
}: ReservationFormGeneralSectionProps): React.ReactElement | null {
  const { t } = useTranslation();
  const form = useFormContext<ReservationFormValueT>();
  const {
    control,
    register,
    formState: { errors },
  } = form;

  const fieldList = getFilteredGeneralFields(reservationUnit.reservationForm);

  if (fieldList.length === 0 && !data?.isSubventionEnabled) {
    return null;
  }

  const createLabel = (field: keyof ReservationFormValueT): string => {
    return constructReservationFieldLabel(t, "COMMON", field);
  };

  const getFieldError = (field: keyof ReservationFormValueT): string | undefined => {
    return translateReserveeFormError(t, createLabel(field), errors[field], {
      minValue: reservationUnit.minPersons,
      maxValue: reservationUnit.maxPersons,
    });
  };

  const hasPurpose = fieldList.some((x) => x === "purpose");
  const hasAgeGroup = fieldList.some((x) => x === "ageGroup");
  const hasName = fieldList.some((x) => x === "name");
  const hasDescription = fieldList.some((x) => x === "description");
  const hasNumPersons = fieldList.some((x) => x === "numPersons");

  const numPersonRequired = isNumPersonsRequired(reservationUnit.reservationForm);

  return (
    <StyledAutoGrid>
      <Subheading>{t("reservationCalendar:reservationInfo")}</Subheading>
      {hasName && (
        <StyledTextInput
          id={constructReservationFieldId("name")}
          label={createLabel("name")}
          {...register("name")}
          type="text"
          errorText={getFieldError("name")}
          invalid={getFieldError("name") != null}
          maxLength={RESERVATION_FIELD_MAX_TEXT_LENGTH}
          $isWide
        />
      )}
      {hasPurpose && (
        <ControlledSelect
          id={constructReservationFieldId("purpose")}
          name="purpose"
          label={createLabel("purpose")}
          control={control}
          required
          options={options.purpose}
          error={getFieldError("purpose")}
          style={{ gridColumn: "1 / -1" }}
          hasStrongLabel
        />
      )}
      {hasNumPersons && (
        <ControlledNumberInput<ReservationFormValueT>
          name="numPersons"
          id={constructReservationFieldId("numPersons")}
          control={control}
          label={createLabel("numPersons")}
          errorText={getFieldError("numPersons")}
          required={numPersonRequired}
          min={reservationUnit.minPersons ?? 1}
          max={reservationUnit.maxPersons ?? undefined}
          isInteger
        />
      )}
      {hasAgeGroup && (
        <ControlledSelect
          id={constructReservationFieldId("ageGroup")}
          name="ageGroup"
          label={createLabel("ageGroup")}
          control={control}
          required
          options={options.ageGroup}
          error={getFieldError("ageGroup")}
          hasStrongLabel
        />
      )}
      {hasDescription && (
        <DescriptionWrapper>
          <StyledTextArea
            id={constructReservationFieldId("description")}
            label={createLabel("description")}
            {...register("description")}
            errorText={getFieldError("description")}
            invalid={getFieldError("description") != null}
            required
            maxLength={RESERVATION_FIELD_MAX_TEXT_LENGTH}
            $isWide
            $height="119px"
          />
          <CharacterCounter
            value={form.watch("description") ?? ""}
            maxLength={RESERVATION_FIELD_MAX_TEXT_LENGTH}
            style={charCountStyle}
          />
        </DescriptionWrapper>
      )}
      {data?.isSubventionEnabled && (
        <ReservationSubventionSection termsForDiscount={data.termsForDiscount} form={form} />
      )}
    </StyledAutoGrid>
  );
}

export function ReservationFormReserveeSection({
  reservationUnit,
  style,
  className,
}: ReservationFormReserveeSectionProps): React.ReactElement {
  const form = useFormContext<ReservationFormValueT>();
  const {
    watch,
    control,
    formState: { errors },
  } = form;
  const { t } = useTranslation();

  const isTypeSelectable = doesFormContainField(reservationUnit.reservationForm, "reserveeType");

  const reserveeType = watch("reserveeType");

  const reserveeTypeErrorTranslation = errors.reserveeType?.message
    ? `forms:${errors.reserveeType.message}`
    : undefined;
  const reserveeTypeError = reserveeTypeErrorTranslation
    ? t(reserveeTypeErrorTranslation, { fieldName: t("reservationApplication:reserveeType") })
    : undefined;

  const createLabel = (field: keyof ReservationFormValueT): string => {
    return constructReservationFieldLabel(t, reserveeType, field);
  };

  const getFieldError = (field: keyof ReservationFormValueT): string | undefined => {
    return translateReserveeFormError(t, createLabel(field), errors[field]);
  };

  const municipalityOptionList = Object.values(MunicipalityChoice).map((value) => ({
    label: t(`common:municipalities.${value.toUpperCase()}`),
    value: value,
  }));

  const fieldList = getReservationFormFields({
    formType: reservationUnit.reservationForm,
    reserveeType,
  });
  const organisationOnlySet = new Set(["reserveeIdentifier", "reserveeOrganisationName"]);
  const organisationFieldList = fieldList.filter((x) => organisationOnlySet.has(x));
  const otherFieldList = fieldList.filter((x) => !organisationOnlySet.has(x));
  const showMunicipality = otherFieldList.some((x) => x === "municipality");
  const isOrganisation = reserveeType === ReserveeType.Nonprofit || reserveeType === ReserveeType.Company;

  return (
    <StyledAutoGrid data-testid="reservation__form--reservee-info" className={className} style={style}>
      <Subheading>{t("reservationCalendar:reserverInfo")}</Subheading>
      {isTypeSelectable && (
        <CustomerTypeSelector name="reserveeType" control={control} required error={reserveeTypeError} />
      )}
      {reserveeType === ReserveeType.Nonprofit ? (
        <GroupHeading>{t("reservationApplication:label.headings.nonprofitInfo")}</GroupHeading>
      ) : reserveeType === ReserveeType.Company ? (
        <GroupHeading>{t("reservationApplication:label.headings.companyInfo")}</GroupHeading>
      ) : null}
      {reserveeType != null && isOrganisation ? (
        <>
          {showMunicipality && (
            <ControlledSelect
              name="municipality"
              id={constructReservationFieldId("municipality")}
              label={createLabel("municipality")}
              error={getFieldError("municipality")}
              control={control}
              required
              options={municipalityOptionList}
              hasStrongLabel
            />
          )}
          {organisationFieldList.map((field) => (
            <Fragment key={`key-${field}-container`}>
              <ReservationFormField field={field} reserveeType={reserveeType} form={form} />
            </Fragment>
          ))}
          {reserveeType === ReserveeType.Nonprofit && (
            <StyledCheckboxWrapper>
              <ControlledCheckbox
                name="reserveeIsUnregisteredAssociation"
                id={constructReservationFieldId("reserveeIsUnregisteredAssociation")}
                control={control}
                label={createLabel("reserveeIsUnregisteredAssociation")}
                error={getFieldError("reserveeIsUnregisteredAssociation")}
              />
            </StyledCheckboxWrapper>
          )}
          <GroupHeading>{t("reservationApplication:label.headings.contactInfo")}</GroupHeading>
        </>
      ) : null}
      {otherFieldList.map((field) => (
        <Fragment key={`key-${field}-container`}>
          <ReservationFormField field={field} reserveeType={reserveeType} form={form} />
        </Fragment>
      ))}
      {showMunicipality && !isOrganisation && (
        <ControlledSelect
          name="municipality"
          id={constructReservationFieldId("municipality")}
          label={createLabel("municipality")}
          error={getFieldError("municipality")}
          control={control}
          required
          options={municipalityOptionList}
          hasStrongLabel
        />
      )}
    </StyledAutoGrid>
  );
}

export const RESERVATION_META_FIELDS_FRAGMENT = gql`
  fragment ReservationFormFields on ReservationNode {
    id
    reserveeFirstName
    reserveeLastName
    reserveeEmail
    reserveePhone
    reserveeType
    reserveeOrganisationName
    reserveeIdentifier
    ageGroup {
      id
      pk
      maximum
      minimum
    }
    purpose {
      id
      pk
      nameFi
      nameEn
      nameSv
    }
    municipality
    numPersons
    name
    description
    freeOfChargeReason
    applyingForFreeOfCharge
    reservationUnit {
      reservationForm
    }
  }
`;
