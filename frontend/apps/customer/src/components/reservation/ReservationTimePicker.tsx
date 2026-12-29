import React, { Children, cloneElement, useEffect, useMemo, useState } from "react";
import type { UseFormReturn } from "react-hook-form";
import { useMedia } from "react-use";
import { gql } from "@apollo/client";
import { addMinutes, differenceInMinutes } from "date-fns";
import { useTranslation } from "next-i18next/pages";
import styled from "styled-components";
import { getEventBuffers } from "@ui/components/calendar/utils";
import { Calendar } from "ui/src/components/calendar/Calendar";
import type {
  CalendarEvent,
  CalendarEventBuffer,
  SlotClickProps,
  SlotProps,
} from "ui/src/components/calendar/Calendar";
import { Toolbar } from "ui/src/components/calendar/Toolbar";
import { breakpoints, RELATED_RESERVATION_STATES } from "ui/src/modules/const";
import { formatApiDate, formatDate, formatDuration, formatTime, parseUIDate } from "ui/src/modules/date-utils";
import { filterNonNullable, getLocalizationLang } from "ui/src/modules/helpers";
import { ReservationTypeChoice, useListReservationsQuery } from "@gql/gql-types";
import type {
  BlockingReservationFieldsFragment,
  ReservationTimePickerFieldsFragment,
  ReservationNode,
} from "@gql/gql-types";
import { Legend } from "@/components/calendar/Legend";
import { useCurrentUser } from "@/hooks";
import { eventStyleGetter } from "@/modules/eventStyleGetter";
import { getBoundCheckedReservation, getSlotPropGetter, isRangeReservable } from "@/modules/reservable";
import type { ReservableMap } from "@/modules/reservable";
import {
  SLOTS_EVERY_HOUR,
  convertFormToFocustimeSlot,
  getDurationOptions,
  getNewReservation,
} from "@/modules/reservation";
import type { PendingReservationFormType } from "@/modules/schemas/reservationUnit";
import { ReservationCalendarControls } from "../calendar/ReservationCalendarControls";

type WeekOptions = "day" | "week" | "month";

// Needed for mobile touch events
function TouchCellWrapper({
  children,
  value,
  onSelectSlot,
}: // eslint-disable-next-line @typescript-eslint/no-explicit-any -- TODO Calendar prop typing
any): React.ReactElement {
  return cloneElement(Children.only(children), {
    onTouchEnd: () => onSelectSlot({ action: "click", slots: [value] }),
  });
}

const CalendarFooter = styled.div`
  background-color: var(--color-white);
  z-index: var(--tilavaraus-stack-order-sticky-container);

  display: flex;
  flex-direction: column-reverse;

  @media (min-width: ${breakpoints.l}) {
    flex-direction: column;
    gap: var(--spacing-2-xl);
    justify-content: space-between;
  }
`;

export type ReservationTimePickerProps = Readonly<{
  reservationUnit: ReservationTimePickerFieldsFragment;
  reservableTimes: ReservableMap;
  blockingReservations: ReadonlyArray<BlockingReservationFieldsFragment>;
  reservationForm: UseFormReturn<PendingReservationFormType>;
  isReservationQuotaReached: boolean;
  submitReservation: (values: PendingReservationFormType) => void;
  loginAndSubmitButton?: React.ReactElement;
  startingTimeOptions: Array<{ value: string; label: string }>;
}>;

function useSlotPropGetter({
  reservableTimes: reservableTimeMap,
  reservationUnit,
}: Pick<ReservationTimePickerProps, "reservableTimes" | "reservationUnit">): (date: Date) => SlotProps {
  const activeApplicationRoundList = reservationUnit.applicationRounds;
  return useMemo(() => {
    return getSlotPropGetter({
      reservableTimes: reservableTimeMap,
      activeApplicationRounds: activeApplicationRoundList,
      reservationBeginsAt: reservationUnit.reservationBeginsAt
        ? new Date(reservationUnit.reservationBeginsAt)
        : undefined,
      reservationEndsAt: reservationUnit.reservationEndsAt ? new Date(reservationUnit.reservationEndsAt) : undefined,
      reservationsMinDaysBefore: reservationUnit.reservationsMinDaysBefore ?? 0,
      reservationsMaxDaysBefore: reservationUnit.reservationsMaxDaysBefore ?? 0,
    });
  }, [
    reservableTimeMap,
    activeApplicationRoundList,
    reservationUnit.reservationBeginsAt,
    reservationUnit.reservationEndsAt,
    reservationUnit.reservationsMinDaysBefore,
    reservationUnit.reservationsMaxDaysBefore,
  ]);
}

