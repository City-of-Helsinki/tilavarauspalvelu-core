import { useEffect, useMemo } from "react";
import { addDays, addMinutes, startOfDay } from "date-fns";
import { useTranslation } from "next-i18next/pages";
import { errorToast } from "ui/src/components/toast";
import { RELATED_RESERVATION_STATES } from "ui/src/modules/const";
import { isValidDate, formatApiDate, timeToMinutes } from "ui/src/modules/date-utils";
import { createNodeId } from "ui/src/modules/helpers";
import { ReservationTypeChoice, useReservationsByReservationUnitQuery } from "@gql/gql-types";
import type { Maybe } from "@gql/gql-types";
import type { NewReservationListItem } from "@/components/ReservationsList";
import { combineAffectingReservations, doesIntervalCollide, reservationToInterval } from "@/modules/helpers";
import type { CollisionInterval } from "@/modules/helpers";

function useReservationsInInterval({
  begin,
  end,
  reservationUnitPk,
  reservationType,
}: Readonly<{
  begin: Date;
  end: Date;
  reservationUnitPk?: number;
  reservationType: ReservationTypeChoice;
}>) {
  const { t } = useTranslation();
  const apiStart = formatApiDate(begin);
  // The backend returns reservations only until 00:00 of the end date, so add one day.
  const apiEnd = formatApiDate(addDays(end, 1));
  const isIntervalValid = begin < end;
  const isValidQuery =
    isIntervalValid && reservationUnitPk != null && reservationUnitPk > 0 && apiStart != null && apiEnd != null;

  // This fetches one reservation unit with its reservations, so the limit of 100 and pagination do not apply.
  const { loading, data, refetch, error } = useReservationsByReservationUnitQuery({
    skip: !isValidQuery,
    variables: {
      id: createNodeId("ReservationUnitNode", reservationUnitPk ?? 0),
      pk: reservationUnitPk ?? 0,
      state: RELATED_RESERVATION_STATES,
      beginDate: apiStart ?? "",
      endDate: apiEnd ?? "",
    },
    fetchPolicy: "no-cache",
  });

  useEffect(() => {
    if (error == null) return;
    errorToast({ text: t("errors:errorFetchingData") });
  }, [error, t]);

  const reservationList = combineAffectingReservations(data, reservationUnitPk)
    .map((x) => reservationToInterval(x, reservationType))
    .filter((x): x is CollisionInterval => x != null);

  return { reservations: reservationList, loading, refetch };
}

export function useFilteredReservationList({
  items: itemList,
  reservationUnitPk,
  begin,
  end,
  startTime,
  endTime,
  reservationType,
  existingReservationSeriesPk,
}: Readonly<{
  items: NewReservationListItem[];
  reservationUnitPk?: number;
  begin: Date;
  end: Date;
  startTime: string;
  endTime: string;
  reservationType: ReservationTypeChoice;
  existingReservationSeriesPk?: Maybe<number>;
}>) {
  const { reservations: reservationList, refetch } = useReservationsInInterval({
    reservationUnitPk,
    begin,
    end,
    reservationType,
  });

  const data = useMemo(() => {
    if (reservationList.length === 0) {
      return itemList;
    }
    if (itemList.length === 0) {
      return [];
    }

    const startMin = timeToMinutes(startTime);
    const endMin = timeToMinutes(endTime);
    const isReservationInsideRange = (reservationToMake: NewReservationListItem, interval: CollisionInterval) => {
      const type = interval.type ?? ReservationTypeChoice.Blocked;
      const interval2 = listItemToInterval(reservationToMake.date, startMin, endMin, type, reservationToMake.buffers);
      if (interval2 && interval) {
        return doesIntervalCollide(interval2, interval);
      }
      return false;
    };

    return itemList.map((x) =>
      reservationList.some((y) => {
        if (existingReservationSeriesPk != null && y.reservationSeriesPk === existingReservationSeriesPk) {
          return false;
        }
        return isReservationInsideRange(x, y);
      })
        ? { ...x, isOverlapping: true }
        : x
    );
  }, [itemList, reservationList, startTime, endTime, existingReservationSeriesPk]);

  return { reservations: data, refetch };
}

// Throws on an invalid date.
function listItemToInterval(
  date: Date,
  startTime: number,
  endTime: number,
  type: ReservationTypeChoice,
  buffers?: { before?: number; after?: number }
): CollisionInterval {
  const start = addMinutes(startOfDay(date), startTime);
  const end = addMinutes(startOfDay(date), endTime);
  if (!isValidDate(start) && !isValidDate(end)) {
    throw new Error("Invalid date");
  }
  const before = type !== ReservationTypeChoice.Blocked ? (buffers?.before ?? 0) : 0;
  const after = type !== ReservationTypeChoice.Blocked ? (buffers?.after ?? 0) : 0;
  return {
    start,
    end,
    buffers: {
      before,
      after,
    },
    type,
  };
}
