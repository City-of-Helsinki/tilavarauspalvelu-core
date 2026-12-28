import { useEffect } from "react";
import { useLocalStorage } from "react-use";

/// Removes the "reservation" key that some browsers still have in local storage. The app does not write it.
export function useRemoveStoredReservation() {
  const [storedReservation, , removeStoredReservation] = useLocalStorage<unknown>("reservation");

  useEffect(() => {
    if (storedReservation) removeStoredReservation();
  }, [storedReservation, removeStoredReservation]);
}
