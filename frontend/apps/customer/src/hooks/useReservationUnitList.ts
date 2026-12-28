import { useSearchParams } from "next/navigation";
import { filterNonNullable } from "ui/src/modules/helpers";
import type { ReservationUnitNode } from "@gql/gql-types";
import { useSearchModify } from "./useSearchValues";

type NodeList = Array<Pick<ReservationUnitNode, "pk">>;
type Node = NonNullable<NodeList>[0];
type ReservationUnitList = {
  getReservationUnits: () => number[];
  selectReservationUnit: (ru: Node) => void;
  containsReservationUnit: (ru: Node) => boolean;
  removeReservationUnit: (ru: Node) => void;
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

  const selectReservationUnit: (ru: Node) => Promise<void> = async (ru) => {
    if (ru.pk == null) {
      return;
    }
    const vals = new URLSearchParams(searchValues);
    vals.append(SEASONAL_SELECTED_PARAM_KEY, ru.pk.toString());
    await handleRouteChange(vals);
  };

  const removeReservationUnit: (ru: Node) => Promise<void> = async (ru) => {
    if (!ru.pk) {
      return;
    }
    const vals = new URLSearchParams(searchValues);
    vals.delete(SEASONAL_SELECTED_PARAM_KEY, ru.pk.toString());
    await handleRouteChange(vals);
  };

  const clearSelections: () => Promise<void> = async () => {
    const vals = new URLSearchParams(searchValues);
    vals.delete(SEASONAL_SELECTED_PARAM_KEY);
    await handleRouteChange(vals);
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
      const roundRuPkList = filterNonNullable(round.reservationUnits?.map((ru) => ru.pk));
      return pks.filter((pk) => roundRuPkList.includes(pk));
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
