import { gql } from "@apollo/client";
import { useTranslation } from "next-i18next/pages";
import { errorToast } from "ui/src/components/toast";
import { filterNonNullable } from "ui/src/modules/helpers";
import { useReservationDenyReasonsQuery, ReservationDenyReasonOrderingChoices } from "@gql/gql-types";

export function useDenyReasonOptions() {
  const { t } = useTranslation();

  const { data, loading } = useReservationDenyReasonsQuery({
    variables: {
      orderBy: [ReservationDenyReasonOrderingChoices.RankAsc],
    },
    onError: () => {
      errorToast({ text: t("errors:errorFetchingData") });
    },
  });
  const { reservationDenyReasonsAll } = data ?? {};
  const denyReasonOptions = filterNonNullable(reservationDenyReasonsAll).map((dr) => ({
    value: dr?.pk ?? 0,
    label: dr?.reasonFi ?? "",
  }));

  return { options: denyReasonOptions, loading };
}

export const RESERVATION_DENY_REASONS_QUERY = gql`
  query ReservationDenyReasons($orderBy: [ReservationDenyReasonOrderingChoices]) {
    reservationDenyReasonsAll(orderBy: $orderBy) {
      id
      pk
      reasonFi
    }
  }
`;
