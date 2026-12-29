import React, { useEffect, useRef } from "react";
import { Controller, useWatch } from "react-hook-form";
import type { Control, UseFormReturn } from "react-hook-form";
import { addDays, addYears, startOfDay, subDays } from "date-fns";
import { Fieldset, Notification, RadioButton, SelectionGroup } from "hds-react";
import { capitalize } from "lodash-es";
import { useTranslation } from "next-i18next/pages";
import dynamic from "next/dynamic";
import styled from "styled-components";
import {
  ControlledDateInput,
  ControlledNumberInput,
  ControlledSelect,
  ControlledCheckbox,
} from "ui/src/components/form";
import { Sanitize } from "ui/src/components/Sanitize";
import { formatDate, parseUIDate } from "ui/src/modules/date-utils";
import { formatters as getFormatters } from "ui/src/modules/number-formatters";
import { AutoGrid, Flex, H5 } from "ui/src/styled";
import { PaymentType, PriceUnit } from "@gql/gql-types";
import { getTranslatedError } from "@/modules/helpers";
import { isShownPaidPricing } from "@/schemas";
import type { ReservationUnitEditFormValues } from "@/schemas";
import { EditAccordion } from "./styled";

const RichTextInput = dynamic(async () => (await import("@/components/RichTextInput")).RichTextInput, {
  ssr: false,
});

const SummaryList = styled.dl`
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(11rem, 1fr));
  gap: var(--spacing-s) var(--spacing-m);
  margin: 0;
  padding: var(--spacing-m);
  background: var(--color-black-5);

  dt {
    font-size: var(--fontsize-body-s);
  }

  dd {
    margin: 0;
  }
`;

const SummaryFullRow = styled.div`
  grid-column: 1 / -1;
`;

type PricingFormValues = ReservationUnitEditFormValues["pricings"][number];

export type TaxLevelOption = {
  label: string;
  pk: number;
  // The rate of the tax level today
  percentage: number;
};

export type SalesItemOption = {
  label: string;
  pk: number;
  taxLevel: number;
};

type PricingOptionsProps = {
  taxLevelOptions: TaxLevelOption[];
  salesItemOptions: SalesItemOption[];
  pricingTermsOptions: Array<{ value: string; label: string }>;
};

// The generated enum is in alphabetical order. Show the units from the shortest to the longest.
// A Record makes the type check fail if a new PriceUnit value has no sort index.
const PRICE_UNIT_SORT_INDEX: Record<PriceUnit, number> = {
  [PriceUnit.Per_15Mins]: 0,
  [PriceUnit.Per_30Mins]: 1,
  [PriceUnit.PerHour]: 2,
  [PriceUnit.PerHalfDay]: 3,
  [PriceUnit.PerDay]: 4,
  [PriceUnit.PerWeek]: 5,
  [PriceUnit.Fixed]: 6,
};

// The number input sets the price to null when it is empty
export function formatNetPrice(price: number | null, taxPercentage: number | undefined): string {
  if (price == null || taxPercentage == null || Number.isNaN(price)) {
    return "";
  }
  const net = (price * 100) / (100 + taxPercentage);
  return getFormatters("fi").currencyWithDecimals?.format(net) ?? "";
}

