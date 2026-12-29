import React, { forwardRef, useEffect, useRef, useState } from "react";
import type { Ref } from "react";
import { gql } from "@apollo/client";
import { add, startOfISOWeek } from "date-fns";
import { useTranslation } from "next-i18next/pages";
import { useSearchParams } from "next/navigation";
import styled from "styled-components";
import { getEventBuffers } from "@ui/components/calendar/utils";
import { Calendar as CommonCalendar } from "ui/src/components/calendar/Calendar";
import { Toolbar, ToolbarButton } from "ui/src/components/calendar/Toolbar";
import { filterNonNullable, toNumber } from "ui/src/modules/helpers";
import { ReservationStateChoice, ReservationTypeChoice, UserPermissionChoice } from "@gql/gql-types";
import type { TimeBlockSectionFragment } from "@gql/gql-types";
import { EditTimeModal } from "@/components/EditTimeModal";
import { Legend, LegendsWrapper } from "@/components/Legend";
import { ReservationSeriesView } from "@/components/ReservationSeriesView";
import { VisibleIfPermission } from "@/components/VisibleIfPermission";
import { useModal } from "@/context/ModalContext";
import { useReservationCalendarData, useReservationSeries } from "@/hooks";
import { useSetSearchParams } from "@/hooks/useSetSearchParams";
import type { CalendarEventType, EventType } from "@/modules/reservation";
import { isPossibleToEdit } from "@/modules/reservationModificationRules";
import { Accordion } from "@/styled";
import { eventStyleGetter, legend } from "./eventStyleGetter";

const Container = styled.div`
  .rbc-calendar {
    display: grid;
  }

  .rbc-event-label {
    font-weight: 700;
  }
`;

type WeekOptions = "day" | "week" | "month";

type CalendarProps = Readonly<{
  reservation: TimeBlockSectionFragment;
  refetch: (focusDate?: Date) => void;
  focusDate: Date;
  events: CalendarEventType[];
}>;

const isInsideCalendarRange = (x: { start: Date; end: Date }) => x.end.getHours() > 6;

const Calendar = forwardRef(function Calendar(
  { reservation, refetch, focusDate, events: eventsAll }: CalendarProps,
  ref: Ref<HTMLDivElement>
): React.ReactElement {
  const { t } = useTranslation();
  const { setModalContent } = useModal();
  const [calendarViewType, setCalendarViewType] = useState<WeekOptions>("week");

  const searchParams = useSearchParams();
  const selected = toNumber(searchParams.get("selected"));
  const selectedEvent = eventsAll.find((e) => e.event?.pk === selected);

  // The calendar shows 6:00 to 24:00. An event outside that range breaks the rendering.

  const eventList = eventsAll.filter((evt) => isInsideCalendarRange(evt));

  const handleEditAccept = () => {
    refetch();
    setModalContent(null);
  };

  const handleEditTimeClick = () => {
    setModalContent(
      <EditTimeModal reservation={reservation} onAccept={handleEditAccept} onClose={() => setModalContent(null)} />
    );
  };

  const isAllowedToModify =
    !reservation.reservationSeries && isPossibleToEdit(reservation.state, new Date(reservation.endsAt));

  const eventBufferList = getEventBuffers(
    filterNonNullable(eventList.map((e) => e.event).filter((e) => e?.type !== ReservationTypeChoice.Blocked))
  );

  return (
    <Container ref={ref}>
      <CommonCalendar<EventType>
        events={[...eventList, ...eventBufferList]}
        toolbarComponent={(props) => (
          <Toolbar {...props}>
            {isAllowedToModify && (
              // HDS buttons in the toolbar break the mobile layout.
              <VisibleIfPermission reservation={reservation} permission={UserPermissionChoice.CanManageReservations}>
                <ToolbarButton onClick={handleEditTimeClick}>{t("reservation:EditTimeModal.acceptBtn")}</ToolbarButton>
              </VisibleIfPermission>
            )}
          </Toolbar>
        )}
        shouldShowToolbar
        begin={focusDate}
        eventStyleGetter={eventStyleGetter(reservation, selectedEvent?.event)}
        onNavigate={(d: Date) => {
          refetch(d);
        }}
        viewType={calendarViewType}
        onView={(n) => {
          if (n === "day" || n === "week" || n === "month") {
            setCalendarViewType(n);
          }
        }}
      />
      <LegendsWrapper>
        {legend.map((l) => (
          <Legend key={l.label} style={l.style} label={t(l.label)} />
        ))}
      </LegendsWrapper>
    </Container>
  );
});

