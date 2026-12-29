import React from "react";
import { useController } from "react-hook-form";
import type { FieldValues, UseControllerProps, UseFormReturn } from "react-hook-form";
import { Checkbox } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import styled from "styled-components";
import { ControlledSelect, ControlledCheckbox, DateTimeInput } from "ui/src/components/form";
import { sort } from "ui/src/modules/helpers";
import { AutoGrid, Flex } from "ui/src/styled";
import { AuthenticationType, ReservationFormType, ReservationStartInterval } from "@gql/gql-types";
import { getTranslatedError } from "@/modules/helpers";
import { BUFFER_TIME_OPTIONS } from "@/schemas";
import type { ReservationUnitEditFormValues } from "@/schemas";
import { CustomNumberInput } from "./CustomNumberInput";
import { FieldGroup } from "./FieldGroup";
import { SpecializedRadioGroup } from "./SpecializedRadioGroup";
import { EditAccordion } from "./styled";

const Indent = styled.div<{ $hasNoIndent: boolean }>`
  ${({ $hasNoIndent }) => ($hasNoIndent ? null : `margin-left: var(--spacing-l);`)}
`;

const Wrapper = styled.div<{ $hasNoMargin: boolean }>`
  ${({ $hasNoMargin }) => ($hasNoMargin ? null : `margin-top: var(--spacing-s);`)}
`;

type ActivationGroupProps<T extends FieldValues> = Readonly<
  UseControllerProps<T> & {
    label: string;
    children: React.ReactNode;
    hasNoIndent?: boolean;
    hasNoMargin?: boolean;
    style?: React.CSSProperties;
    className?: string;
  }
>;

function ActivationGroup<T extends FieldValues>({
  control,
  name,
  label,
  children,
  hasNoIndent = false,
  hasNoMargin = false,
  style,
  className,
}: ActivationGroupProps<T>): React.ReactElement {
  const {
    field: { value, onChange },
  } = useController({ control, name });

  return (
    <Wrapper $hasNoMargin={hasNoMargin} style={style} className={className}>
      <Checkbox id={name} label={label} checked={value} onChange={onChange} />
      {value ? (
        <Wrapper $hasNoMargin={hasNoMargin}>
          <Indent $hasNoIndent={hasNoIndent}>{children}</Indent>
        </Wrapper>
      ) : null}
    </Wrapper>
  );
}

const bufferTimeOptionList = [
  { value: 900, label: "15 minuuttia" },
  { value: 1800, label: "30 minuuttia" },
  { value: 3600, label: "60 minuuttia" },
  { value: 5400, label: "90 minuuttia" },
];

const reservationsMaxDaysBeforeOptionList = [
  { value: 14, label: "2 vko" },
  { value: 30, label: "1 kk" },
  { value: 60, label: "2 kk" },
  { value: 90, label: "3 kk" },
  { value: 182, label: "6 kk" },
  { value: 365, label: "12 kk" },
  { value: 730, label: "24 kk" },
];

