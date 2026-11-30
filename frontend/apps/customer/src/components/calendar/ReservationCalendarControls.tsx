import React, { useMemo, useRef } from "react";
import { useController } from "react-hook-form";
import type { SubmitHandler, UseFormReturn } from "react-hook-form";
import { Transition } from "react-transition-group";
import { useMedia } from "react-use";
import { Button, ButtonVariant, IconAngleDown, IconAngleUp, IconCross, IconSize } from "hds-react";
import { maxBy } from "lodash-es";
import { useTranslation } from "next-i18next/pages";
import styled from "styled-components";
import type { TFunction } from "next-i18next/pages";
import { ControlledDateInput } from "ui/src/components/form";
import { ControlledSelect } from "ui/src/components/form/ControlledSelect";
import { breakpoints } from "ui/src/modules/const";
import { parseUIDate, formatDateTimeRange } from "ui/src/modules/date-utils";
import { capitalize, getLocalizationLang } from "ui/src/modules/helpers";
import { Flex, fontBold, fontMedium, fontRegular, SemiBold } from "ui/src/styled";
import type { ReservationTimePickerFieldsFragment } from "@gql/gql-types";
import { LoadingPrice } from "@/components/reservation/LoadingPrice";
import { useReservationPrice } from "@/hooks";
import { getReservationPriceDisplay, getReservationPriceString } from "@/modules/price";
import { getPriceTimeRange } from "@/modules/reservation";
import type { FocusTimeSlot } from "@/modules/reservation";
import type { PendingReservationFormType } from "@/modules/schemas/reservationUnit";

type CommonProps = {
  reservationUnit: ReservationTimePickerFieldsFragment;
  reservationForm: UseFormReturn<PendingReservationFormType>;
  durationOptions: Array<{ label: string; value: number }>;
  startingTimeOptions: Array<{ label: string; value: string }>;
  focusSlot: FocusTimeSlot;
  submitReservation: SubmitHandler<PendingReservationFormType>;
};
type Props =
  | (CommonProps & {
      mode: "create";
      submitButton: React.ReactElement;
    })
  | (CommonProps & {
      mode: "edit";
    });

const ToggleButton = styled.button`
  background: var(--color-white);
  border: 0;
  cursor: pointer;
`;

const TogglerLabel = styled.div``;

const TogglerDate = styled.div`
  ${fontBold}
`;

const Content = styled.div<{ $isAnimated: boolean }>`
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(10rem, 1fr));
  gap: var(--spacing-xs);
  /* buttons and selects are different sizes, dont stretch them */
  align-items: end;

  ${({ $isAnimated }) =>
    $isAnimated &&
    `
    max-height: 0;
    transition: max-height 0.5s ease-out;

    &.entering,
    &.entered {
      max-height: 600px;
      padding: var(--spacing-s) 0 var(--spacing-m) 0;
    }

    &.exiting,
    &.entering {
      overflow-y: hidden;
    }
  `}
  /* necessary but not a fan of doing it like this, make a separate component or use html defaults */
  label {
    ${fontMedium};
  }
`;

const PriceWrapper = styled.div`
  display: grid;
  grid-template-columns: subgrid;
`;

const Price = styled.div`
  ${fontRegular};
  font-size: var(--fontsize-body-l);
  line-height: var(--lineheight-l);
`;

function TogglerLabelContent({
  areControlsVisible,
  togglerLabel,
  t,
  price,
  isPriceLoading,
}: {
  areControlsVisible: boolean;
  togglerLabel: string;
  t: TFunction;
  price: string | null;
  isPriceLoading: boolean;
}) {
  if (areControlsVisible) {
    return <div>&nbsp;</div>;
  }
  return (
    <>
      <TogglerDate>{togglerLabel}</TogglerDate>
      {(price != null || isPriceLoading) && (
        <div>
          {/* Browser translation replaces bare text nodes, and React then fails to remove them */}
          <span>{t("common:price")}: </span>
          <LoadingPrice price={price} isLoading={isPriceLoading} />
        </div>
      )}
    </>
  );
}

