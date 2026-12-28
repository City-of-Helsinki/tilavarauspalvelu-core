import { getNextAvailableTime, getPossibleTimesForDay } from "@/modules/reservationUnit";
import type { AvailableTimesProps, GetPossibleTimesForDayProps } from "@/modules/reservationUnit";

export function useAvailableTimes({
  date: focusDate,
  duration,
  reservableTimes,
  reservationUnit,
  activeApplicationRounds: activeApplicationRoundList,
  blockingReservations: blockingReservationList,
}: Omit<GetPossibleTimesForDayProps, "reservationUnit"> & {
  reservationUnit: AvailableTimesProps["reservationUnit"];
}) {
  const common = {
    duration,
    reservableTimes,
    reservationUnit,
    activeApplicationRounds: activeApplicationRoundList,
    blockingReservations: blockingReservationList,
  } as const;
  const startingTimeOptionList = getPossibleTimesForDay({
    ...common,
    date: focusDate,
  });
  const nextAvailableTime = getNextAvailableTime({
    ...common,
    start: focusDate,
  });

  return {
    startingTimeOptions: startingTimeOptionList,
    nextAvailableTime,
  };
}
