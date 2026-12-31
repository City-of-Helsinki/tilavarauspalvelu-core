import { useEffect } from "react";
import { gql } from "@apollo/client";
import { useTranslation } from "next-i18next/pages";
import { errorToast } from "ui/src/components/toast";
import { RELATED_RESERVATION_STATES } from "ui/src/modules/const";
import { formatApiDate } from "ui/src/modules/date-utils";
import { createNodeId } from "ui/src/modules/helpers";
import { ReservationTypeChoice, useReservationsByReservationUnitQuery } from "@gql/gql-types";
import { combineAffectingReservations, doesIntervalCollide, reservationToInterval } from "@/modules/helpers";

export function useCheckCollisions({
  reservationPk,
  reservationUnitPk,
  start,
  end,
  buffers,
  reservationType,
}: Readonly<{
  reservationPk?: number;
  reservationUnitPk: number;
  start: Date | null;
  end: Date | null;
  buffers: {
    before: number;
    after: number;
  };
  reservationType: ReservationTypeChoice;
}>) {
  const { t } = useTranslation();
  const today = new Date();

  const { data, loading, error } = useReservationsByReservationUnitQuery({
    fetchPolicy: "no-cache",
    skip: !reservationUnitPk || !start || !end,
    variables: {
      id: createNodeId("ReservationUnitNode", reservationUnitPk),
      pk: reservationUnitPk,
      beginDate: formatApiDate(start ?? today) ?? "",
      endDate: formatApiDate(end ?? today) ?? "",
      state: RELATED_RESERVATION_STATES,
    },
  });

  useEffect(() => {
    if (error == null) return;
    errorToast({ text: t("errors:errorFetchingData") });
  }, [error, t]);

  const reservationList = combineAffectingReservations(data, reservationUnitPk);

  const collisionList = reservationList
    .filter((x) => x?.pk !== reservationPk)
    .map((x) => reservationToInterval({ ...x, reservationSeries: null }, reservationType))
    .filter((x) => {
      if (x == null) {
        return false;
      }
      if (start == null || end == null) {
        return false;
      }
      const buff = x.type === ReservationTypeChoice.Blocked ? { before: 0, after: 0 } : buffers;
      return doesIntervalCollide({ start, end, buffers: buff }, x);
    });

  return { isLoading: loading, hasCollisions: collisionList.length > 0 };
}

// The collision check, the calendar and the reservation list use this query.
export const RESERVATIONS_BY_RESERVATIONUNITS = gql`
  query ReservationsByReservationUnit(
    $id: ID!
    $pk: Int!
    $beginDate: Date
    $endDate: Date
    $state: [ReservationStateChoice]
  ) {
    reservationUnit(id: $id) {
      id
      reservations(state: $state, beginDate: $beginDate, endDate: $endDate) {
        ...CalendarReservation
        ...CombineAffectedReservations
      }
    }
    affectingReservations(forReservationUnits: [$pk], state: $state, beginDate: $beginDate, endDate: $endDate) {
      ...CalendarReservation
      ...CombineAffectedReservations
    }
  }
`;

export const CALENDAR_RESERVATION_FRAGMENT = gql`
  fragment CalendarReservation on ReservationNode {
    id
    user {
      id
      email
    }
    name
    reserveeName
    pk
    beginsAt
    endsAt
    state
    type
    bufferTimeBefore
    bufferTimeAfter
    affectedReservationUnits
    accessType
    reservationSeries {
      id
      pk
    }
  }
`;
