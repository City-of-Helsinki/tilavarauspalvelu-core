import React, { useEffect, useId, useRef } from "react";
import { useController } from "react-hook-form";
import type { Control, FieldValues, Path, UseControllerProps } from "react-hook-form";
import { defaultFilter, Select, Tooltip } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import styled from "styled-components";
import type { Option } from "hds-react";
import { convertOptionToHDS, filterNonNullable, getLocalizationLang, toNumber } from "../../modules/helpers";
import { fontMedium } from "../../styled";

const StyledControlledSelect = styled(Select)<{ $hasStrongLabel?: boolean }>`
  /* Used to override the default max-width of HDS Select component, which causes different width fields in the form */
  && {
    max-width: none;
    > label {
      ${({ $hasStrongLabel }) => $hasStrongLabel && fontMedium};
    }
  }
`;

/** A disabled option is shown, but can't be selected. */
type SelectOption = { label: string; value: string | number; disabled?: boolean };

type ControlledSelectProps<T extends FieldValues> = Readonly<
  UseControllerProps<T> & {
    name: Path<T>;
    control: Control<T>;
    label: string;
    options: ReadonlyArray<Readonly<SelectOption>>;
    required?: boolean;
    placeholder?: string;
    error?: string;
    validate?: Record<string, (value: string) => boolean>;
    style?: React.CSSProperties;
    className?: string;
    isClearable?: boolean;
    tooltip?: string;
    helper?: string;
    isMultiselect?: boolean;
    disabled?: boolean;
    isSearchEnabled?: boolean;
    afterChange?: (value: string | number | Array<string | number> | undefined) => void;
    id?: string;
    hasStrongLabel?: boolean;
  }
>;

const toHDSValue = (
  opts: ReadonlyArray<Readonly<SelectOption>>,
  val: string | number | Array<string | number> | undefined
): Array<Partial<Option>> => {
  if (val == null) {
    return [];
  }
  if (Array.isArray(val)) {
    const keyValueList = filterNonNullable(val.map((v) => opts.find((o) => o.value === v)));
    return keyValueList.map((option) => convertOptionToHDS(option));
  }
  return opts.filter((o) => o.value === val).map((option) => convertOptionToHDS(option));
};

export function ControlledSelect<T extends FieldValues>({
  name,
  label,
  control,
  required,
  options,
  error,
  placeholder,
  validate,
  style,
  className,
  isClearable,
  tooltip,
  helper: assistive,
  isMultiselect,
  disabled,
  afterChange,
  isSearchEnabled,
  hasStrongLabel,
  id,
  ...rest
}: ControlledSelectProps<T>): React.ReactElement {
  const { t, i18n } = useTranslation();
  const language = getLocalizationLang(i18n.language);
  // HDS Select makes its id from a module counter. That id differs between server and client, so give a stable one.
  const generatedId = useId();

  const {
    field: { value, onChange },
  } = useController({ name, control, rules: { required, validate } });

  // HDS Select builds its state again when its props change, and a pick changes the value prop.
  // This drops the focus that HDS moves back to the button after a pick. So move it back here after the render.
  const buttonRef = useRef<HTMLButtonElement>(null);
  const isFocusPendingRef = useRef(false);
  useEffect(() => {
    if (isFocusPendingRef.current) {
      isFocusPendingRef.current = false;
      buttonRef.current?.focus();
    }
  });

  const handleChange = (selection: Option[]) => {
    if (!isClearable && selection.length === 0) {
      return;
    }
    if (isMultiselect && Array.isArray(selection)) {
      const valueList = filterNonNullable(
        selection
          .map((x) => x.value)
          .map((x) => {
            if (typeof options[0]?.value === "number") {
              return toNumber(x);
            }
            return x;
          })
      );
      onChange(valueList);
      afterChange?.(valueList);
    } else if (Array.isArray(selection)) {
      const selectedValue = selection.find(() => true)?.value;
      const convertedValue = typeof options[0]?.value === "number" ? toNumber(selectedValue) : selectedValue;
      isFocusPendingRef.current = true;
      onChange(convertedValue);
      afterChange?.(convertedValue ?? undefined);
    } else {
      throw new TypeError("Invalid selection");
    }
  };

  return (
    <StyledControlledSelect
      {...rest}
      ref={buttonRef}
      id={id ?? generatedId}
      style={style}
      className={className}
      clearable={isClearable ?? false}
      required={required}
      multiSelect={isMultiselect}
      noTags
      filter={isSearchEnabled ? defaultFilter : undefined}
      texts={{
        label,
        placeholder: placeholder ?? t("common:select"),
        error,
        assistive,
        language,
      }}
      tooltip={tooltip != null && tooltip !== "" ? <Tooltip>{tooltip}</Tooltip> : undefined}
      value={toHDSValue(options, value)}
      options={options.map((option) => convertOptionToHDS(option))}
      onChange={handleChange}
      invalid={Boolean(error)}
      disabled={disabled ?? options.length === 0}
      $hasStrongLabel={hasStrongLabel}
    />
  );
}
