import React from "react";
import type { UseFormReturn } from "react-hook-form";
import { gql } from "@apollo/client";
import { differenceInMinutes } from "date-fns";
import { Button, ButtonVariant, IconArrowRight, IconCross } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import ErrorComponent from "next/error";
import styled from "styled-components";
import { getLocalizationLang, getTranslation } from "@ui/modules/helpers";
import { ButtonLikeLink } from "ui/src/components/ButtonLikeLink";
import { Sanitize } from "ui/src/components/Sanitize";
import { errorToast } from "ui/src/components/toast";
import { breakpoints } from "ui/src/modules/const";
import { H4 } from "ui/src/styled";
import { useReservationPriceLazyQuery } from "@gql/gql-types";
import type { EditPageReservationFragment } from "@gql/gql-types";
import { QuickReservation } from "@/components/QuickReservation";
import { ReservationTimePicker, ReservationInfoCard } from "@/components/reservation";
import { useAvailableTimes } from "@/hooks";
import { useBlockingReservations } from "@/hooks/useBlockingReservations";
import { useReservableTimes } from "@/hooks/useReservableTimes";
import { isRangeReservable } from "@/modules/reservable";
import {
  convertFormToFocustimeSlot,
  createDateTime,
  getDurationOptions,
  isReservationEditable,
} from "@/modules/reservation";
import type { PendingReservationFormType } from "@/modules/schemas/reservationUnit";
import { getReservationPath } from "@/modules/urls";
import { PinkBox as PinkBoxBase } from "@/styled/reservation";

const StyledCalendarWrapper = styled.div`
  grid-column: 1 / -1;
  margin-bottom: 0;
  @media (min-width: ${breakpoints.l}) {
    grid-column: span 1;
    grid-row: 2 / span 2;
  }
`;

const Form = styled.form`
  grid-column: 1;
`;

const Actions = styled.div`
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: var(--spacing-m);

  @media (min-width: ${breakpoints.s}) {
    flex-direction: row;
  }
`;

const StyledReservationInfoCard = styled(ReservationInfoCard)`
  grid-column: 1 / -1;
  grid-row: 2;

  @media (min-width: ${breakpoints.m}) {
    grid-column-start: unset;
    grid-column-end: -1;
    grid-row: 1;
  }
`;

const StyledQuickReservation = styled(QuickReservation)`
  grid-column: 1 / -1;
  grid-row: 3;

  @media (min-width: ${breakpoints.m}) {
    grid-column-start: unset;
    grid-column-end: -1;
    grid-row: 2;
  }
`;

const PinkBox = styled(PinkBoxBase)`
  grid-column: 1 / -1;
  grid-row: -1;

  @media (min-width: ${breakpoints.l}) {
    grid-column: span 1 / -1;
    grid-row: 3 / -1;
  }
`;

type EditStep0WrappedProps = Readonly<{
  reservation: EditPageReservationFragment;
  reservationForm: UseFormReturn<PendingReservationFormType>;
  nextStep: () => void;
}>;

// Narrows reservationUnit to non null, so EditStep0 has simpler types.
function EditStep0Wrapped(props: EditStep0WrappedProps): React.ReactElement {
  const reservationUnit = props.reservation.reservationUnit;
  if (reservationUnit == null) {
    return <ErrorComponent statusCode={404} />;
  }
  return <EditStep0 {...props} reservationUnit={reservationUnit} />;
}

type ReservationUnitT = NonNullable<EditPageReservationFragment["reservationUnit"]>;