const maybeStringToDate: (value?: string) => Date | undefined = (str) => (str ? new Date(str) : undefined);

const onlyFutureDates: (date?: Date) => Date | undefined = (d) => (d && d > new Date() ? d : undefined);

export function TimeBlockSection({
  reservation,
  onReservationUpdated,
}: Readonly<{
  reservation: TimeBlockSectionFragment;
  onReservationUpdated: () => Promise<unknown>;
}>): React.ReactElement {
  const { t } = useTranslation();

  // The calendar shows the selected reservation, else this reservation if it is in the future,
  // else the next reservation of the series, else today.
  const { reservations: reservationList } = useReservationSeries(reservation.reservationSeries?.pk ?? undefined);

  const nextReservation = reservationList.find(
    (x) => x.state === ReservationStateChoice.Confirmed && new Date(x.beginsAt) > new Date()
  );

  const shownReservation = new Date(reservation.beginsAt) > new Date() ? reservation : nextReservation;

  const [focusDate, setFocusDate] = useState<Date>(
    onlyFutureDates(maybeStringToDate(shownReservation?.beginsAt)) ?? new Date()
  );

  const calendarRef = useRef<HTMLDivElement>(null);
  const searchParams = useSearchParams();
  const setSearchParams = useSetSearchParams();

  const setSelected: (pk: number) => Promise<void> = async (pk) => {
    const params = new URLSearchParams(searchParams);
    if (pk > 0) {
      params.set("selected", pk.toString());
      await setSearchParams(params);
      const selectedReservation = reservationList.find((x) => x.pk === pk);
      if (selectedReservation) {
        setFocusDate(new Date(selectedReservation.beginsAt));
        calendarRef.current?.scrollIntoView({ behavior: "smooth" });
      }
    } else {
      params.delete("selected");
      await setSearchParams(params);
    }
  };

  // There is no month view, so query the whole week also when one day is shown.
  // This keeps the number of queries low.
  const { events: eventsAll, refetch: calendarRefetch } = useReservationCalendarData({
    begin: startOfISOWeek(focusDate),
    end: add(startOfISOWeek(focusDate), { days: 7 }),
    reservationUnitPk: reservation.reservationUnit.pk,
    reservationPk: reservation.pk,
  });

  // Necessary because the reservation can be removed (denied) from the parent component
  // so update the calendar when that happens.
  useEffect(() => {
    if (reservation != null) {
      void calendarRefetch();
    }
  }, [reservation, calendarRefetch]);

  const handleChanged = async (): Promise<unknown> => {
    await calendarRefetch();
    return onReservationUpdated();
  };

  return (
    <>
      {reservation.reservationSeries?.pk && (
        <Accordion id="reservation__recurring" heading={t("reservation:recurring")}>
          <ReservationSeriesView
            reservationSeriesPk={reservation.reservationSeries.pk}
            onSelect={setSelected}
            onReservationUpdated={handleChanged}
            onChange={handleChanged}
            reservationToCopy={reservation}
          />
        </Accordion>
      )}

      <Accordion
        heading={t("reservation:calendar")}
        initiallyOpen={reservation.reservationSeries != null}
        id="reservation__calendar"
      >
        <Calendar
          ref={calendarRef}
          reservation={reservation}
          focusDate={focusDate}
          refetch={async (d) => {
            await onReservationUpdated();
            // A new focus date refetches the calendar data, so only refetch here when it stays the same.
            if (!d || focusDate === d) {
              await calendarRefetch();
            } else {
              setFocusDate(d);
            }
          }}
          events={eventsAll}
        />
      </Accordion>
    </>
  );
}

export const TIME_BLOCK_FRAGMENT = gql`
  fragment TimeBlockSection on ReservationNode {
    id
    pk
    ...EventStyleReservationFields
    ...ReservationToCopy
    ...VisibleIfPermissionFields
    reservationUnit {
      id
      pk
    }
    reservationSeries {
      id
      pk
    }
  }
`;
