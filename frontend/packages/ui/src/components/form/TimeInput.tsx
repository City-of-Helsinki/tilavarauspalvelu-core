import React, { forwardRef } from "react";
import type { Ref } from "react";
import { IconAlertCircleFill } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import styled from "styled-components";
import { breakpoints } from "../../modules/const";

const TimeInputContainer = styled.div`
  --border-width: 2px;
  --input-border-color-default: var(--color-black-50);
  --input-border-color-hover: var(--color-black-90);
  --input-border-color-focus: var(--color-black-90);
  --outline-width: 3px;

  display: flex;
  flex-direction: column;
  box-sizing: border-box;

  /* stylelint-disable-next-line property-no-vendor-prefix -- iOS problems */
  -webkit-appearance: none;
  border-radius: 0;

  & > label {
    color: var(--label-color-default, var(--color-black-90));
    display: block;
    font-size: var(--fontsize-body-m);
    font-weight: 500;
    margin-bottom: var(--spacing-3-xs);
  }
  & > input {
    padding: var(--spacing-s);
    border: var(--border-width) solid var(--input-border-color-default);
    font-size: 1.125rem;
    margin-right: auto;
    outline: none;

    max-width: none;
    width: 100%;
    box-sizing: border-box;

    &:focus-within {
      border-color: var(--input-border-color-focus);
      box-shadow: 0 0 0 var(--outline-width) var(--color-focus-outline);
      transform: translateZ(0);
      transition: 85ms ease-out;
      transition-property: box-shadow, transform;
    }
    &:hover {
      border-color: var(--input-border-color-hover);
    }
    &:disabled {
      background-color: var(--color-black-5);
    }
  }

  @media (min-width: ${breakpoints.m}) {
    & > input {
      min-width: 9ch;
      max-width: unset;
    }
  }
`;

const isValid = (value: string): boolean => {
  return value === "" || /^[0-9]{1,2}(:[0-9]{0,2})?$/.test(value);
};

type TimeInputProps = Readonly<
  {
    value?: string;
    label: string;
    error?: string;
  } & React.InputHTMLAttributes<HTMLInputElement>
>;

/// The HDS TimeInput value cannot be changed from code. react-hook-form needs that to reset the value.
export const TimeInput = forwardRef(function TimeInput(
  { error, label, className, style, onChange, onKeyDown, ...props }: TimeInputProps,
  ref: Ref<HTMLInputElement>
) {
  const { t } = useTranslation();
  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    const isNumber = !Number.isNaN(Number(e.key));
    const { value, selectionStart, selectionEnd } = e.currentTarget;

    if (
      e.key === "ArrowRight" ||
      e.key === "ArrowLeft" ||
      e.key === "ArrowUp" ||
      e.key === "ArrowDown" ||
      e.key === "Tab" ||
      e.key === "Enter" ||
      e.key === "Escape" ||
      e.key === "Home" ||
      e.key === "End"
    ) {
      // Navigation keys are allowed.
    } else if (e.key === "Backspace") {
      // Remove the ':' so that Backspace also deletes the digit before it. A selection is not handled.
      if (value.length === 3 && (selectionStart === 2 || selectionStart === 3) && selectionEnd === 3) {
        e.currentTarget.value = value.slice(0, 2);
      }
    } else if (e.key === "Delete") {
      // Delete does not remove the ':' as Backspace does.
    } else if (
      ((e.key === "v" || e.key === "z" || e.key === "x" || e.key === "c" || e.key === "a") && e.ctrlKey) ||
      e.metaKey
    ) {
      // Clipboard, undo and select all shortcuts are allowed.
    } else if (e.key !== ":" && !isNumber) {
      e.preventDefault();
    }
    onKeyDown?.(e);
  };

  // When onChange is not called, react-hook-form does not get the value.
  // Known issues: a deleted ':' comes back at once (11:1 -> 11 -> 11:). A ':' between digits (11:11) cannot be deleted.
  const handleOnChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const { value } = e.currentTarget;
    if (value.length === 2 && !value.includes(":")) {
      e.currentTarget.value = `${value}:`;
    }
    // Mostly for a paste, for example 0000 becomes 00:00.
    else if (!value.includes(":") && value.length > 2) {
      const formattedValue = `${value.slice(0, 2)}:${value.slice(2)}`;
      if (isValid(formattedValue)) {
        e.currentTarget.value = formattedValue;
      } else {
        e.preventDefault();
        return;
      }
    } else if (!isValid(value)) {
      e.preventDefault();
      return;
    }
    onChange?.(e);
  };

  return (
    <TimeInputContainer className={className} style={style}>
      <label htmlFor={props.name}>{label}</label>
      <input
        {...props}
        inputMode="numeric"
        pattern="[0-9]:*"
        placeholder={t("common:timePlaceholder")}
        ref={ref}
        // Do not set size. It breaks the CSS styles.
        onKeyDown={handleKeyDown}
        onChange={handleOnChange}
      />
      {error && <FormErrorText>{error}</FormErrorText>}
    </TimeInputContainer>
  );
});

// The div around the svg is necessary. Without it, the icon scales wrong when the text has many lines.
const ErrorWrapper = styled.div`
  display: flex;
  color: var(--color-error);
  & > div {
    margin-right: var(--spacing-3-xs);
  }
  margin-right: var(--spacing-3-xs);
`;

// A smaller error text than the HDS one. The HDS error doubles the height of this component.
function FormErrorText({ children }: Readonly<{ children: string }>): React.ReactElement {
  return (
    <ErrorWrapper>
      <div>
        <IconAlertCircleFill />
      </div>
      <span>{children}</span>
    </ErrorWrapper>
  );
}
