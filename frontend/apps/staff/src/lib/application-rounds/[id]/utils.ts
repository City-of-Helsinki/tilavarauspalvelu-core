import { differenceInWeeks } from "date-fns";
import { formatters as getFormatters } from "@ui/index";
import { parseApiDate } from "ui/src/modules/date-utils";
import type { ApplicationSectionNode } from "@gql/gql-types";
import { formatNumber } from "@/modules/helpers";

export function calculateAppliedReservationTime(
  applicationSection: Pick<
    ApplicationSectionNode,
    "reservationsBeginDate" | "reservationsEndDate" | "appliedReservationsPerWeek" | "reservationMinDuration"
  >
): {
  count: number;
  hours: number;
} {
  const begin = applicationSection.reservationsBeginDate
    ? parseApiDate(applicationSection.reservationsBeginDate)
    : undefined;
  const end = applicationSection.reservationsEndDate ? parseApiDate(applicationSection.reservationsEndDate) : undefined;
  const eventsPerWeek = applicationSection.appliedReservationsPerWeek ?? 0;
  const turns = begin && end ? differenceInWeeks(end, begin) * eventsPerWeek : 0;

  const minDuration = applicationSection.reservationMinDuration ?? 0;
  const totalHours = (turns * minDuration) / 3600;
  return { count: turns, hours: totalHours };
}

const formatters = getFormatters("fi");
export function formatAppliedReservationTime(time: { count: number; hours: number }): string {
  const { count, hours } = time;
  return `${formatNumber(count, "")} / ${formatters.oneDecimal?.format(hours) ?? hours} t`;
}
