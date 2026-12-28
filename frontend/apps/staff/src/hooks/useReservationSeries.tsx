import { useEffect } from "react";
import { gql } from "@apollo/client";
import { useTranslation } from "next-i18next/pages";
import { errorToast } from "ui/src/components/toast";
import { createNodeId, filterNonNullable } from "ui/src/modules/helpers";
import { useReservationSeriesQuery } from "@gql/gql-types";
import type { Maybe } from "@gql/gql-types";

export function useReservationSeries(recurringPk: Maybe<number> | undefined) {
  const { t } = useTranslation();

  const { data, loading, refetch, error } = useReservationSeriesQuery({
    skip: !recurringPk,
    fetchPolicy: "cache-and-network",
    nextFetchPolicy: "cache-first",
    variables: { id: createNodeId("ReservationSeriesNode", recurringPk ?? 0) },
  });

  useEffect(() => {
    if (error == null) return;
    errorToast({ text: t("errors:errorFetchingData") });
  }, [error, t]);

  const { reservationSeries } = data ?? {};
  const reservationList = filterNonNullable(reservationSeries?.reservations);

  return {
    loading,
    reservations: reservationList,
    reservationSeries,
    refetch,
  };
}

export const RESERVATION_SERIES_QUERY = gql`
  query ReservationSeries($id: ID!) {
    reservationSeries(id: $id) {
      id
      rejectedOccurrences {
        id
        beginDatetime
        endDatetime
        rejectionReason
      }
      reservations {
        id
        ...DenyDialogFields
        ...ChangeReservationTime
        state
        reservationUnit {
          id
          unit {
            id
            pk
          }
        }
      }
    }
  }
`;
