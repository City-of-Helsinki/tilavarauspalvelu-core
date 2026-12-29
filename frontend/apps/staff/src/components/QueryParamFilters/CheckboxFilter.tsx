import React from "react";
import { useController } from "react-hook-form";
import type { Control, FieldValues, Path, UseControllerProps } from "react-hook-form";
import { Checkbox } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import styled from "styled-components";

// "&& > *" needed to position the checkbox and label correctly in the grid block
const CenteredCheckbox = styled(Checkbox)`
  display: grid;
  height: 84px;
  && > * {
    top: var(--spacing-m);
  }
`;

function BaseCheckboxFilter({
  name,
  checked,
  onChange,
}: Readonly<{
  name: string;
  checked: boolean;
  onChange: (value: boolean) => void;
}>): React.ReactElement {
  const { t } = useTranslation();
  return (
    <CenteredCheckbox
      id={name}
      label={t(`filters:label.${name}`)}
      onChange={(e) => onChange(e.target.checked)}
      checked={checked}
    />
  );
}

type ControlledCheckboxFilterProps<T extends FieldValues> = Readonly<
  UseControllerProps<T> & {
    name: Path<T>;
    control: Control<T>;
  }
>;
export function ControlledCheckboxFilter<T extends FieldValues>({
  name,
  control,
}: ControlledCheckboxFilterProps<T>): React.ReactElement {
  const {
    field: { value: checked, onChange },
  } = useController({ name, control });

  return <BaseCheckboxFilter name={name} checked={checked} onChange={onChange} />;
}
