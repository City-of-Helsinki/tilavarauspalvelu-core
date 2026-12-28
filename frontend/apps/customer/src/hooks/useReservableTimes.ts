import { useMemo } from "react";
import { filterNonNullable } from "ui/src/modules/helpers";
import type { ReservationUnitNode } from "@gql/gql-types";
import { generateReservableMap } from "@/modules/reservable";
import type { ReservableMap } from "@/modules/reservable";

export function useReservableTimes(reservationUnit: Pick<ReservationUnitNode, "reservableTimeSpans">): ReservableMap {
  const timespanMap: ReservableMap = useMemo(() => {
    const reservableTimeSpanList = filterNonNullable(reservationUnit.reservableTimeSpans);
    return generateReservableMap(reservableTimeSpanList);
  }, [reservationUnit.reservableTimeSpans]);

  return timespanMap;
}
