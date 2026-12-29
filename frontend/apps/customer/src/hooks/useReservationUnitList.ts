import { useSearchParams } from "next/navigation";
import { filterNonNullable } from "ui/src/modules/helpers";
import type { ReservationUnitNode } from "@gql/gql-types";
import { useSearchModify } from "./useSearchValues";

type NodeList = Array<Pick<ReservationUnitNode, "pk">>;
type Node = NonNullable<NodeList>[0];
type ReservationUnitList = {
  getReservationUnits: () => number[];
  selectReservationUnit: (reservationUnit: Node) => void;
  containsReservationUnit: (reservationUnit: Node) => boolean;
  removeReservationUnit: (reservationUnit: Node) => void;
  clearSelections: () => void;
  PARAM_NAME: string;
};

type HookVars = {
  reservationUnits?: Readonly<NodeList>;
};

export const SEASONAL_SELECTED_PARAM_KEY = "selectedReservationUnits";

/// @param round - filters the reservation units by the application round
export function useReservationUnitList(round: HookVars | undefined): ReservationUnitList {
  const searchValues = useSearchParams();
  const { handleRouteChange } = useSearchModify();

  const selectReservationUnit: (reservationUnit: Node) => Promise<void> = async (ru) => {
    if (ru.pk == null) {
      return;
    }
    const newSearchParams = new URLSearchParams(searchValues);
    newSearchParams.append(SEASONAL_SELECTED_PARAM_KEY, ru.pk.toString());
    await handleRouteChange(newSearchParams);
  };

  const removeReservationUnit: (reservationUnit: Node) => Promise<void> = async (ru) => {
    if (!ru.pk) {
      return;
    }
    const newSearchParams = new URLSearchParams(searchValues);
    newSearchParams.delete(SEASONAL_SELECTED_PARAM_KEY, ru.pk.toString());
    await handleRouteChange(newSearchParams);
  };

  const clearSelections: () => Promise<void> = async () => {
    const newSearchParams = new URLSearchParams(searchValues);
    newSearchParams.delete(SEASONAL_SELECTED_PARAM_KEY);
    await handleRouteChange(newSearchParams);
  };

  const containsReservationUnit = (ru: Node): boolean => {
    if (ru.pk == null) {
      return false;
    }
    return searchValues.has(SEASONAL_SELECTED_PARAM_KEY, ru.pk.toString());
  };

  const getReservationUnits = (): number[] => {
    const pks = searchValues
      .getAll(SEASONAL_SELECTED_PARAM_KEY)
      .map(Number)
      .filter((x) => Number.isInteger(x));
    if (round) {
      const roundReservationUnitPkList = filterNonNullable(round.reservationUnits?.map((ru) => ru.pk));
      return pks.filter((pk) => roundReservationUnitPkList.includes(pk));
    }
    return pks;
  };

  return {
    selectReservationUnit,
    containsReservationUnit,
    clearSelections,
    removeReservationUnit,
    getReservationUnits,
    PARAM_NAME: SEASONAL_SELECTED_PARAM_KEY,
  };
}
