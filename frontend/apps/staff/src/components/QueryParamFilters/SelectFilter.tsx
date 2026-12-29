import React, { useId, useMemo } from "react";
import { useController } from "react-hook-form";
import type { Control, FieldValues, Path, UseControllerProps } from "react-hook-form";
import { defaultFilter, Select } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import { useSearchParams } from "next/navigation";
import type { Option } from "hds-react";
import { convertOptionToHDS, toNumber } from "ui/src/modules/helpers";
import { useSetSearchParams } from "@/hooks/useSetSearchParams";

type SelectFilterProps = Readonly<{
  name: string;
  options: Readonly<Array<{ label: string; value: string | number }>>;
  shouldSort?: boolean;
  isClearable?: boolean;
  isSearchEnabled?: boolean;
  style?: React.CSSProperties;
}>;

export function SelectFilter(props: SelectFilterProps) {
  const { name, options } = props;
  const searchParams = useSearchParams();
  const setParams = useSetSearchParams();

  const onChange: (value: string | number | null | undefined) => Promise<void> = async (value) => {
    const params = new URLSearchParams(searchParams);
    if (value != null) {
      params.set(name, value.toString());
    } else {
      params.delete(name);
    }
    await setParams(params);
  };

  const value = searchParams.get(name) ?? "";
  const convertedValue = typeof options[0]?.value === "number" ? Number(value) : value;

  return <BaseSelectFilter {...props} value={convertedValue} onChange={onChange} />;
}

type BaseSelectFilterProps = Readonly<
  SelectFilterProps & {
    onChange: (value: string | number | null | undefined) => void;
    value: string | number | null | undefined;
  }
>;
function BaseSelectFilter({
  name,
  options,
  value,
  onChange,
  shouldSort = false,
  isClearable = false,
  isSearchEnabled = false,
  style,
}: BaseSelectFilterProps): React.ReactElement {
  const { t } = useTranslation();
  const label = t(`filters:label.${name}`);
  const placeholder = t("common:select");
  const id = useId();

  const sortedOptionList = useMemo(() => {
    const optionList = [...options];
    if (shouldSort) {
      optionList.sort((a, b) => a.label.toLowerCase().localeCompare(b.label.toLowerCase()));
    }
    return optionList;
  }, [options, shouldSort]);

  const handleChange = (selected: Option[]) => {
    const selectedValue = selected.find(() => true);
    if (typeof options[0]?.value === "number") {
      onChange(toNumber(selectedValue?.value));
    } else {
      onChange(selectedValue?.value);
    }
  };

  return (
    <Select
      id={id}
      texts={{
        label,
        placeholder,
      }}
      options={sortedOptionList.map((option) => convertOptionToHDS(option))}
      onChange={(sel) => handleChange(sel)}
      value={options.find((x) => x.value.toString() === value?.toString())?.value?.toString()}
      clearable={isClearable ?? false}
      filter={isSearchEnabled ? defaultFilter : undefined}
      style={style}
    />
  );
}

type ControlledSelectFilterProps<T extends FieldValues> = Readonly<
  UseControllerProps<T> &
    Omit<SelectFilterProps, "name"> & {
      name: Path<T>;
      control: Control<T>;
      isSearchEnabled?: boolean;
    }
>;

export function ControlledSelectFilter<T extends FieldValues>({
  control,
  ...props
}: ControlledSelectFilterProps<T>): React.ReactElement {
  const { name, isSearchEnabled } = props;
  const {
    field: { value, onChange },
  } = useController({ name, control });

  return (
    <BaseSelectFilter {...props} value={value} onChange={(val) => onChange(val)} isSearchEnabled={isSearchEnabled} />
  );
}