export function ReservationCalendarControls({
  reservationUnit,
  mode,
  reservationForm,
  durationOptions,
  focusSlot,
  startingTimeOptions,
  submitReservation,
  ...rest
}: Props): React.ReactElement {
  const { t, i18n } = useTranslation();
  const lang = getLocalizationLang(i18n.language);
  const isMobile = useMedia(`(max-width: ${breakpoints.m})`, false);

  const { control, watch, handleSubmit } = reservationForm;
  const formDate = watch("date");
  const dateValue = useMemo(() => parseUIDate(formDate ?? ""), [formDate]);
  const duration = watch("duration");
  const time = watch("time");

  const priceTimeRange = getPriceTimeRange({ focusSlot, date: formDate, time, duration, startingTimeOptions });
  const { reservationPrice, isLoading: isPriceLoading } = useReservationPrice(reservationUnit.pk, priceTimeRange);
  const price =
    reservationPrice != null
      ? getReservationPriceString(
          t,
          getReservationPriceDisplay(reservationPrice, lang),
          reservationPrice.canApplyForDiscount,
          lang
        )
      : null;

  const lastOpeningDate = maxBy(reservationUnit.reservableTimeSpans, (n) => n?.endDatetime);

  const areControlsVisible = watch("isControlsVisible");
  // nodeRef avoids react-transition-group falling back to findDOMNode (removed in React 19)
  const transitionRef = useRef<HTMLDivElement>(null);

  const submitButton = "submitButton" in rest ? rest.submitButton : null;

  return (
    <form
      noValidate
      onSubmit={handleSubmit(submitReservation)}
      data-testid="reservation-unit__reservation-controls--wrapper"
    >
      <ControlledToggler
        form={reservationForm}
        focusSlot={focusSlot}
        price={price}
        isPriceLoading={isPriceLoading}
        durationOptions={durationOptions}
      />
      {focusSlot.isReservable && !areControlsVisible && <Flex $alignItems="flex-end">{submitButton}</Flex>}
      <Transition
        nodeRef={transitionRef}
        mountOnEnter
        unmountOnExit
        timeout={isMobile ? 500 : 0}
        in={areControlsVisible}
      >
        {(state) => (
          <Content ref={transitionRef} className={state} $isAnimated={isMobile}>
            <ControlledDateInput
              name="date"
              control={control}
              label={t("reservationCalendar:startDate")}
              initialMonth={dateValue ?? new Date()}
              maxDate={lastOpeningDate?.endDatetime ? new Date(lastOpeningDate.endDatetime) : new Date()}
            />
            <div data-testid="calendar-controls__duration">
              <ControlledSelect
                id="calendar-controls__duration"
                name="duration"
                control={control}
                label={t("reservationCalendar:duration")}
                options={durationOptions}
              />
            </div>
            <ControlledSelect
              id="calendar-controls__time"
              name="time"
              label={t("reservationCalendar:startTime")}
              control={control}
              options={startingTimeOptions}
              placeholder={t("common:select")}
            />
            <PriceWrapper>
              {priceTimeRange != null && (price != null || isPriceLoading) && (
                <Price data-testid="calendar-controls__price">
                  <span>{t("common:price")}: </span>
                  <SemiBold>
                    <LoadingPrice price={price} isLoading={isPriceLoading} />
                  </SemiBold>
                </Price>
              )}
            </PriceWrapper>
            <Button
              onClick={() => reservationForm.reset()}
              disabled={!focusSlot}
              variant={ButtonVariant.Secondary}
              iconStart={<IconCross />}
            >
              {t("common:clear")}
            </Button>
            {mode === "create" && submitButton ? (
              <Flex
                style={{
                  gridColumnEnd: "-1",
                }}
              >
                {submitButton}
              </Flex>
            ) : null}
          </Content>
        )}
      </Transition>
    </form>
  );
}

function ControlledToggler({
  form,
  focusSlot,
  price,
  isPriceLoading,
  durationOptions,
}: {
  form: UseFormReturn<PendingReservationFormType>;
  focusSlot: FocusTimeSlot;
  price: string | null;
  isPriceLoading: boolean;
  durationOptions: Array<{ label: string; value: number }>;
}): React.ReactElement {
  const { t, i18n } = useTranslation();
  const { control, watch } = form;

  const duration = watch("duration");

  const togglerLabel = (() => {
    if (!focusSlot.isReservable) {
      return t("reservationCalendar:selectTime");
    }
    const dateStr = capitalize(
      formatDateTimeRange(focusSlot.start, focusSlot.end, { locale: getLocalizationLang(i18n.language) })
    );
    const selected = durationOptions.find((opt) => opt.value === duration);
    const durationStr = selected?.label ?? "";

    return `${dateStr}, ${durationStr}`;
  })();

  const {
    field: { onChange, value },
  } = useController({
    name: "isControlsVisible",
    control,
  });

  return (
    <Flex $alignItems="flex-start" $justifyContent="space-between" $direction="row">
      <TogglerLabel>
        {focusSlot.isReservable ? (
          <TogglerLabelContent
            areControlsVisible={value}
            togglerLabel={togglerLabel}
            t={t}
            price={price}
            isPriceLoading={isPriceLoading}
          />
        ) : (
          <span>{t("reservationCalendar:selectTime")}</span>
        )}
      </TogglerLabel>
      <ToggleButton
        onClick={() => onChange(!value)}
        data-testid="calendar-controls__toggle-button"
        type="button"
        aria-label={value ? t("common:showLess") : t("common:showMore")}
      >
        {value ? <IconAngleDown size={IconSize.Medium} /> : <IconAngleUp size={IconSize.Medium} />}
      </ToggleButton>
    </Flex>
  );
}
