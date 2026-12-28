import React from "react";
import type { ReservationUnitCardFragment } from "@gql/gql-types";
import { ReservationUnitCard } from "./ReservationUnitCard";

type ReservationUnitListProps = Readonly<{
  reservationUnits: Readonly<ReservationUnitCardFragment[]>;
  unitPk: number;
}>;

export function ReservationUnitList({ reservationUnits, unitPk }: ReservationUnitListProps): React.ReactElement {
  return (
    <>
      {reservationUnits.map((resUnit) => (
        <ReservationUnitCard reservationUnit={resUnit} unitPk={unitPk} key={resUnit.pk} />
      ))}
    </>
  );
}
