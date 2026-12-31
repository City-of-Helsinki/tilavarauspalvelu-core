import { useEffect } from "react";
import { gql } from "@apollo/client";
import { useTranslation } from "next-i18next/pages";
import { errorToast } from "ui/src/components/toast";
import { filterNonNullable } from "ui/src/modules/helpers";
import { useReservationDenyReasonsQuery, ReservationDenyReasonOrderingChoices } from "@gql/gql-types";

export function useDenyReasonOptions() {
  const { t } = useTranslation();

  const { data, loading, error } = useReservationDenyReasonsQuery({
    variables: {
      orderBy: [ReservationDenyReasonOrderingChoices.RankAsc],
    },
  });

  useEffect(() => {
    if (error == null) return;
    errorToast({ text: t("errors:errorFetchingData") });
  }, [error, t]);

  const { reservationDenyReasons } = data ?? {};
  const denyReasonOptionList = filterNonNullable(reservationDenyReasons?.edges.map((x) => x?.node)).map((dr) => ({
    value: dr?.pk ?? 0,
    label: dr?.reasonFi ?? "",
  }));

  return { options: denyReasonOptionList, loading };
}

export const RESERVATION_DENY_REASONS_QUERY = gql`
  query ReservationDenyReasons($orderBy: [ReservationDenyReasonOrderingChoices]) {
    reservationDenyReasons(orderBy: $orderBy) {
      edges {
        node {
          id
          pk
          reasonFi
        }
      }
    }
  }
`;