export function PricingSection({
  form,
  taxLevelOptions: taxLevelOptionList,
  salesItemOptions: salesItemOptionList,
  pricingTermsOptions: pricingTermsOptionList,
}: Readonly<PricingOptionsProps & { form: UseFormReturn<ReservationUnitEditFormValues> }>) {
  const { t } = useTranslation();
  const { control, formState } = form;
  const { errors } = formState;
  const pricingList = useWatch({ control, name: "pricings" });
  const hasFuturePricing = useWatch({ control, name: "hasFuturePricing" });
  const isSharedPricingGroup = useWatch({ control, name: "isSharedPricingGroup" });
  const pricingTerms = useWatch({ control, name: "pricingTerms" });
  useCopyCurrentPricingToFuture(form);

  const hasErrors = errors.pricings != null || errors.paymentType != null || errors.pricingTerms != null;

  if (isSharedPricingGroup) {
    return (
      <EditAccordion isForcedOpen={hasErrors} heading={t("reservationUnitEditor:label.pricings")}>
        <Flex $gap="s">
          <Notification label={t("reservationUnitEditor:label.sharedPricingGroup")}>
            {t("reservationUnitEditor:label.sharedPricingGroupHelperText")}
          </Notification>
          <PaymentTypeSelect form={form} />
        </Flex>
      </EditAccordion>
    );
  }

  const currentPricing = pricingList.find((p) => !p.isFuture);
  const futurePricingList = pricingList.filter((p) => p.isFuture);
  // The pricing terms are of the reservation unit, so they are shown once, with the first price that has a discount
  const pricingTermsPk = pricingList.find(
    (p) => !p.isReadOnly && isShownPaidPricing(p, { hasFuturePricing }) && p.canApplyForDiscount
  )?.pk;

  const futurePricingFieldList = futurePricingList.map((pricing) => (
    <PricingFields
      key={pricing.pk}
      form={form}
      pricing={pricing}
      isPricingTermsShown={pricing.pk === pricingTermsPk}
      taxLevelOptions={taxLevelOptionList}
      salesItemOptions={salesItemOptionList}
      pricingTermsOptions={pricingTermsOptionList}
    />
  ));

  if (currentPricing?.isReadOnly) {
    const futureBegins = hasFuturePricing ? futurePricingList[0]?.begins : undefined;
    // The saved current price can need pricing terms, and no editable price shows the selector then
    const isCurrentPricingTermsShown =
      pricingTermsPk == null &&
      isShownPaidPricing(currentPricing, { hasFuturePricing }) &&
      currentPricing.canApplyForDiscount;
    return (
      <EditAccordion isForcedOpen={hasErrors} heading={t("reservationUnitEditor:label.pricings")}>
        <Flex $gap="m">
          <section aria-labelledby="current-pricing-heading">
            <H5 as="h3" id="current-pricing-heading" $marginTop="none">
              {t("reservationUnitEditor:label.currentPricing")}
            </H5>
            <PricingSummary
              pricing={currentPricing}
              futureBegins={futureBegins}
              pricingTerms={pricingTerms}
              taxLevelOptions={taxLevelOptionList}
              salesItemOptions={salesItemOptionList}
              pricingTermsOptions={pricingTermsOptionList}
            />
          </section>
          <PaymentTypeSelect form={form} />
          {isCurrentPricingTermsShown && (
            <PricingTermsSelect form={form} pricingTermsOptions={pricingTermsOptionList} />
          )}
          <ControlledCheckbox
            control={control}
            name="hasFuturePricing"
            label={t("reservationUnitEditor:label.changePricing")}
          />
          {hasFuturePricing && (
            <Fieldset heading={t("reservationUnitEditor:label.newPricing")}>{futurePricingFieldList}</Fieldset>
          )}
        </Flex>
      </EditAccordion>
    );
  }

  return (
    <EditAccordion isForcedOpen={hasErrors} heading={t("reservationUnitEditor:label.pricings")}>
      <Flex $gap="m">
        {currentPricing != null && (
          <Fieldset heading={t("reservationUnitEditor:label.currentPricing")}>
            <PricingFields
              form={form}
              pricing={currentPricing}
              isPaymentTypeShown
              isPricingTermsShown={currentPricing.pk === pricingTermsPk}
              taxLevelOptions={taxLevelOptionList}
              salesItemOptions={salesItemOptionList}
              pricingTermsOptions={pricingTermsOptionList}
            />
          </Fieldset>
        )}
        <ControlledCheckbox
          control={control}
          name="hasFuturePricing"
          label={t("reservationUnitEditor:label.hasFuturePrice")}
        />
        {hasFuturePricing && (
          <Fieldset heading={t("reservationUnitEditor:label.futurePricing")} border>
            {futurePricingFieldList}
          </Fieldset>
        )}
      </Flex>
    </EditAccordion>
  );
}

/// The first time the handler adds a future price, it starts as a copy of the current price.
/// The copy is made once, so the changes of the handler stay if the future price is hidden and shown again.
function useCopyCurrentPricingToFuture(form: UseFormReturn<ReservationUnitEditFormValues>): void {
  const { control, getValues, setValue } = form;
  const hasFuturePricing = useWatch({ control, name: "hasFuturePricing" });
  const isCopiedRef = useRef(getValues("pricings").some((p) => p.isFuture && p.pk > 0));

  useEffect(() => {
    if (!hasFuturePricing || isCopiedRef.current) {
      return;
    }
    isCopiedRef.current = true;
    const pricingList = getValues("pricings");
    const current = pricingList.find((p) => !p.isFuture);
    const futureIndex = pricingList.findIndex((p) => p.isFuture);
    const future = pricingList[futureIndex];
    // The data of the reservation unit can load after the first render, so check here that the future price is not saved
    if (current == null || future == null || future.pk > 0) {
      return;
    }
    setValue(
      `pricings.${futureIndex}`,
      {
        ...future,
        isPaid: current.isPaid,
        price: current.price,
        priceUnit: current.priceUnit,
        taxLevel: current.taxLevel,
        salesItem: current.salesItem,
        canApplyForDiscount: current.canApplyForDiscount,
        hasMaterialPrice: current.hasMaterialPrice,
        materialPriceDescriptionFi: current.materialPriceDescriptionFi,
        materialPriceDescriptionEn: current.materialPriceDescriptionEn,
        materialPriceDescriptionSv: current.materialPriceDescriptionSv,
      },
      { shouldDirty: true }
    );
  }, [hasFuturePricing, getValues, setValue]);
}

