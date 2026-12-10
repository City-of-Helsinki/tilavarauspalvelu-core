import { gql } from "@apollo/client";
import { addDays } from "date-fns";
import { useVisibilityChange } from "@ui/hooks";
import { RELATED_RESERVATION_STATES } from "ui/src/modules/const";
import { formatApiDate } from "ui/src/modules/date-utils";
import { filterNonNullable } from "ui/src/modules/helpers";
import { useAffectingReservationsQuery } from "@gql/gql-types";
import { BLOCKING_RESERVATIONS_POLL_INTERVAL_MS } from "@/modules/const";
import { getLastPossibleReservationDate } from "@/modules/reservationUnit";
import type { LastPossibleReservationDateProps } from "@/modules/reservationUnit";

type BlockingReservationsReservationUnitProps = Readonly<{ pk: number | null } & LastPossibleReservationDateProps>;

// NOTE use client side polling because
// - it gets outdated fast (somebody else makes a reservation)
// - it's outdated if the user cancels current reservation (dangling tentative reservation)
// - it's relatively expensive (it covers every reservable day, instead of just the required single week)
// other considerations
// - it's below the fold
// - it's inside a Calendar component (mostly) so no layout shifts
export function useBlockingReservations(
  // null skips the query
  reservationUnit: BlockingReservationsReservationUnitProps | null,
  currentReservationPk?: number | null
) {
  const reservationUnitPk = reservationUnit?.pk ?? null;
  const lastPossibleDate = reservationUnit != null ? getLastPossibleReservationDate(reservationUnit) : null;
  // The buffer before a reservation on the next day can block the last slot of the last day.
  const end = lastPossibleDate != null ? addDays(lastPossibleDate, 1) : new Date();
  const { data, ...rest } = useAffectingReservationsQuery({
    pollInterval: BLOCKING_RESERVATIONS_POLL_INTERVAL_MS,
    // Without a last possible date, the reservation unit has no reservable times.
    skip: reservationUnitPk == null || reservationUnitPk < 1 || lastPossibleDate == null,
    // no-cache because we are polling and have no pagination
    // Apollo cant automatically merge when reservation is deleted
    fetchPolicy: "no-cache",
    variables: {
      pk: reservationUnitPk ?? 0,
      beginDate: formatApiDate(new Date()) ?? "",
      endDate: formatApiDate(end) ?? "",
      state: RELATED_RESERVATION_STATES,
    },
  });

  const { stopPolling, startPolling } = rest;
  useVisibilityChange({
    onHidden: stopPolling,
    onShow: () => startPolling(BLOCKING_RESERVATIONS_POLL_INTERVAL_MS),
  });

  const blockingReservations = filterNonNullable(data?.affectingReservations).filter(
    (r) => r.pk !== currentReservationPk
  );

  return {
    blockingReservations,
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
