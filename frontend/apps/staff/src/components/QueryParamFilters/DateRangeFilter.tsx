import React from "react";
import type { ReactElement } from "react";
import { useController } from "react-hook-form";
import type { Control, FieldValues, Path, UseControllerProps } from "react-hook-form";
import { DateInput } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import styled from "styled-components";
import { getTranslatedError } from "@/modules/helpers";

const DateRangeFilterWrapper = styled.div`
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  {/* Reserve room for label with no text so that the inputs are shown in the same row + avoid double border between
   the inputs */}
  [class*="DateInput-module_wrapper"]:nth-child(2) {
    [class*="TextInput-module_inputWrapper"] {
      margin-top: 28px;
      input {
        border-left: 0;
      }
    }
  }
`;

type ControlledDateRangeFilterProps<T extends FieldValues> = Readonly<
  Omit<UseControllerProps<T>, "name"> & {
    nameBegin: Path<T>;
    nameEnd: Path<T>;
    control: Control<T>;
  }
>;

export function ControlledDateRangeFilter<T extends FieldValues>({
  nameBegin,
  nameEnd,
  control,
}: ControlledDateRangeFilterProps<T>): ReactElement {
  const { t } = useTranslation();
  // The schema puts the range error on the end field, so a change in the begin field must validate it again
  const { field: fieldBegin, fieldState: fieldStateBegin } = useController({
    name: nameBegin,
    control,
    rules: { deps: [nameEnd] },
  });
  const { field: fieldEnd, fieldState: fieldStateEnd } = useController({ name: nameEnd, control });

  const beginFilter = fieldBegin.value;
  const endFilter = fieldEnd.value;

  const handleChange = (val: string, paramName: string) => {
    if (paramName === nameBegin) {
      fieldBegin.onChange(val);
    } else if (paramName === nameEnd) {
      fieldEnd.onChange(val);
    }
  };

  const names = { begin: nameBegin, end: nameEnd };
  return (
    <DateRangeFilterWrapper>
      <DateInput
        language="fi"
        id={names.begin}
        label={t(`filters:label.${names.begin.toString()}`)}
        placeholder={t(`filters:placeholder.${names.begin.toString()}`)}
        onChange={(val: string) => handleChange(val, names.begin)}
        value={beginFilter ?? ""}
        errorText={getTranslatedError(t, fieldStateBegin.error?.message)}
      />
      <DateInput
        language="fi"
        id={names.end}
        label={t(`filters:label.${names.end.toString()}`)}
        placeholder={t(`filters:placeholder.${names.end.toString()}`)}
        onChange={(val: string) => handleChange(val, names.end)}
        value={endFilter ?? ""}
        errorText={getTranslatedError(t, fieldStateEnd.error?.message)}
      />
    </DateRangeFilterWrapper>
  );
}