function EditStep0({
  reservation,
  reservationForm,
  reservationUnit,
  nextStep,
}: Readonly<
  EditStep0WrappedProps & {
    reservationUnit: ReservationUnitT;
  }
>): React.ReactElement | null {
  const { t, i18n } = useTranslation();
  const activeApplicationRoundList = reservationUnit.applicationRounds;
  const originalBegin = new Date(reservation.beginsAt);
  const originalEnd = new Date(reservation.endsAt);

  const { blockingReservations: blockingReservationList } = useBlockingReservations(reservationUnit.pk, reservation.pk);

  const { watch, handleSubmit, formState } = reservationForm;
  const { dirtyFields } = formState;
  // Only the date and time fields count. The other fields are controls.
  const isDirty = dirtyFields.date || dirtyFields.time || dirtyFields.duration;

  const reservableTimeMap = useReservableTimes(reservationUnit);
  const [fetchReservationPrice] = useReservationPriceLazyQuery();

  const submitReservation = async (data: PendingReservationFormType) => {
    if (reservationUnit == null) {
      throw new Error("No reservation unit found");
    }
    if (!isReservationEditable(reservation)) {
      throw new Error("Reservation is not editable");
    }
    const slot = convertFormToFocustimeSlot({
      data,
      reservationUnit,
      reservableTimes: reservableTimeMap,
      activeApplicationRounds: activeApplicationRoundList,
      blockingReservations: blockingReservationList,
    });
    if (!slot.isReservable) {
      return;
    }
    const { start, end } = slot;
    const { data: priceData, error: priceError } = await fetchReservationPrice({
      variables: { reservationUnit: reservationUnit.pk ?? 0, beginsAt: start.toISOString(), endsAt: end.toISOString() },
    });
    // Only a free of charge reservation can be changed. A price that did not load is not free.
    const reservationPrice = priceData?.reservationPrice;
    if (priceError != null || reservationPrice == null) {
      errorToast({ text: t("reservationCalendar:errors.priceNotLoaded") });
      return;
    }
    if (Number(reservationPrice.total) !== 0) {
      errorToast({ text: t("reservationCalendar:errors.unavailable") });
      return;
    }

    const isNewReservationValid = isRangeReservable({
      range: { start, end },
      reservableTimes: reservableTimeMap,
      reservationUnit,
      activeApplicationRounds: activeApplicationRoundList,
      blockingReservations: blockingReservationList,
    });

    if (isNewReservationValid) {
      nextStep();
    }
  };

  const durationValue = watch("duration") ?? differenceInMinutes(originalBegin, originalEnd);
  const dateValue = watch("date");
  const timeValue = watch("time");
  const { startingTimeOptions: startingTimeOptionList, nextAvailableTime } = useAvailableTimes({
    date: createDateTime(dateValue, timeValue),
    duration: durationValue,
    reservableTimes: reservableTimeMap,
    reservationUnit,
    activeApplicationRounds: activeApplicationRoundList,
    blockingReservations: blockingReservationList,
  });

  const durationOptionList = getDurationOptions(reservationUnit, t);
  const focusSlot = convertFormToFocustimeSlot({
    data: watch(),
    reservationUnit,
    reservableTimes: reservableTimeMap,
    activeApplicationRounds: activeApplicationRoundList,
    blockingReservations: blockingReservationList,
  });

  const lang = getLocalizationLang(i18n.language);
  const notesWhenReserving = getTranslation(reservationUnit, "notesWhenApplying", lang);

  return (
    <>
      <StyledReservationInfoCard reservation={reservation} bgColor="gold" isImageDisabled />
      {notesWhenReserving !== "" && (
        <PinkBox>
          <H4 as="h2" $marginTop="none">
            {t("reservation:reservationInfoBoxHeading")}
          </H4>
          <Sanitize html={notesWhenReserving} />
        </PinkBox>
      )}
      <StyledQuickReservation
        reservationUnit={reservationUnit}
        reservationForm={reservationForm}
        durationOptions={durationOptionList}
        startingTimeOptions={startingTimeOptionList}
        nextAvailableTime={nextAvailableTime}
        focusSlot={focusSlot}
        submitReservation={submitReservation}
        // The edit page has its own submit button and no login.
        LoginAndSubmit={<div />}
        // A subventioned reservation needs handling, so it cannot be edited.
        subventionSuffix={undefined}
      />
      <StyledCalendarWrapper>
        <ReservationTimePicker
          reservationUnit={reservationUnit}
          reservableTimes={reservableTimeMap}
          reservationForm={reservationForm}
          isReservationQuotaReached={false}
          startingTimeOptions={startingTimeOptionList}
          submitReservation={submitReservation}
          blockingReservations={blockingReservationList}
        />
      </StyledCalendarWrapper>
      <Form noValidate onSubmit={handleSubmit(submitReservation)}>
        <Actions>
          <ButtonLikeLink href={getReservationPath(reservation.pk)} data-testid="reservation-edit__button--cancel">
            <IconCross />
            {t("common:stop")}
          </ButtonLikeLink>
          <Button
            type="submit"
            variant={ButtonVariant.Primary}
            iconEnd={<IconArrowRight />}
            disabled={!focusSlot.isReservable || !isDirty}
            data-testid="reservation__button--continue"
          >
            {t("common:next")}
          </Button>
        </Actions>
      </Form>
    </>
  );
}

export { EditStep0Wrapped as EditStep0 };

export const EDIT_PAGE_RESERVATION_UNIT_FRAGMENT = gql`
  fragment EditPageReservationUnit on ReservationUnitNode {
    id
    ...IsReservableFields
    ...TermsOfUse
    ...ReservationTimePickerFields
    reservationForm
    applicationRounds(ongoing: true) {
      id
      reservationPeriodBeginDate
      reservationPeriodEndDate
    }
  }
`;

export const EDIT_PAGE_RESERVATION_FRAGMENT = gql`
  fragment EditPageReservation on ReservationNode {
    id
    pk
    beginsAt
    endsAt
    ...CanReservationBeChanged
    ...ReservationInfoCard
    ...ReservationFormFields
    reservationUnit {
      ...EditPageReservationUnit
    }
  }
`;
