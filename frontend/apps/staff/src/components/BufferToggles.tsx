import React from "react";
import { Controller, useFormContext } from "react-hook-form";
import { Checkbox, Tooltip } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import { Flex } from "ui/src/styled";

type BufferControllerProps = Readonly<{
  name: "enableBufferTimeBefore" | "enableBufferTimeAfter";
  seconds: number;
  control: ReturnType<typeof useFormContext>["control"];
}>;

function BufferController({ name, seconds, control }: BufferControllerProps) {
  const { t } = useTranslation();

  const translationKeyName = name.replace("enableB", "b");
  const label = t(`reservationApplication:buffers.${translationKeyName}`, {
    minutes: seconds / 60,
  });
  return (
    <Controller
      name={name}
      control={control}
      render={({ field: { value, onChange } }) => (
        <Checkbox
          id={name}
          checked={String(value) === "true"}
          label={label}
          value={String(value)}
          onChange={() => {
            onChange(!value);
          }}
          style={{ marginTop: 0 }}
        />
      )}
    />
  );
}

export function BufferToggles({ before, after }: Readonly<{ before: number; after: number }>) {
  const { t } = useTranslation();
  const { control } = useFormContext();

  if (before === 0 && after === 0) {
    return null;
  }

  return (
    <Flex $gap="s">
      <Flex $gap="xs" $direction="row">
        {t("reservationApplication:buffers.label")}
        <Tooltip>{t("reservationApplication:buffers.tooltip")}</Tooltip>
      </Flex>
      {before !== 0 && <BufferController name="enableBufferTimeBefore" control={control} seconds={before} />}
      {after !== 0 && <BufferController name="enableBufferTimeAfter" control={control} seconds={after} />}
    </Flex>
  );
}