function useCalendarEventChange({
  reservationUnit,
  focusSlot,
  blockingReservations: blockingReservationList,
}: Pick<ReservationTimePickerProps, "reservationUnit"> & {
  focusSlot: ReturnType<typeof convertFormToFocustimeSlot>;
  blockingReservations: ReadonlyArray<BlockingReservationFieldsFragment>;
}): Array<CalendarEventBuffer | CalendarEvent<ReservationNode>> {
  const { t } = useTranslation();
  return useMemo(() => {
    const shouldDisplayFocusSlot = focusSlot.isReservable;

    let focusEvent = null;
    if (shouldDisplayFocusSlot) {
      const { durationMinutes: diff, start, end } = focusSlot;
      focusEvent = {
        beginsAt: start,
        endsAt: end,
        state: "INITIAL",
        durationString: diff >= 90 ? `(${formatDuration(t, { minutes: diff })})` : "",
      };
    }

    const eventList = [...blockingReservationList, ...(focusEvent != null ? [focusEvent] : [])].map((n) => {
      const suffix = n.state === "INITIAL" ? n.durationString : "";
      const event: CalendarEvent<ReservationNode> = {
        title: n.state === "CANCELLED" ? `${t("reservationCalendar:prefixForCancelled")}: ` : suffix,
        start: new Date(n.beginsAt ?? ""),
        end: new Date(n.endsAt ?? ""),
        allDay: false,
        event: n as ReservationNode,
      };

      return event;
    });

    const { bufferTimeBefore, bufferTimeAfter } = reservationUnit;
    const calendarEventList = filterNonNullable(eventList.map((e) => e.event));
    const pendingReservation = focusSlot.isReservable
      ? {
          beginsAt: focusSlot.start.toISOString(),
          endsAt: focusSlot.end.toISOString(),
          state: "INITIAL",
          bufferTimeBefore,
          bufferTimeAfter,
          price: null,
        }
      : null;

    return [
      ...eventList,
      ...getEventBuffers([...calendarEventList, ...(pendingReservation != null ? [pendingReservation] : [])]),
    ];
  }, [reservationUnit, t, focusSlot, blockingReservationList]);
}