/// The payment type is of the reservation unit, not of one price, and a change to it is saved at once
function PricingTermsSelect({
  form,
  pricingTermsOptions: pricingTermsOptionList,
}: Readonly<{
  form: UseFormReturn<ReservationUnitEditFormValues>;
  pricingTermsOptions: PricingOptionsProps["pricingTermsOptions"];
}>) {
  const { t } = useTranslation();
  const { control, formState } = form;
  return (
    <AutoGrid $gap="xs">
      <ControlledSelect
        control={control}
        name="pricingTerms"
        label={t("reservationUnitEditor:label.pricingTerms")}
        required
        options={pricingTermsOptionList}
        error={getTranslatedError(t, formState.errors.pricingTerms?.message)}
        tooltip={t("reservationUnitEditor:tooltip.pricingTerms")}
        isSearchEnabled
      />
    </AutoGrid>
  );
}

function PaymentTypeSelect({ form }: Readonly<{ form: UseFormReturn<ReservationUnitEditFormValues> }>) {
  const { t } = useTranslation();
  const { control, formState } = form;
  const pricingList = useWatch({ control, name: "pricings" });
  const hasFuturePricing = useWatch({ control, name: "hasFuturePricing" });
  const isSharedPricingGroup = useWatch({ control, name: "isSharedPricingGroup" });
  // The prices of a shared pricing group are not edited here, so they do not make the payment type required
  const isRequired = !isSharedPricingGroup && pricingList.some((p) => isShownPaidPricing(p, { hasFuturePricing }));

  const paymentTypeOptionList = Object.values(PaymentType).map((choice) => ({
    label: t(`translation:paymentType.${choice}`),
    value: choice,
  }));

  return (
    <AutoGrid $gap="xs">
      <ControlledSelect
        control={control}
        name="paymentType"
        required={isRequired}
        options={paymentTypeOptionList}
        label={t("reservationUnitEditor:label.paymentType")}
        tooltip={t("reservationUnitEditor:tooltip.paymentType")}
        error={getTranslatedError(t, formState.errors.paymentType?.message)}
      />
    </AutoGrid>
  );
}

