import React from "react";
import { useController } from "react-hook-form";
import type { Control, FieldValues, Path, PathValue, UseControllerProps } from "react-hook-form";
import { Checkbox, Tooltip } from "hds-react";
import styled from "styled-components";
import { filterEmpty } from "../../modules/helpers";
import { fontRegular } from "../../styled";

const StyledCheckbox = styled(Checkbox)`
  && {
    flex-wrap: nowrap;
  }
  && label {
    ${fontRegular};
    line-height: var(--lineheight-l);

    a {
      text-decoration: underline;
      color: var(--color-black);
    }
  }
`;

type ControlledCheckboxProps<T extends FieldValues> = Readonly<
  UseControllerProps<T> & {
    id?: string;
    name: Path<T>;
    control: Control<T>;
    label: string;
    tooltip?: string;
    required?: boolean;
    defaultValue?: PathValue<T, Path<T>>;
    isInverted?: boolean;
    error?: string;
    style?: React.CSSProperties;
    className?: string;
  }
>;

export function ControlledCheckbox<T extends FieldValues>({
  id,
  control,
  name,
  required,
  defaultValue,
  label,
  isInverted,
  error,
  tooltip,
  ...props
}: ControlledCheckboxProps<T>): React.ReactElement {
  const {
    field: { value, onChange },
  } = useController({ control, name, defaultValue, rules: { required } });

  const handleChange = (evt: React.ChangeEvent<HTMLInputElement>) => {
    onChange(isInverted ? !evt.target.checked : evt.target.checked);
  };

  return (
    <StyledCheckbox
      {...props}
      id={id ?? name}
      onChange={handleChange}
      checked={isInverted ? !value : value}
      defaultChecked={typeof defaultValue === "boolean" ? defaultValue : undefined}
      label={label}
      errorText={filterEmpty(error) ?? undefined}
      tooltip={tooltip != null && tooltip !== "" ? <Tooltip>{tooltip}</Tooltip> : undefined}
    />
  );
}
