import React, { useId } from "react";
import { useController } from "react-hook-form";
import type { Control, FieldValues, Path, UseControllerProps } from "react-hook-form";
import { defaultFilter, Select } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import { useSearchParams } from "next/navigation";
import { convertOptionToHDS, filterNonNullable, toNumber } from "ui/src/modules/helpers";
import { useSetSearchParams } from "@/hooks/useSetSearchParams";

type MultiSelectFilterProps = Readonly<{
  name: string;
  options: Readonly<Array<{ label: string; value: string | number }>>;
  style?: React.CSSProperties;
  className?: string;
  isSearchEnabled?: boolean;
}>;

export function MultiSelectFilter(props: MultiSelectFilterProps): React.ReactElement {
  const { name } = props;
  const searchParams = useSearchParams();
  const setParams = useSetSearchParams();

  const filter = searchParams.getAll(name);

  const setFilter: (value: string[]) => Promise<void> = async (value) => {
    const params = new URLSearchParams(searchParams);
    params.delete(name);
    for (const item of value) {
      params.append(name, item);
    }
    await setParams(params);
  };
  return <BaseMultiSelectFilter {...props} filter={filter} setFilter={setFilter} />;
}

type BaseMultiSelectFilterProps = Readonly<
  MultiSelectFilterProps & {
    filter: string[];
    setFilter: (value: string[]) => void;
    isSearchEnabled?: boolean;
  }
>;

function BaseMultiSelectFilter({
  name,
  options,
  filter,
  setFilter,
  isSearchEnabled,
  ...rest
}: BaseMultiSelectFilterProps): React.ReactElement {
  const { t } = useTranslation();
  const label = t(`filters:label.${name}`);
  const placeholder = t(`filters:placeholder.${name}`);
  const id = useId();
  return (
    <Select
      {...rest}
      id={id}
      clearable
      multiSelect
      filter={isSearchEnabled ? defaultFilter : undefined}
      texts={{
        label,
        placeholder,
      }}
      noTags
      options={options.map((option) => convertOptionToHDS(option))}
      disabled={options.length === 0}
      value={options.filter((v) => filter.includes(v.value.toString())).map((option) => convertOptionToHDS(option))}
      onChange={(selected) => {
        const valueList = selected.map((x) => x.value);
        setFilter(valueList);
      }}
    />
  );
}

type ControlledMultiSelectFilterProps<T extends FieldValues> = Readonly<
  UseControllerProps<T> &
    Omit<MultiSelectFilterProps, "name"> & {
      name: Path<T>;
      control: Control<T>;
      isSearchEnabled?: boolean;
    }
>;

/// A form controlled variant. It changes the form value, not the search params.
export function ControlledMultiSelectFilter<T extends FieldValues>({
  name,
  options,
  control,
  style,
  className,
  isSearchEnabled = false,
}: ControlledMultiSelectFilterProps<T>): React.ReactElement {
  const {
    field: { value, onChange },
  } = useController({ name, control });

  const setFilter = (value: string[]) => {
    if (typeof options[0]?.value === "number") {
      const values = filterNonNullable(value.map((v) => toNumber(v)));
      onChange(values);
    } else {
      onChange(value);
    }
  };

  // HDS select uses only strings, but the values are often numbers.
  const convertedValueList: string[] = Array.isArray(value) ? value.map((v: unknown) => v?.toString()) : [];

  return (
    <BaseMultiSelectFilter
      name={name}
      options={options}
      style={style}
      className={className}
      filter={convertedValueList}
      setFilter={setFilter}
      isSearchEnabled={isSearchEnabled}
    />
  );
}