export function ReservationTimePicker({
  reservationUnit,
  reservableTimes: reservableTimeMap,
  reservationForm,
  isReservationQuotaReached,
  loginAndSubmitButton,
  submitReservation,
  startingTimeOptions: startingTimeOptionList,
  blockingReservations: blockingReservationList,
}: ReservationTimePickerProps): React.ReactElement {
  const { t, i18n } = useTranslation();
  const [calendarViewType, setCalendarViewType] = useState<WeekOptions>("week");
  const { watch, setValue } = reservationForm;
  const activeApplicationRoundList = reservationUnit.applicationRounds;
  const locale = getLocalizationLang(i18n.language);
  const dateValue = watch("date");

  const now = useMemo(() => new Date(), []);
  const focusDate = parseUIDate(dateValue) ?? new Date();

  const isMobile = useMedia(`(max-width: ${breakpoints.m})`, false);
  useEffect(() => {
    // oxlint-disable-next-line react/set-state-in-effect -- doesn't work without async update
    setCalendarViewType(isMobile ? "day" : "week");
  }, [isMobile]);

  const focusSlot = convertFormToFocustimeSlot({
    data: watch(),
    reservationUnit,
    activeApplicationRounds: activeApplicationRoundList,
    reservableTimes: reservableTimeMap,
    blockingReservations: blockingReservationList,
  });

  const calendarEventList = useCalendarEventChange({
    reservationUnit,
    focusSlot,
    blockingReservations: blockingReservationList,
  });
  const slotPropGetter = useSlotPropGetter({
    reservableTimes: reservableTimeMap,
    reservationUnit,
  });

  const { currentUser } = useCurrentUser();

  const durationOptionList = getDurationOptions(reservationUnit, t);

  const handleCalendarEventChange = ({ start, end }: CalendarEvent<ReservationNode>): boolean => {
    if (isReservationQuotaReached) {
      return false;
    }

    const { start: newStart, end: newEnd } =
      getBoundCheckedReservation({
        start,
        end,
        reservationUnit,
        durationOptions: durationOptionList,
      }) ?? {};

    if (newEnd == null || newStart == null) {
      return false;
    }
    const duration = differenceInMinutes(newEnd, newStart);

    const isReservable = isRangeReservable({
      range: {
        start: newStart,
        end: newEnd,
      },
      reservationUnit,
      reservableTimes: reservableTimeMap,
      activeApplicationRounds: activeApplicationRoundList,
      blockingReservations: blockingReservationList,
    });

    if (!isReservable) {
      return false;
    }

    // Limit the duration to the max reservation duration
    const { begin } = getNewReservation({
      start: newStart,
      end: newEnd,
      reservationUnit,
    });

    const newDate = formatDate(begin);
    const newTime = formatTime(begin);

    setValue("date", newDate, { shouldDirty: true });
    setValue("duration", duration, { shouldDirty: true });
    setValue("time", newTime, { shouldDirty: true });

    return true;
  };

  const handleSlotClick = (props: SlotClickProps): boolean => {
    const { start, end } = props;
    if (isReservationQuotaReached) {
      return false;
    }

    const { end: newEnd, start: newStart } =
      getBoundCheckedReservation({
        start,
        end,
        reservationUnit,
        durationOptions: durationOptionList,
      }) ?? {};

    if (newEnd == null || newStart == null) {
      return false;
    }

    // onClick should not change the duration
    const realEnd = addMinutes(newStart, watch("duration"));

    const isReservable = isRangeReservable({
      range: {
        start: newStart,
        end: realEnd,
      },
      reservationUnit,
      reservableTimes: reservableTimeMap,
      activeApplicationRounds: activeApplicationRoundList,
      blockingReservations: blockingReservationList,
    });
    if (!isReservable) {
      return false;
    }

    const { begin } = getNewReservation({
      start: newStart,
      end: realEnd,
      reservationUnit,
    });

    const uiDate = formatDate(begin);
    const uiTime = formatTime(begin);
    // click doesn't change the duration
    setValue("date", uiDate, { shouldDirty: true });
    setValue("time", uiTime, { shouldDirty: true });

    return true;
  };

  const { data } = useListReservationsQuery({
    fetchPolicy: "no-cache",
    skip: !currentUser || !reservationUnit.pk,
    variables: {
      beginDate: formatApiDate(now),
      user: currentUser?.pk ?? 0,
      reservationUnits: [reservationUnit.pk ?? 0],
      state: RELATED_RESERVATION_STATES,
      reservationType: ReservationTypeChoice.Normal,
    },
  });

  const userReservationList = filterNonNullable(data?.reservations?.edges?.map((e) => e?.node));

  const areControlsVisible = watch("isControlsVisible");

  return (
    <>
      <div aria-hidden>
        <Calendar<ReservationNode>
          events={calendarEventList}
          begin={focusDate}
          onNavigate={(d: Date) => setValue("date", formatDate(d))}
          eventStyleGetter={(event) =>
            eventStyleGetter(event, filterNonNullable(userReservationList?.map((n) => n?.pk)), {
              draggable: !isReservationQuotaReached,
            })
          }
          slotPropGetter={slotPropGetter}
          viewType={calendarViewType}
          onView={(n) => {
            if (n === "month" || n === "week" || n === "day") {
              setCalendarViewType(n);
            }
          }}
          shouldShowToolbar
          isReservable={!isReservationQuotaReached}
          toolbarComponent={Toolbar}
          dateCellWrapperComponent={TouchCellWrapper}
          isResizable={!isReservationQuotaReached}
          draggable
          onSelectSlot={handleSlotClick}
          onEventDrop={handleCalendarEventChange}
          onEventResize={handleCalendarEventChange}
          onSelecting={handleCalendarEventChange}
          draggableAccessor={({ event }) => event?.state?.toString() === "INITIAL"}
          resizableAccessor={({ event }) => event?.state?.toString() === "INITIAL"}
          step={30}
          timeslots={SLOTS_EVERY_HOUR}
          culture={locale}
          aria-hidden
          longPressThreshold={100}
        />
      </div>
      <CalendarFooter aria-live="polite" aria-expanded={areControlsVisible}>
        <ReservationCalendarControls
          reservationUnit={reservationUnit}
          reservationForm={reservationForm}
          durationOptions={durationOptionList}
          focusSlot={focusSlot}
          startingTimeOptions={startingTimeOptionList}
          submitReservation={submitReservation}
          submitButton={loginAndSubmitButton}
        />
      </CalendarFooter>
      <Legend />
    </>
  );
}

export const RESERVATION_TIME_PICKER_FRAGMENT = gql`
  fragment ReservationTimePickerFields on ReservationUnitNode {
    id
    pk
    ...IsReservableFields
    reservationBeginsAt
    reservationEndsAt
    applicationRounds(ongoing: true) {
      id
      reservationPeriodBeginDate
      reservationPeriodEndDate
    }
  }
`;
