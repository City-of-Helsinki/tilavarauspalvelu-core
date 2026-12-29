import React from "react";
import { useController } from "react-hook-form";
import type { FieldValues, Path, UseControllerProps } from "react-hook-form";
import { IconAlertCircleFill } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import styled from "styled-components";
import { timeToMinutes } from "../../modules/date-utils";
import { ControlledSelect } from "./ControlledSelect";

type TimeRangePickerProps<T extends FieldValues> = Readonly<
  Omit<UseControllerProps<T>, "name" | "disabled"> & {
    names: { begin: Path<T>; end: Path<T> };
    error?: string;
    required?: { begin?: boolean; end?: boolean };
    disabled?: { begin?: boolean; end?: boolean };
    labels?: { begin?: string; end?: string };
    commonLabel?: string;
    placeholders?: { begin?: string; end?: string };
    clearable?: { begin?: boolean; end?: boolean };
  }
>;

type PopulateTimesProps = {
  beginHour?: number;
  endHour?: number;
  intervalMinutes?: number;
};

const StartBeforeEndError = styled.div`
  grid-column: span 2;
  color: var(--color-error);
  margin-top: var(--spacing-2-xs);
  display: flex;
`;

type Option = {
  label: string;
  value: string;
};
function populateTimes(populateTimesProps?: PopulateTimesProps): Option[] {
  const beginHour = populateTimesProps?.beginHour ?? 0;
  const endHour = populateTimesProps?.endHour ?? 23.98;
  const interval = populateTimesProps?.intervalMinutes ?? 30;
  const timeList: Option[] = [];
  let hour = beginHour ?? 0;
  let minute = beginHour % 1 ? (beginHour % 1) * 60 : 0;

  while (hour < endHour) {
    const label = `${hour.toString().padStart(2, "0")}:${minute.toString().padStart(2, "0")}`;
    timeList.push({
      label: `${hour.toString().padStart(2, "0")}:${minute.toString().padStart(2, "0")}`,
      value: label,
    });
    minute += interval;
    if (minute >= 60) {
      minute = 0;
      hour += 1;
    }
  }
  return timeList;
}

/// Two selects for a begin and an end time in 30 minute steps. They have no wrapper element.
/// An end time that is not after the begin time shows an error, but the parent form stays valid.
export function TimeRangePicker<T extends FieldValues>({
  control,
  names,
  required,
  labels,
  placeholders,
  clearable,
}: TimeRangePickerProps<T>): React.ReactElement | null {
  const { field: beginField } = useController({
    control,
    name: names?.begin,
    rules: { required: required?.begin },
  });
  const { field: endField } = useController({
    control,
    name: names?.end,
    rules: { required: required?.end },
  });
  const { t } = useTranslation();

  const populatedTimeOptionList = populateTimes();
  const endTimeIsBeforeStartTime =
    beginField.value && endField.value && timeToMinutes(beginField.value) >= timeToMinutes(endField.value);

  if (control == null) {
    return null;
  }

  return (
    <>
      <ControlledSelect
        name={names.begin}
        control={control}
        label={labels?.begin ?? t("common:beginLabel")}
        placeholder={placeholders?.begin}
        options={populatedTimeOptionList}
        required={required?.begin}
        isClearable={clearable?.begin}
        data-testid="search-form__filter--fields--timeBegin"
      />
      <ControlledSelect
        name={names.end}
        control={control}
        label={labels?.end ?? t("common:endLabel")}
        placeholder={placeholders?.end}
        options={populatedTimeOptionList}
        required={required?.end}
        isClearable={clearable?.end}
        data-testid="search-form__filter--fields--timeEnd"
      />
      {endTimeIsBeforeStartTime && (
        <StartBeforeEndError>
          <IconAlertCircleFill />
          <span>{t("searchForm:beginTimeIsBeforeEndTime")}</span>
        </StartBeforeEndError>
      )}
    </>
  );
}
