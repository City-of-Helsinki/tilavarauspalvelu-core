import React from "react";
import type { ReservationUnitCardFragment } from "@gql/gql-types";
import { ReservationUnitCard } from "./ReservationUnitCard";

type ReservationUnitListProps = Readonly<{
  reservationUnits: Readonly<ReservationUnitCardFragment[]>;
  unitPk: number;
}>;

export function ReservationUnitList({
  reservationUnits: reservationUnitList,
  unitPk,
}: ReservationUnitListProps): React.ReactElement {
  return (
    <>
      {reservationUnitList.map((r) => (
        <ReservationUnitCard reservationUnit={r} unitPk={unitPk} key={r.pk} />
      ))}
    </>
  );
}
