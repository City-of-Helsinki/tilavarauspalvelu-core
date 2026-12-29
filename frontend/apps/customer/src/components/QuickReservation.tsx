import React, { useMemo } from "react";
import type { SubmitHandler, UseFormReturn } from "react-hook-form";
import { Button, ButtonSize } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import styled from "styled-components";
import { ControlledDateInput } from "ui/src/components/form";
import { ControlledSelect } from "ui/src/components/form/ControlledSelect";
import { breakpoints } from "ui/src/modules/const";
import { parseUIDate, formatDate } from "ui/src/modules/date-utils";
import { getLocalizationLang } from "ui/src/modules/helpers";
import { Flex, fontMedium, H4, NoWrap } from "ui/src/styled";
import type { ReservationTimePickerFieldsFragment } from "@gql/gql-types";
import { Carousel } from "@/components/Carousel";
import { LoadingPrice } from "@/components/reservation/LoadingPrice";
import { useReservationPrice } from "@/hooks";
import { getReservationPriceDisplay, getReservationPriceString } from "@/modules/price";
import type { FocusTimeSlot } from "@/modules/reservation";
import { getLastPossibleReservationDate } from "@/modules/reservationUnit";
import type { PendingReservationFormType } from "@/modules/schemas/reservationUnit";

type QuickReservationProps = Readonly<{
  reservationUnit: ReservationTimePickerFieldsFragment;
  subventionSuffix: React.ReactElement | undefined;
  reservationForm: UseFormReturn<PendingReservationFormType>;
  durationOptions: Array<{ label: string; value: number }>;
  startingTimeOptions: Array<{ label: string; value: string }>;
  focusSlot: FocusTimeSlot | null;
  nextAvailableTime: Date | null;
  submitReservation: SubmitHandler<PendingReservationFormType>;
  LoginAndSubmit: React.ReactElement;
  className?: string;
  style?: React.CSSProperties;
}>;

const Form = styled.form`
  background-color: var(--color-gold-light);
  padding: var(--spacing-m);
  display: flex;
  flex-direction: column;
  gap: var(--spacing-s);
  justify-content: space-between;

  @media (min-width: ${breakpoints.m}) {
    /* grid resize causes issues, so use fixed width */
    width: calc(390px - var(--spacing-m) * 2);
  }
`;

const Price = styled.div`
  display: inline-grid;
  padding-bottom: var(--spacing-m);
  height: var(--spacing-m);
`;

const Selects = styled.div`
  display: grid;
  gap: var(--spacing-m);
  grid-template-columns: 1fr;

  @media (min-width: ${breakpoints.s}) {
    grid-template-columns: 1fr 1fr;
  }
`;

const PriceValue = styled.span`
  ${fontMedium}
`;

const Subheading = styled.div`
  font-size: var(--fontsize-heading-xs);
`;

const SLOT_HEIGHT = "32px";
const SLOT_ROW_GAP = "var(--spacing-s)";

const SlotGroup = styled.ul`
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  grid-template-columns: repeat(4, 50px);
  /* Always keep space for two rows, so that the layout does not jump when the number of times changes */
  grid-template-rows: repeat(2, ${SLOT_HEIGHT});
  gap: ${SLOT_ROW_GAP} var(--spacing-2-xs);
  justify-content: center;

  @media (min-width: ${breakpoints.s}) {
    gap: ${SLOT_ROW_GAP} var(--spacing-s);
  }
`;

const Slot = styled(Flex).attrs({
  $gap: "none",
  $justifyContent: "center",
  $alignItems: "center",
  as: "li",
})<{ $active: boolean }>`
  box-sizing: border-box;
  background-color: var(--color-white);
  font-size: var(--fontsize-body-s);
  height: ${SLOT_HEIGHT};
  border-width: 2px;
  border-style: solid;
  border-color: ${({ $active }) => ($active ? "var(--color-black-80)" : "var(--color-white)")};
`;

const SlotButton = styled.button`
  background-color: transparent;
  cursor: pointer;
  border: none;
  white-space: nowrap;
  user-select: none;
`;

const NoTimes = styled(Flex).attrs({
  $justifyContent: "space-between",
})<{ $isHidden: boolean }>`
  visibility: ${({ $isHidden }) => ($isHidden ? "hidden" : "visible")};
`;

// The text and the times share one grid cell, so that the cell is always as high as the higher one
const TimesOrNoTimes = styled.div`
  display: grid;

  > * {
    grid-area: 1 / 1;
    min-width: 0;
  }
`;

const PriceAndSubmit = styled(Flex).attrs({
  $direction: "row",
  $justifyContent: "space-between",
})<{ $isHidden: boolean }>`
  visibility: ${({ $isHidden }) => ($isHidden ? "hidden" : "visible")};
`;

// Make the slots fit a ~320px wide view
const SlotContainer = styled.div`
  @media (max-width: 350px) {
    position: relative;
    width: 120%;
    left: -10%;
  }
`;

