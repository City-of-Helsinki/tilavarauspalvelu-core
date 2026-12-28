import React from "react";
import { useController, useFormContext } from "react-hook-form";
import { RadioButton } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import styled from "styled-components";
import { ErrorText } from "ui/src/components/ErrorText";
import { Flex } from "ui/src/styled";
import { ReserveeType } from "@gql/gql-types";
import type { ApplicationPage3FormValues } from "@/modules/schemas/application";

const Label = styled.p`
  margin: 0;
`;

export function ApplicantTypeSelector(): React.ReactElement {
  const { t } = useTranslation();

  const {
    control,
    formState: { errors },
  } = useFormContext<ApplicationPage3FormValues>();

  const {
    field: { value, onChange },
  } = useController({ name: "applicantType", control });

  const error = errors.applicantType;
  const errorText = error?.message ? t(`application:validation.${error.message}`) : undefined;

  const reserveeTypeChoiceList = [ReserveeType.Nonprofit, ReserveeType.Company, ReserveeType.Individual];
  return (
    <Flex $gap="xs">
      <Label>
        {t("application:Page3.as.prefix")}
        {" *"}
      </Label>
      <div>
        {reserveeTypeChoiceList.map((reserveeType) => (
          <RadioButton
            name={reserveeType}
            key={reserveeType}
            id={reserveeType}
            label={t(`application:Page3.as.type.${reserveeType}`)}
            onClick={() => onChange(reserveeType)}
            checked={value === reserveeType}
          />
        ))}
      </div>
      {errorText && <ErrorText>{errorText}</ErrorText>}
    </Flex>
  );
}
