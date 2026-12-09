import type { Control, FieldPath, FieldValues, Path, UseControllerProps } from "react-hook-form";
import { useFormState } from "react-hook-form";
import { useTranslation } from "next-i18next/pages";
import { ControlledNumberInput } from "ui/src/components/form";
import { getTranslatedError } from "@/modules/helpers";

interface ControlledNumberFilterProps<T extends FieldValues> extends UseControllerProps<T> {
  name: Path<T>;
  control: Control<T>;
  isInteger: boolean;
  deps?: Array<FieldPath<T>>;
}

// The search filters do not accept negative numbers.
export function ControlledNumberFilter<T extends FieldValues>({
  name,
  control,
  isInteger,
  deps,
}: ControlledNumberFilterProps<T>): React.ReactElement {
  const { t } = useTranslation();
  // ControlledNumberInput owns the controller, so read only the error here
  const formState = useFormState({ control, name });
  const { error } = control.getFieldState(name, formState);

  return (
    <ControlledNumberInput
      id={name}
      name={name}
      control={control}
      label=" "
      min={0}
      isInteger={isInteger}
      deps={deps}
      placeholder={t(`filters:placeholder.${name.toString()}`)}
      errorText={getTranslatedError(t, error?.message)}
    />
  );
}