export function QuickReservation({
  reservationUnit,
  subventionSuffix,
  reservationForm,
  focusSlot,
  durationOptions: durationOptionList,
  startingTimeOptions: startingTimeOptionList,
  nextAvailableTime,
  submitReservation,
  LoginAndSubmit,
  className,
  style,
}: QuickReservationProps): React.ReactElement | null {
  const { t, i18n } = useTranslation();
  const lang = getLocalizationLang(i18n.language);
  const { control, watch, handleSubmit } = reservationForm;
  const formDate = watch("date");
  const dateValue = useMemo(() => parseUIDate(formDate ?? ""), [formDate]);
  const duration = watch("duration");

  const { reservationPrice, isLoading: isPriceLoading } = useReservationPrice(
    reservationUnit.pk,
    focusSlot?.isReservable ? focusSlot : null
  );
  const canApplyForDiscount = reservationPrice?.canApplyForDiscount === true;
  const price =
    reservationPrice != null
      ? getReservationPriceString(t, getReservationPriceDisplay(reservationPrice, lang), {
          isDiscountRange: canApplyForDiscount,
          lang,
        })
      : null;

  const lastPossibleDate = getLastPossibleReservationDate(reservationUnit);

  return (
    <Form
      id="quick-reservation"
      noValidate
      onSubmit={handleSubmit(submitReservation)}
      className={className}
      style={style}
    >
      <H4 as="h2" $hasNoMargin>
        {t("reservationCalendar:quickReservation.heading")}
      </H4>
      <Selects>
        <ControlledDateInput
          id="quick-reservation__date"
          name="date"
          control={control}
          label={t("reservationCalendar:startDate")}
          initialMonth={dateValue ?? new Date()}
          maxDate={lastPossibleDate ?? undefined}
          disableConfirmation={false}
        />
        <ControlledSelect
          id="quick-reservation__duration"
          name="duration"
          control={control}
          label={t("reservationCalendar:duration")}
          options={durationOptionList}
        />
      </Selects>

      <Subheading>{t("reservationCalendar:quickReservation.subheading")}</Subheading>
      <SlotContainer>
        <TimeChunkSection
          startingTimeOptions={startingTimeOptionList}
          reservationForm={reservationForm}
          nextAvailableTime={nextAvailableTime}
          durationString={durationOptionList.find((opt) => opt.value === duration)?.label ?? ""}
        />
      </SlotContainer>
      {/* The row is hidden, not removed, when the time is not reservable, so that the layout does not jump */}
      <PriceAndSubmit $isHidden={focusSlot?.isReservable !== true}>
        {/* Without a price, for example after an error, the cell stays empty so that the button keeps its place */}
        <Price data-testid="quick-reservation__price">
          {focusSlot?.isReservable && (price != null || isPriceLoading) && (
            <>
              {/* Browser translation replaces bare text nodes, and React then fails to remove them */}
              <span>{t("common:price")}: </span>
              <PriceValue>
                <LoadingPrice price={price} isLoading={isPriceLoading} />
              </PriceValue>
              <NoWrap>{canApplyForDiscount && subventionSuffix}</NoWrap>
            </>
          )}
        </Price>
        {LoginAndSubmit}
      </PriceAndSubmit>
    </Form>
  );
}

function chunkArray<T>(array: T[], size: number): T[][] {
  const result = [];
  let index = 0;

  while (index < array.length) {
    result.push(array.slice(index, size + index));
    index += size;
  }

  return result;
}

function TimeChunkSection({
  startingTimeOptions: startingTimeOptionList,
  reservationForm: form,
  nextAvailableTime,
  durationString,
}: Readonly<
  Pick<QuickReservationProps, "startingTimeOptions" | "reservationForm" | "nextAvailableTime"> & {
    durationString: string;
  }
>) {
  const { t } = useTranslation();
  const { setValue, watch } = form;

  // One carousel slide for each group of 8 times
  const timeChunkList: string[][] = useMemo(() => {
    const itemsPerChunk = 8;

    return chunkArray(
      startingTimeOptionList.map((opt) => opt.label),
      itemsPerChunk
    );
  }, [startingTimeOptionList]);

  const time = watch("time");
  const activeChunk: number = useMemo(() => {
    let runner = 0;
    for (let i = 0; i < timeChunkList.length; i++) {
      if (timeChunkList[i]?.some((item) => item === time)) {
        runner = i;
      }
    }
    return runner;
  }, [timeChunkList, time]);

  const hasTimes = startingTimeOptionList.length > 0;
  const nextAvailableTimeLabel = t("reservationCalendar:quickReservation.nextAvailableTime");

  return (
    <TimesOrNoTimes>
      {/* Always rendered, also when hidden, so that the layout does not jump when the times or the button change */}
      <NoTimes $isHidden={hasTimes}>
        <span>
          {t("reservationCalendar:quickReservation.noTimes", {
            duration: durationString,
          })}
        </span>
        {nextAvailableTime != null ? (
          <Button
            data-testid="quick-reservation__next-available-time"
            type="button"
            size={ButtonSize.Small}
            onClick={(e) => {
              e.preventDefault();
              setValue("date", formatDate(nextAvailableTime), {
                shouldDirty: true,
              });
            }}
          >
            {nextAvailableTimeLabel}
          </Button>
        ) : (
          // Keeps the place of the button when there is no next available time
          <Button type="button" size={ButtonSize.Small} style={{ visibility: "hidden" }}>
            {nextAvailableTimeLabel}
          </Button>
        )}
      </NoTimes>
      {hasTimes && (
        <Carousel shouldHideCenterControls shouldWrapAround={false} slideIndex={activeChunk}>
          {timeChunkList.map((chunk: string[]) => (
            <SlotGroup key={chunk[0]}>
              {chunk.map((value: string) => (
                <Slot $active={watch("time") === value} key={value}>
                  <SlotButton
                    data-testid="quick-reservation__slot"
                    onClick={() => setValue("time", value, { shouldDirty: true })}
                    type="button"
                    aria-pressed={watch("time") === value ? "true" : "false"}
                  >
                    {value}
                  </SlotButton>
                </Slot>
              ))}
            </SlotGroup>
          ))}
        </Carousel>
      )}
    </TimesOrNoTimes>
  );
}
