import React, { useEffect } from "react";
import { gql } from "@apollo/client";
import { addDays, addHours, addMinutes, endOfISOWeek, startOfDay, startOfISOWeek } from "date-fns";
import { get } from "lodash-es";
import { useTranslation } from "next-i18next/pages";
import styled from "styled-components";
import type { TFunction } from "next-i18next/pages";
import { getBuffersFromEvents, isCellOverlappingSpan } from "@ui/components/calendar/utils";
import type { ReservationEventType, TimeSpanType } from "@ui/components/calendar/utils";
import type { ReservableTimeSpanType } from "ui/gql/gql-types";
import { Calendar as CommonCalendar } from "ui/src/components/calendar/Calendar";
import type { SlotProps } from "ui/src/components/calendar/Calendar";
import { errorToast } from "ui/src/components/toast";
import { RELATED_RESERVATION_STATES } from "ui/src/modules/const";
import { formatApiDate } from "ui/src/modules/date-utils";
import { createNodeId, filterNonNullable } from "ui/src/modules/helpers";
import { ReservationTypeChoice, useReservationUnitCalendarQuery, UserPermissionChoice } from "@gql/gql-types";
import type { ReservationUnitCalendarQuery } from "@gql/gql-types";
import { Legend, LegendsWrapper } from "@/components/Legend";
import { useSession } from "@/hooks";
import { EVENT_BUFFER, HDS_CLOCK_ICON_SVG, NOT_RESERVABLE } from "@/modules/calendarStyling";
import { combineAffectingReservations, getReserveeName } from "@/modules/helpers";
import { hasPermission } from "@/modules/permissionHelper";
import { getReservationUrl } from "@/modules/urls";
import { eventStyleGetter, legend } from "./eventStyleGetter";

type ReservationUnitCalendarProps = Readonly<{
  begin: Date;
  reservationUnitPk: number;
  unitPk: number;
}>;

const Container = styled.div`
  .rbc-event-label {
    font-weight: 700;
  }
`;

type ReservationUnitType = NonNullable<ReservationUnitCalendarQuery["reservationUnit"]>;
type ReservationType = NonNullable<NonNullable<ReservationUnitType["reservations"]>[0]>;
function getEventTitle({
  reservationUnitPk,
  reservation,
  t,
}: {
  reservationUnitPk: number;
  reservation: ReservationType;
  t: TFunction;
}) {
  const reserveeName = getReserveeName(reservation, t);

  if (reservationUnitPk !== reservation.reservationUnit.pk) {
    const reservationUnitName = reservation.reservationUnit.nameFi ?? "";

    return [reserveeName, reservationUnitName];
  }

  return [reserveeName, ""];
}

function constructEventTitle(result: ReservationType, reservationUnitPk: number, t: TFunction) {
  const [reservee, unit] = getEventTitle({
    reservationUnitPk: reservationUnitPk,
    reservation: result,
    t,
  });
  if (unit != null && unit.length > 0) {
    return `${reservee} (${unit})`;
  }
  return reservee;
}

function useSlotPropGetter(
  reservableTimeSpanList: ReservableTimeSpanType[],
  eventList: ReservationEventType[]
): (date: Readonly<Date>) => SlotProps {
  const reservableTimeSpanDateList: TimeSpanType[] = reservableTimeSpanList?.map((rts) => ({
    start: new Date(rts.startDatetime),
    end: new Date(rts.endDatetime),
  }));

  const bufferTimeSpanList = getBuffersFromEvents(eventList);

  return (cellStart: Readonly<Date>): SlotProps => {
    const isPast = cellStart < new Date();
    if (isPast) return { style: NOT_RESERVABLE.style };

    const cellEnd = addMinutes(cellStart, 30);

    const buffer = bufferTimeSpanList.find((span) => isCellOverlappingSpan(cellStart, cellEnd, span.start, span.end));
    if (buffer) {
      // Show clock icon only for the first and last buffer cell
      const beginOfDay = addHours(startOfDay(cellStart), 6);
      const beginOfBuffer = buffer.start > beginOfDay ? buffer.start : beginOfDay;

      const isFirstOrLastBufferCell =
        cellStart.getTime() === beginOfBuffer.getTime() || //
        cellEnd.getTime() === buffer.end.getTime();

      if (isFirstOrLastBufferCell) {
        return {
          style: {
            ...EVENT_BUFFER.style,
            backgroundImage: HDS_CLOCK_ICON_SVG,
            backgroundRepeat: "no-repeat",
            backgroundPosition: "center",
            backgroundSize: "16px",
          },
        };
      }
      return { style: EVENT_BUFFER.style };
    }

    const isClosed = !reservableTimeSpanDateList.some((span) =>
      isCellOverlappingSpan(cellStart, cellEnd, span.start, span.end)
    );
    if (isClosed) return { style: NOT_RESERVABLE.style };

    return {};
  };
}

