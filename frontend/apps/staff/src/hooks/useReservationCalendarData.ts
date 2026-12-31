import { useEffect } from "react";
import { useTranslation } from "next-i18next/pages";
import { errorToast } from "ui/src/components/toast";
import { formatApiDate } from "ui/src/modules/date-utils";
import { createNodeId } from "ui/src/modules/helpers";
import { ReservationStateChoice, ReservationTypeChoice, useReservationsByReservationUnitQuery } from "@gql/gql-types";
import type { CalendarReservationFragment, Maybe } from "@gql/gql-types";
import { combineAffectingReservations } from "@/modules/helpers";
import type { CalendarEventType } from "@/modules/reservation";

export function useReservationCalendarData({
  begin,
  end,
  reservationUnitPk,
  reservationPk,
}: Readonly<{
  begin: Date;
  end: Date;
  reservationUnitPk: Maybe<number> | undefined;
  reservationPk: Maybe<number> | undefined;
}>) {
  const { t } = useTranslation();

  const today = new Date();

  const { data, error, ...rest } = useReservationsByReservationUnitQuery({
    fetchPolicy: "no-cache",
    skip: !reservationUnitPk,
    variables: {
      id: createNodeId("ReservationUnitNode", reservationUnitPk ?? 0),
      pk: reservationUnitPk ?? 0,
      beginDate: formatApiDate(begin ?? today) ?? "",
      endDate: formatApiDate(end ?? today) ?? "",
      // Denied is needed to show the past reservations.
      state: [
        ReservationStateChoice.Confirmed,
        ReservationStateChoice.RequiresHandling,
        ReservationStateChoice.Denied,
        ReservationStateChoice.WaitingForPayment,
      ],
    },
  });

  useEffect(() => {
    if (error == null) return;
    errorToast({ text: t("errors:errorFetchingData") });
  }, [error, t]);

  const blockedName = t("reservationUnit:reservationState.RESERVATION_CLOSED");

  const reservationList = combineAffectingReservations(data, reservationUnitPk);

  const eventList =
    reservationList
      .filter((r) => shouldBeShownInTheCalendar(r, reservationPk))
      .map((r) => convertReservationToCalendarEvent(r, blockedName)) ?? [];

  return { ...rest, error, events: eventList };
}

function shouldBeShownInTheCalendar(reservation: CalendarReservationFragment, ownPk: Maybe<number> | undefined) {
  return (
    reservation.state === ReservationStateChoice.Confirmed ||
    reservation.state === ReservationStateChoice.RequiresHandling ||
    reservation.pk === ownPk
  );
}

function convertReservationToCalendarEvent(
  reservation: CalendarReservationFragment,
  blockedName: string
): CalendarEventType {
  const title =
    getEventName({
      type: reservation.type,
      title: getReservationTitle(reservation),
      blockedName,
    }) ?? undefined;

  return {
    title,
    event: {
      ...reservation,
      name: reservation.name?.trim() !== "" ? reservation.name : "No name",
      reservationSeries: null,
    },
    start: new Date(reservation.beginsAt),
    end: new Date(reservation.endsAt),
  };
}

function getEventName({
  type,
  title,
  blockedName,
}: {
  type: Maybe<ReservationTypeChoice>;
  title: string;
  blockedName: Maybe<string>;
}): string | null {
  return type === ReservationTypeChoice.Blocked ? blockedName : title.trim();
}

function getReservationTitle(reservation: Pick<CalendarReservationFragment, "reserveeName">): string {
  return reservation.reserveeName ?? "";
}
