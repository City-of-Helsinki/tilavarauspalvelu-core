import type { TFunction } from "next-i18next/pages";
import { getSeriesNotReservableErrors, getSeriesOverlapErrors } from "ui/src/modules/apollo/helpers";
import { formatApiDateInHelsinki, formatDate, parseApiDate } from "ui/src/modules/date-utils";

function formatHelsinkiDay(dateTime: string): string {
  const apiDate = formatApiDateInHelsinki(new Date(dateTime));
  return apiDate != null ? formatDate(parseApiDate(apiDate), { includeWeekday: true }) : "";
}

/// Get the message for a series mutation error that is about some of the reservations.
/// Returns null for all other errors.
export function getReservationSeriesErrorMessage(t: TFunction, error: unknown): string | null {
  const overlappingList = getSeriesOverlapErrors(error).flatMap((x) => x.overlapping);
  if (overlappingList.length > 0) {
    return t("myUnits:ReservationSeriesForm.newOverlapError", { count: overlappingList.length });
  }

  const notReservableList = getSeriesNotReservableErrors(error).flatMap((x) => x.notReservable);
  if (notReservableList.length > 0) {
    const dates = notReservableList.map((x) => formatHelsinkiDay(x.begin)).join(", ");
    return t("myUnits:ReservationSeriesForm.notReservableError", { dates });
  }

  return null;
}
