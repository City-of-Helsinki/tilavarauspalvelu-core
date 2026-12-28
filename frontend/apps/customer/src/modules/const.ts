import type { TFunction } from "i18next";

export { isBrowser } from "ui/src/modules/helpers";
export { genericTermsVariant } from "ui/src/modules/const";

export const mapUrlPrefix = "https://palvelukartta.hel.fi/";

export const ANALYTICS_COOKIE_GROUP_NAME = "statistics";

/// Message of the error that cancels a route change (see useUnsavedChangesWarning). Sentry ignores it.
export const ROUTE_CHANGE_CANCELLED_MESSAGE = "Route change cancelled because of unsaved changes";

// Poll other reservations when user is looking at the reservation calendar
export const BLOCKING_RESERVATIONS_POLL_INTERVAL_MS = 30 * 1000;
// Poll after webstore redirect to success to wait for backend webhook to be activated
export const WEBSTORE_SUCCESS_POLL_INTERVAL_MS = 500;
// Timeout webstore redirect if backend hasn't confirmed the reservation
export const WEBSTORE_SUCCESS_POLL_TIMEOUT_MS = 30 * 1000;

export const SEARCH_PAGING_LIMIT = 36;

type DurationOption = { label: string; value: number };
function durationMinuteOptions(t: TFunction) {
  const durationList: DurationOption[] = [];
  let minute = 30; // No zero option. A reservation always has a positive duration.
  while (minute <= 90) {
    durationList.push({
      label: t("common:minute_other", { count: minute }),
      value: minute,
    });
    minute += 30;
  }
  return durationList;
}

/// @returns an array of duration options in minutes
export function getDurationOptions(t: TFunction): DurationOption[] {
  const timeList: DurationOption[] = [];
  let hour = 2;
  let minute = 0;

  while (hour < 24) {
    timeList.push({
      label: t("common:hour_other", { count: hour + minute / 60 }),
      value: hour * 60 + minute,
    });
    minute += 30;
    if (minute === 60) {
      minute = 0;
      hour++;
    }
  }

  return [...durationMinuteOptions(t), ...timeList];
}
