import { createNodeId } from "ui/src/modules/helpers";
import { ReservationStateChoice, useReservationEditPageQuery } from "@gql/gql-types";
import type { Maybe, ReservationEditPageQuery } from "@gql/gql-types";
/* eslint-disable-next-line import/no-cycle */
import { useReservationSeries } from "@/hooks";

type ReservationType = NonNullable<ReservationEditPageQuery["reservation"]>;

/// Past and DENIED reservations cannot be edited, but the UI shows all reservations of a series the same way.
/// So for a series this loads the next confirmed reservation. Otherwise the mutations work, but the UI does not show the changes.
export function useReservationEditData(pk: number): {
  reservation: Maybe<ReservationType> | undefined;
  loading: boolean;
  refetch: () => Promise<unknown>;
} {
  const { data, loading, refetch } = useReservationEditPageQuery({
    skip: !pk,
    fetchPolicy: "no-cache",
    variables: { id: createNodeId("ReservationNode", pk) },
  });

  const recurringPk = data?.reservation?.reservationSeries?.pk;
  const { reservations: reservationSeries } = useReservationSeries(recurringPk);

  // Filter here, not with query params. Query params break the cache of the reservation queries elsewhere.
  const possibleReservationList = reservationSeries
    .filter((x) => new Date(x.beginsAt) > new Date())
    .filter((x) => x.state === ReservationStateChoice.Confirmed);

  const nextPk = possibleReservationList?.at(0)?.pk ?? 0;
  const nextRecurrenceId = createNodeId("ReservationNode", nextPk);
  const { data: nextRecurrence, loading: nextReservationLoading } = useReservationEditPageQuery({
    skip: nextPk === 0,
    variables: {
      id: nextRecurrenceId,
    },
    fetchPolicy: "no-cache",
  });

  const reservation = recurringPk ? nextRecurrence?.reservation : data?.reservation;

  return {
    reservation,
    loading: loading || nextReservationLoading,
    refetch,
  };
}
