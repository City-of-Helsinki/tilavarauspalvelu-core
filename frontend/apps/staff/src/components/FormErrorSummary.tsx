import React, { useEffect, useRef } from "react";
import type { FieldErrors, FieldValues } from "react-hook-form";
import { Notification } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import styled from "styled-components";

type FormErrorSummaryProps<T extends FieldValues> = Readonly<{
  fieldNamePrefix?: string;
  errors: FieldErrors<T>;
}>;

const Wrapper = styled.div`
  margin: var(--spacing-m) 0;
`;

function cleanUpFieldName(fieldName?: string): string | null {
  if (!fieldName) {
    return null;
  }
  if (fieldName.endsWith(".")) {
    return fieldName.slice(0, -1);
  }
  return fieldName;
}

export function FormErrorSummary<T extends FieldValues>({
  errors,
  fieldNamePrefix,
}: FormErrorSummaryProps<T>): React.ReactElement | null {
  const { t } = useTranslation();
  const summaryRef = useRef<HTMLDivElement>(null);

  const keyList: string[] = [];
  for (const error in errors) {
    keyList.push(error);
  }

  useEffect(() => {
    summaryRef.current?.focus();
  }, []);

  if (Object.keys(errors).length === 0) {
    return null;
  }

  const cleanPrefix = cleanUpFieldName(fieldNamePrefix);
  const prefix = cleanPrefix != null ? `${cleanPrefix}.` : "errors.";

  return (
    <Wrapper ref={summaryRef} tabIndex={-1}>
      <Notification type="alert" label={t("forms:ErrorSummary.label")}>
        <ul>
          {Object.values(errors).map((err, index: number) => {
            const label = t(`forms:ErrorSummary.errorLabel`, {
              index: index + 1,
            });
            // TODO: The error message is used as part of a translation key.
            // Replace this component when the space and resource pages get the new styles.
            const message: unknown = err?.message;
            const fieldName = typeof message === "string" ? t(`forms:${prefix}${message}`) : "";
            return (
              <li key={keyList[index]}>
                <span>{label}</span>
                {": "}
                {fieldName}
              </li>
            );
          })}
        </ul>
      </Notification>
    </Wrapper>
  );
}