function PricingFields({
  form,
  pricing,
  isPaymentTypeShown = false,
  isPricingTermsShown,
  taxLevelOptions: taxLevelOptionList,
  salesItemOptions: salesItemOptionList,
  pricingTermsOptions: pricingTermsOptionList,
}: Readonly<
  PricingOptionsProps & {
    form: UseFormReturn<ReservationUnitEditFormValues>;
    pricing: PricingFormValues;
    isPaymentTypeShown?: boolean;
    isPricingTermsShown: boolean;
  }
>) {
  const { t } = useTranslation();
  const { control, formState, setValue } = form;
  const { errors } = formState;
  const paymentType = useWatch({ control, name: "paymentType" });
  const pricingList = useWatch({ control, name: "pricings" });

  const index = pricingList.findIndex((p) => p.pk === pricing.pk);
  if (index === -1) {
    return null;
  }
  const pricingErrors = errors.pricings?.[index];
  const isSalesItemRequired = paymentType === PaymentType.Online || paymentType === PaymentType.OnlineOrInvoice;

  const today = startOfDay(new Date());
  // The net price changes when the rate of the tax level changes, so it is only shown with today's rate
  const taxPercentage = taxLevelOptionList.find((x) => x.pk === pricing.taxLevel)?.percentage;
  const netPrice = formatNetPrice(pricing.price, taxPercentage);

  const unitPriceOptionList = Object.values(PriceUnit)
    .sort((a, b) => PRICE_UNIT_SORT_INDEX[a] - PRICE_UNIT_SORT_INDEX[b])
    .map((choice) => ({
      label: t(`translation:priceUnit.${choice}`),
      value: choice,
    }));

  return (
    <Flex $gap="s">
      <Controller
        name={`pricings.${index}.isPaid`}
        control={control}
        render={({ field: { value, onChange } }) => (
          <SelectionGroup
            label={t("reservationUnitEditor:label.pricingType")}
            direction="horizontal"
            required
            errorText={getTranslatedError(t, pricingErrors?.isPaid?.message)}
          >
            {(["free", "paid"] as const).map((type) => (
              <RadioButton
                key={type}
                id={`pricingType.${index}.${type}`}
                name={`pricingType.${index}`}
                label={t(`reservationUnitEditor:label.pricingTypes.${type}`)}
                value={type}
                // Nothing is checked before the handler chooses
                checked={value != null && value === (type === "paid")}
                onChange={() => onChange(type === "paid")}
              />
            ))}
          </SelectionGroup>
        )}
      />
      <AutoGrid $gap="xs">
        <ControlledDateInput
          name={`pricings.${index}.begins`}
          control={control}
          label={t("reservationUnitEditor:label.begins")}
          required
          // A new current price can begin in the past, a future price begins tomorrow at the earliest
          minDate={pricing.isFuture ? addDays(today, 1) : addYears(today, -10)}
          maxDate={pricing.isFuture ? undefined : today}
          helperText={t(
            pricing.isFuture
              ? "reservationUnitEditor:label.beginsFutureHelperText"
              : "reservationUnitEditor:label.beginsCurrentHelperText"
          )}
          disableConfirmation
          error={getTranslatedError(t, pricingErrors?.begins?.message)}
        />
      </AutoGrid>
      {pricing.isPaid && (
        <AutoGrid $gap="xs">
          <ControlledNumberInput
            name={`pricings.${index}.price`}
            required
            control={control}
            label={t("reservationUnitEditor:label.price")}
            tooltipText={t("reservationUnitEditor:tooltip.price")}
            helperText={netPrice !== "" ? t("reservationUnitEditor:label.netPrice", { price: netPrice }) : undefined}
            min={0}
            isInteger={false}
            errorText={getTranslatedError(t, pricingErrors?.price?.message)}
          />
          <ControlledSelect
            name={`pricings.${index}.priceUnit`}
            control={control}
            label={t("reservationUnitEditor:label.priceUnit")}
            required
            options={unitPriceOptionList}
            tooltip={t("reservationUnitEditor:tooltip.priceUnit")}
            error={getTranslatedError(t, pricingErrors?.priceUnit?.message)}
          />
          <ControlledSelect
            name={`pricings.${index}.taxLevel`}
            control={control}
            required
            label={t("reservationUnitEditor:label.taxLevel")}
            tooltip={t("reservationUnitEditor:tooltip.taxLevel")}
            options={taxLevelOptionList.map((x) => ({ label: x.label, value: x.pk }))}
            // The sales item must have the same tax level
            afterChange={() => setValue(`pricings.${index}.salesItem`, null)}
            error={getTranslatedError(t, pricingErrors?.taxLevel?.message)}
          />
          <ControlledSelect
            name={`pricings.${index}.salesItem`}
            control={control}
            required={isSalesItemRequired}
            isClearable={!isSalesItemRequired}
            label={t("reservationUnitEditor:label.salesItem")}
            tooltip={t("reservationUnitEditor:tooltip.salesItem")}
            options={salesItemOptionList
              .filter((x) => x.taxLevel === pricing.taxLevel)
              .map((x) => ({ label: x.label, value: x.pk }))}
            error={getTranslatedError(t, pricingErrors?.salesItem?.message)}
          />
        </AutoGrid>
      )}
      {isPaymentTypeShown && <PaymentTypeSelect form={form} />}
      {pricing.isPaid && (
        <ControlledCheckbox
          control={control}
          name={`pricings.${index}.canApplyForDiscount`}
          label={t("reservationUnitEditor:label.canApplyFreeOfCharge")}
          tooltip={t("reservationUnitEditor:tooltip.canApplyFreeOfCharge")}
        />
      )}
      {pricing.isPaid && pricing.canApplyForDiscount && isPricingTermsShown && (
        <PricingTermsSelect form={form} pricingTermsOptions={pricingTermsOptionList} />
      )}
      <ControlledCheckbox
        name={`pricings.${index}.hasMaterialPrice`}
        control={control}
        label={t("reservationUnitEditor:label.hasMaterialPrice")}
      />
      {pricing.hasMaterialPrice && (
        <Flex $gap="xs">
          <MaterialPricingDescription index={index} control={control} language="fi" />
          <MaterialPricingDescription index={index} control={control} language="sv" />
          <MaterialPricingDescription index={index} control={control} language="en" />
        </Flex>
      )}
    </Flex>
  );
}