export function ReservationUnitSettingsSection({
  form,
  cancellationRuleOptions: cancellationRuleOptionList,
}: Readonly<{
  form: UseFormReturn<ReservationUnitEditFormValues>;
  cancellationRuleOptions: Array<{ value: number; label: string }>;
}>) {
  const { t } = useTranslation();
  const { control, watch, formState } = form;
  const { errors } = formState;

  const reservationStartIntervalOptionList = Object.values(ReservationStartInterval).map((choice) => ({
    value: choice,
    label: t(`translation:reservationStartInterval.${choice}`),
  }));

  const authenticationOptionList = Object.values(AuthenticationType).map((choice) => ({
    value: choice,
    label: t(`translation:authentication.${choice}`),
  }));

  const isDirect = watch("reservationKind") === "DIRECT" || watch("reservationKind") === "DIRECT_AND_SEASON";

  const formOptionList = sort(
    Object.values(ReservationFormType).map((choice) => ({
      value: choice,
      label: t(`translation:reservationForm.${choice}`),
    })),
    (a, b) => a.label.localeCompare(b.label)
  );
  const hasErrors =
    errors.reservationBeginsDate != null ||
    errors.reservationEndsDate != null ||
    errors.reservationBeginsTime != null ||
    errors.reservationEndsTime != null ||
    errors.reservationForm != null ||
    errors.cancellationRule != null ||
    errors.reservationStartInterval != null ||
    errors.reservationsMinDaysBefore != null ||
    errors.reservationsMaxDaysBefore != null ||
    errors.maxReservationDuration != null ||
    errors.minReservationDuration != null;

  const durationOptionList = [
    ...bufferTimeOptionList,
    ...Array.from({ length: (23 - 2) * 2 + 1 })
      .map((_v, i) => 3600 * 2 + i * 1800)
      .map((v) => ({
        value: v,
        label: t("reservationUnitEditor:durationHours", {
          hours: (v / 3600).toLocaleString("fi"),
        }),
      })),
  ];

  return (
    <EditAccordion isForcedOpen={hasErrors} heading={t("reservationUnitEditor:settings")}>
      <AutoGrid $minWidth="18rem">
        {isDirect && (
          <FieldGroup
            heading={t("reservationUnitEditor:publishingSettings")}
            tooltip={t("reservationUnitEditor:tooltip.publishingSettings")}
            style={{ gridColumn: "1 / span 1" }}
          >
            <ActivationGroup
              label={t("reservationUnitEditor:scheduledPublishing")}
              control={control}
              name="hasScheduledPublish"
            >
              <Flex $gap="xs">
                <ActivationGroup
                  label={t("reservationUnitEditor:publishBeginsAt")}
                  control={control}
                  name="hasPublishBegins"
                  hasNoIndent
                  hasNoMargin
                >
                  <DateTimeInput
                    control={control}
                    name={{
                      date: "publishBeginsDate",
                      time: "publishBeginsTime",
                    }}
                    translateError={(err) => getTranslatedError(t, err)}
                  />
                </ActivationGroup>
                <ActivationGroup
                  label={t("reservationUnitEditor:publishEndsAt")}
                  control={control}
                  name="hasPublishEnds"
                  hasNoIndent
                  hasNoMargin
                >
                  <DateTimeInput
                    control={control}
                    name={{ date: "publishEndsDate", time: "publishEndsTime" }}
                    translateError={(err) => getTranslatedError(t, err)}
                  />
                </ActivationGroup>
              </Flex>
            </ActivationGroup>
          </FieldGroup>
        )}
        {isDirect && (
          <FieldGroup
            heading={t("reservationUnitEditor:reservationSettings")}
            tooltip={t("reservationUnitEditor:tooltip.reservationSettings")}
            style={{ gridColumn: "1 / span 1" }}
          >
            <ActivationGroup
              label={t("reservationUnitEditor:scheduledReservation")}
              control={control}
              name="hasScheduledReservation"
            >
              <ActivationGroup
                label={t("reservationUnitEditor:reservationBeginsAt")}
                control={control}
                name="hasReservationBegins"
                hasNoIndent
              >
                <DateTimeInput
                  control={control}
                  name={{
                    date: "reservationBeginsDate",
                    time: "reservationBeginsTime",
                  }}
                  minDate={new Date()}
                  translateError={(err) => getTranslatedError(t, err)}
                />
              </ActivationGroup>
              <ActivationGroup
                label={t("reservationUnitEditor:reservationEndsAt")}
                control={control}
                name="hasReservationEnds"
                hasNoIndent
              >
                <DateTimeInput
                  control={control}
                  name={{
                    date: "reservationEndsDate",
                    time: "reservationEndsTime",
                  }}
                  minDate={new Date()}
                  translateError={(err) => getTranslatedError(t, err)}
                />
              </ActivationGroup>
            </ActivationGroup>
          </FieldGroup>
        )}
        {isDirect && (
          <>
            <ControlledSelect
              control={control}
              name="minReservationDuration"
              options={durationOptionList}
              style={{ gridColumnStart: "1" }}
              required
              label={t("reservationUnitEditor:label.minReservationDuration")}
              error={getTranslatedError(t, errors.minReservationDuration?.message)}
              tooltip={t("reservationUnitEditor:tooltip.minReservationDuration")}
            />
            <ControlledSelect
              control={control}
              name="maxReservationDuration"
              required
              options={durationOptionList}
              label={t("reservationUnitEditor:label.maxReservationDuration")}
              error={getTranslatedError(t, errors.maxReservationDuration?.message)}
              tooltip={t("reservationUnitEditor:tooltip.maxReservationDuration")}
            />
            <ControlledSelect
              control={control}
              name="reservationsMaxDaysBefore"
              options={reservationsMaxDaysBeforeOptionList}
              required
              label={t("reservationUnitEditor:label.reservationsMaxDaysBefore")}
              error={getTranslatedError(t, errors.reservationsMaxDaysBefore?.message)}
              tooltip={t("reservationUnitEditor:tooltip.reservationsMaxDaysBefore")}
            />
            <CustomNumberInput
              name="reservationsMinDaysBefore"
              max={watch("reservationsMaxDaysBefore")}
              min={0}
              form={form}
              required
            />
          </>
        )}
        <ControlledSelect
          control={control}
          name="reservationStartInterval"
          options={reservationStartIntervalOptionList}
          required
          error={getTranslatedError(t, errors.reservationStartInterval?.message)}
          label={t("reservationUnitEditor:label.reservationStartInterval")}
          tooltip={t("reservationUnitEditor:tooltip.reservationStartInterval")}
        />
        <FieldGroup
          heading={t("reservationUnitEditor:bufferSettings")}
          tooltip={t("reservationUnitEditor:tooltip.bufferSettings")}
          style={{ gridColumn: "1 / -1" }}
        >
          <AutoGrid>
            <SpecializedRadioGroup
              name="bufferType"
              options={BUFFER_TIME_OPTIONS}
              control={control}
              hasNoLabel
              hasNoTooltip
            />
            {watch("bufferType") === "bufferTimesSet" && (
              <>
                <ActivationGroup
                  label={t("reservationUnitEditor:bufferTimeBefore")}
                  control={control}
                  name="hasBufferTimeBefore"
                >
                  <ControlledSelect
                    control={control}
                    name="bufferTimeBefore"
                    options={bufferTimeOptionList}
                    label={t("reservationUnitEditor:bufferTimeBeforeDuration")}
                  />
                </ActivationGroup>
                <ActivationGroup
                  label={t("reservationUnitEditor:bufferTimeAfter")}
                  control={control}
                  name="hasBufferTimeAfter"
                >
                  <ControlledSelect
                    control={control}
                    name="bufferTimeAfter"
                    label={t("reservationUnitEditor:bufferTimeAfterDuration")}
                    options={bufferTimeOptionList}
                  />
                </ActivationGroup>
              </>
            )}
          </AutoGrid>
        </FieldGroup>
        <FieldGroup
          heading={t("reservationUnitEditor:cancellationSettings")}
          tooltip={t("reservationUnitEditor:tooltip.cancellationSettings")}
          style={{ gridColumn: "1 / -1", alignItems: "start" }}
        >
          <ActivationGroup
            label={t("reservationUnitEditor:cancellationIsPossible")}
            control={control}
            name="hasCancellationRule"
          >
            <SpecializedRadioGroup
              name="cancellationRule"
              options={cancellationRuleOptionList}
              control={control}
              hasNoLabel
              hasNoTooltip
              hasNoTranslation
            />
          </ActivationGroup>
        </FieldGroup>
        {isDirect && (
          <>
            <ControlledSelect
              control={control}
              name="reservationForm"
              required
              options={formOptionList}
              label={t("reservationUnitEditor:label.reservationForm")}
              error={getTranslatedError(t, errors.reservationForm?.message)}
              tooltip={t("reservationUnitEditor:tooltip.reservationForm")}
            />
            <ControlledSelect
              control={control}
              name="authentication"
              required
              options={authenticationOptionList}
              label={t("reservationUnitEditor:authenticationLabel")}
              tooltip={t("reservationUnitEditor:tooltip.authentication")}
            />
            <CustomNumberInput name="maxReservationsPerUser" min={1} form={form} />
            <FieldGroup
              heading={t("reservationUnitEditor:requireAdultReserveeSettings")}
              tooltip={t("reservationUnitEditor:tooltip.requireAdultReservee")}
              style={{ gridColumn: "1 / -1" }}
            >
              <ControlledCheckbox
                control={control}
                name="requireAdultReservee"
                label={t("reservationUnitEditor:requireAdultReserveeLabel")}
              />
            </FieldGroup>
            <FieldGroup
              heading={t("reservationUnitEditor:handlingSettings")}
              tooltip={t("reservationUnitEditor:tooltip.handlingSettings")}
              style={{ gridColumn: "1 / -1" }}
            >
              <ControlledCheckbox
                control={control}
                name="requireReservationHandling"
                label={t("reservationUnitEditor:requireReservationHandling")}
              />
            </FieldGroup>
          </>
        )}
      </AutoGrid>
    </EditAccordion>
  );
}
