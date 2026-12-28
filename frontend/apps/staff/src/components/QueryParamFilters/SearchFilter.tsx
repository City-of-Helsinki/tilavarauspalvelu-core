import { useController } from "react-hook-form";
import type { Control, FieldValues, Path, UseControllerProps } from "react-hook-form";
import { TextInput } from "hds-react";
import { useTranslation } from "next-i18next/pages";

type SearchFilterProps = {
  name: string;
  labelKey?: string;
};

type ControlledSearchFilterProps<T extends FieldValues> = Readonly<
  UseControllerProps<T> &
    Omit<SearchFilterProps, "name"> & {
      name: Path<T>;
      control: Control<T>;
    }
>;

export function ControlledSearchFilter<T extends FieldValues>({
  name,
  labelKey,
  control,
}: ControlledSearchFilterProps<T>): React.ReactElement {
  const {
    field: { value, onChange },
  } = useController({ name, control });

  const { t } = useTranslation();
  const label = t(`filters:label.${labelKey ?? name}`);
  const placeholder = t(`filters:placeholder.${name.toString()}`);
  return (
    <TextInput
      label={label}
      id={name}
      onChange={(evt) => onChange(evt.target.value)}
      value={value ?? ""}
      placeholder={placeholder}
    />
  );
}
