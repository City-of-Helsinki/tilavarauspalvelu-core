import { useEffect } from "react";
import { gql } from "@apollo/client";
import { useTranslation } from "next-i18next/pages";
import { errorToast } from "ui/src/components/toast";
import { RELATED_RESERVATION_STATES } from "ui/src/modules/const";
import { formatApiDate } from "ui/src/modules/date-utils";
import { createNodeId, filterNonNullable } from "ui/src/modules/helpers";
import type { OptionT } from "ui/src/modules/search";
import { AuthenticationType, useReservationUnitsByUnitQuery } from "@gql/gql-types";
import type { ReservationUnitsByUnitQuery } from "@gql/gql-types";

export type ReservationUnitOption = {
  isDraft: boolean;
} & OptionT;
type UseUnitResourcesProps = Readonly<{
  begin: Date;
  unitPk: number;
  reservationUnitOptions: ReadonlyArray<ReservationUnitOption>;
  reservationUnitTypeFilter?: number[];
}>;

type ReservationType = NonNullable<ReservationUnitsByUnitQuery["affectingReservations"]>[number];
type ReservationUnitType = NonNullable<NonNullable<ReservationUnitsByUnitQuery["unit"]>["reservationUnits"]>[number];

function createDummyReservationUnit(option: ReservationUnitOption): ReservationUnitType {
  return {
    id: createNodeId("ReservationUnitNode", option.value),
    pk: option.value,
    nameFi: option.label,
    bufferTimeBefore: 0,
    bufferTimeAfter: 0,
    isDraft: option.isDraft,
    reservationUnitType: null,
    spaces: [],
    reservableTimeSpans: [],
    authentication: AuthenticationType.Weak,
  };
}

export function useUnitResources({
  begin,
  unitPk,
  reservationUnitOptions: reservationUnitOptionList, // Prefills the calendar before the data loads
  reservationUnitTypeFilter = [],
}: UseUnitResourcesProps) {
  const { t } = useTranslation();

  const { data, previousData, loading, error } = useReservationUnitsByUnitQuery({
    skip: Number(unitPk) <= 0,
    variables: {
      id: createNodeId("UnitNode", unitPk),
      pk: Number(unitPk),
      beginDate: formatApiDate(begin) ?? "",
      endDate: formatApiDate(begin) ?? "",
      state: RELATED_RESERVATION_STATES,
    },
  });

  useEffect(() => {
    if (error == null) return;
    errorToast({ text: t("errors:errorFetchingData") });
  }, [error, t]);

  const { affectingReservations: affectingReservationList, unit } = data ?? previousData ?? {};

  let reservationUnitList =
    unit?.reservationUnits ?? reservationUnitOptionList.map((option) => createDummyReservationUnit(option));
  if (reservationUnitTypeFilter?.length) {
    reservationUnitList = reservationUnitList.filter(
      (ru) => ru.reservationUnitType?.pk != null && reservationUnitTypeFilter.includes(ru.reservationUnitType.pk)
    );
  }

  const resourceList = reservationUnitList.map((x) => {
    const affecting = affectingReservationList?.filter((y) => doesReservationAffectReservationUnit(y, x.pk ?? 0));
    const eventList = filterNonNullable(affecting);

    return {
      pk: x.pk ?? 0,
      title: x.nameFi ?? "",
      isDraft: x.isDraft,
      events: eventList.map((y) => ({
        event: y,
        title: y.name ?? "",
        start: new Date(y.beginsAt),
        end: new Date(y.endsAt),
      })),
      reservableTimeSpans:
        x.reservableTimeSpans?.map((rts) => ({
          start: new Date(rts.startDatetime),
          end: new Date(rts.endDatetime),
        })) ?? [],
    };
  });

  return { loading, resources: resourceList };
}

function doesReservationAffectReservationUnit(reservation: ReservationType, reservationUnitPk: number) {
  return reservation.affectedReservationUnits?.some((pk) => pk === reservationUnitPk);
}

export const RESERVATION_UNITS_BY_UNIT_QUERY = gql`
  query ReservationUnitsByUnit(
    $id: ID!
    $pk: Int!
    $state: [ReservationStateChoice]
    $beginDate: Date!
    $endDate: Date!
  ) {
    unit(id: $id) {
      id
      reservationUnits {
        id
        pk
        nameFi
        spaces {
          id
          pk
        }
        reservationUnitType {
          id
          pk
        }
        bufferTimeBefore
        bufferTimeAfter
        isDraft
        authentication
        reservableTimeSpans(startDate: $beginDate, endDate: $endDate) {
          startDatetime
          endDatetime
        }
      }
    }
    affectingReservations(beginDate: $beginDate, endDate: $endDate, state: $state, forUnits: [$pk]) {
      ...ReservationUnitReservations
    }
  }
`;