/// The saved price in effect today, which can not change. A change is made with a new price.
/// Only the values that the price has are shown.
function PricingSummary({
  pricing,
  futureBegins,
  pricingTerms,
  taxLevelOptions: taxLevelOptionList,
  salesItemOptions: salesItemOptionList,
  pricingTermsOptions: pricingTermsOptionList,
}: Readonly<
  PricingOptionsProps & {
    pricing: PricingFormValues;
    /// While a new price is given, the current price ends on the day before it
    futureBegins: string | undefined;
    pricingTerms: string | null;
  }
>) {
  const { t } = useTranslation();
  const formatters = getFormatters("fi");

  const futureBeginsDate = futureBegins != null ? parseUIDate(futureBegins) : null;
  const validUntil = futureBeginsDate != null ? formatDate(subDays(futureBeginsDate, 1)) : null;
  const taxLevel = taxLevelOptionList.find((x) => x.pk === pricing.taxLevel);
  const salesItem = salesItemOptionList.find((x) => x.pk === pricing.salesItem);
  const pricingTermsLabel = pricingTermsOptionList.find((x) => x.value === pricingTerms)?.label;
  const hasDiscount = pricing.isPaid && pricing.canApplyForDiscount;

  return (
    <SummaryList>
      <div>
        <dt>{t("reservationUnitEditor:label.pricingType")}</dt>
        <dd>{t(`reservationUnitEditor:label.pricingTypes.${pricing.isPaid ? "paid" : "free"}`)}</dd>
      </div>
      <div>
        <dt>
          {t(validUntil != null ? "reservationUnitEditor:label.validRange" : "reservationUnitEditor:label.validFrom")}
        </dt>
        <dd>{validUntil != null ? `${pricing.begins}–${validUntil}` : pricing.begins}</dd>
      </div>
      {pricing.isPaid && (
        <>
          <div>
            <dt>{t("reservationUnitEditor:label.priceWithTax")}</dt>
            <dd>{formatters.currencyWithDecimals?.format(pricing.price)}</dd>
          </div>
          {taxLevel != null && (
            <div>
              <dt>{t("reservationUnitEditor:label.priceWithoutTax")}</dt>
              <dd>{formatNetPrice(pricing.price, taxLevel.percentage)}</dd>
            </div>
          )}
          {pricing.priceUnit != null && (
            <div>
              <dt>{t("reservationUnitEditor:label.priceUnit")}</dt>
              <dd>{t(`translation:priceUnit.${pricing.priceUnit}`)}</dd>
            </div>
          )}
          {taxLevel != null && (
            <div>
              <dt>{t("reservationUnitEditor:label.taxLevel")}</dt>
              <dd>{taxLevel.label}</dd>
            </div>
          )}
          {salesItem != null && (
            <div>
              <dt>{t("reservationUnitEditor:label.salesItem")}</dt>
              <dd>{salesItem.label}</dd>
            </div>
          )}
          {hasDiscount && (
            <div>
              <dt>{t("reservationUnitEditor:label.discount")}</dt>
              <dd>{pricingTermsLabel ?? "-"}</dd>
            </div>
          )}
        </>
      )}
      {pricing.hasMaterialPrice && (
        <SummaryFullRow>
          <dt>{t("reservationUnitEditor:label.materialPrice")}</dt>
          <dd>
            <Sanitize html={pricing.materialPriceDescriptionFi} />
          </dd>
        </SummaryFullRow>
      )}
    </SummaryList>
  );
}

type MaterialPricingDescriptionProps = Readonly<{
  control: Control<ReservationUnitEditFormValues>;
  language: "fi" | "sv" | "en";
  index: number;
}>;

function MaterialPricingDescription({ control, language, index }: MaterialPricingDescriptionProps) {
  const { t } = useTranslation();
  const label = t(`reservationUnitEditor:label.materialPriceDescription${capitalize(language)}`);
  return (
    <Controller
      name={`pricings.${index}.materialPriceDescription${capitalize(language)}`}
      control={control}
      render={({ field: { value, onChange }, fieldState: { error } }) => (
        <RichTextInput
          id={label + index}
          errorText={getTranslatedError(t, error?.message)}
          value={value}
          onChange={(val) => onChange(val)}
          required
          label={label}
          helperText={t("reservationUnitEditor:label.materialPriceDescriptionHelperText")}
          maxLength={500}
        />
      )}
    />
  );
}