export function ReservationUnitCalendar({
  begin,
  reservationUnitPk,
  unitPk,
}: ReservationUnitCalendarProps): React.ReactElement {
  const { t } = useTranslation();
  const { user } = useSession();

  const hasViewAccess = hasPermission(user, UserPermissionChoice.CanViewReservations, unitPk);

  const calendarEventExcludedLegendSet = new Set(["RESERVATION_UNIT_RELEASED", "RESERVATION_UNIT_DRAFT"]);

  const {
    data,
    loading: isLoading,
    error,
  } = useReservationUnitCalendarQuery({
    fetchPolicy: "network-only",
    skip: reservationUnitPk === 0,
    variables: {
      id: createNodeId("ReservationUnitNode", reservationUnitPk),
      pk: reservationUnitPk,
      state: RELATED_RESERVATION_STATES,
      beginDate: formatApiDate(startOfISOWeek(begin)) ?? "",
      endDate: formatApiDate(addDays(endOfISOWeek(begin), 1)) ?? "",
    },
  });

  useEffect(() => {
    if (error == null) return;

    errorToast({
      text: t("errors:errorFetchingData"),
    });
  }, [error, t]);

  const reservationList = combineAffectingReservations(data, reservationUnitPk);

  const eventList = reservationList.map((reservation) => {
    const isBlocked = reservation.type === ReservationTypeChoice.Blocked;
    const title = !isBlocked
      ? constructEventTitle(reservation, reservationUnitPk, t)
      : t("myUnits:Calendar.legend.closed");
    return {
      title,
      event: reservation,
      start: new Date(get(reservation, "beginsAt")),
      end: new Date(get(reservation, "endsAt")),
    };
  });

  const slotPropGetter = useSlotPropGetter(
    filterNonNullable(data?.reservationUnit?.reservableTimeSpans),
    filterNonNullable(reservationList)
  );

  return (
    <Container>
      <CommonCalendar
        events={eventList}
        slotPropGetter={slotPropGetter}
        begin={startOfISOWeek(begin)}
        eventStyleGetter={eventStyleGetter(reservationUnitPk)}
        isLoading={isLoading}
        onSelectEvent={(e) => {
          if (hasViewAccess) {
            window.open(getReservationUrl(e.event?.pk, { includePrefix: true }), "_blank");
          }
        }}
        shouldUnderlineEvents
      />
      <LegendsWrapper>
        {legend
          .filter((l) => !calendarEventExcludedLegendSet.has(l.key))
          .map((l) => (
            <Legend key={l.label} style={l.style} label={t(l.label)} />
          ))}
      </LegendsWrapper>
    </Container>
  );
}

export const RESERVATION_UNIT_CALENDAR_QUERY = gql`
  query ReservationUnitCalendar(
    $id: ID!
    $pk: Int!
    $state: [ReservationStateChoice]
    $beginDate: Date!
    $endDate: Date!
  ) {
    reservationUnit(id: $id) {
      id
      pk
      reservations(state: $state, beginDate: $beginDate, endDate: $endDate) {
        ...ReservationUnitReservations
        ...CombineAffectedReservations
      }
      reservableTimeSpans(startDate: $beginDate, endDate: $endDate) {
        startDatetime
        endDatetime
      }
    }
    affectingReservations(forReservationUnits: [$pk], state: $state, beginDate: $beginDate, endDate: $endDate) {
      ...ReservationUnitReservations
      ...CombineAffectedReservations
    }
  }
`;
