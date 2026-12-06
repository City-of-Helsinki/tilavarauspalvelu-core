import { useController } from "react-hook-form";
import type { Control, FieldValues, Path, UseControllerProps } from "react-hook-form";
import { useTranslation } from "next-i18next/pages";
import { DecimalInput } from "ui/src/components/form";
import { getTranslatedError } from "@/modules/helpers";

interface ControlledNumberFilterProps<T extends FieldValues> extends UseControllerProps<T> {
  name: Path<T>;
  control: Control<T>;
  isInteger?: boolean;
}

// Accepts a comma or a dot as the decimal separator. The search filters do not accept negative numbers.
export function ControlledNumberFilter<T extends FieldValues>({
  name,
  control,
  isInteger = false,
}: ControlledNumberFilterProps<T>): React.ReactElement {
  const { t } = useTranslation();
  const {
    field: { value, onChange },
    fieldState: { error },
  } = useController({ name, control });

  return (
    <DecimalInput
      id={name}
      label=" "
      value={value}
      onChange={onChange}
      min={0}
      isInteger={isInteger}
      placeholder={t(`filters:placeholder.${name.toString()}`)}
      errorText={getTranslatedError(t, error?.message)}
    />
  );
}
