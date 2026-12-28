import { gql } from "@apollo/client";
import { addYears } from "date-fns";
import { useVisibilityChange } from "@ui/hooks";
import { RELATED_RESERVATION_STATES } from "ui/src/modules/const";
import { formatApiDate } from "ui/src/modules/date-utils";
import { filterNonNullable } from "ui/src/modules/helpers";
import { useAffectingReservationsQuery } from "@gql/gql-types";
import { BLOCKING_RESERVATIONS_POLL_INTERVAL_MS } from "@/modules/const";

// Poll on the client, because other users and cancelled reservations make the data stale fast, and the two year query is expensive.
// The calendar is below the fold, so a late load does not shift the layout.
export function useBlockingReservations(
  reservationUnitPk: number | null,
  currentReservationPk?: number | null,
  beginDate?: Date,
  endDate?: Date
) {
  const begin = beginDate ?? new Date();
  const end = endDate ?? addYears(new Date(), 2);
  const { data, ...rest } = useAffectingReservationsQuery({
    pollInterval: BLOCKING_RESERVATIONS_POLL_INTERVAL_MS,
    skip: reservationUnitPk == null || reservationUnitPk < 1,
    // no-cache, because Apollo can not merge the list when a reservation is deleted
    fetchPolicy: "no-cache",
    variables: {
      pk: reservationUnitPk ?? 0,
      beginDate: formatApiDate(begin) ?? "",
      endDate: formatApiDate(end) ?? "",
      state: RELATED_RESERVATION_STATES,
    },
  });

  const { stopPolling, startPolling } = rest;
  useVisibilityChange({
    onHidden: stopPolling,
    onShow: () => startPolling(BLOCKING_RESERVATIONS_POLL_INTERVAL_MS),
  });

  const blockingReservationList = filterNonNullable(data?.affectingReservations).filter(
    (r) => r.pk !== currentReservationPk
  );

  return {
    blockingReservations: blockingReservationList,
    ...rest,
  };
}

export const AFFECTING_RESERVATIONS_QUERY = gql`
  query AffectingReservations($pk: Int!, $beginDate: Date!, $endDate: Date!, $state: [ReservationStateChoice]) {
    affectingReservations(forReservationUnits: [$pk], beginDate: $beginDate, endDate: $endDate, state: $state) {
      ...BlockingReservationFields
    }
  }
`;
