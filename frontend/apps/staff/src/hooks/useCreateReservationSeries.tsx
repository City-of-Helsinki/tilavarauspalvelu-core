import { gql } from "@apollo/client";
import { parseUIDateUnsafe, formatApiDateUnsafe } from "ui/src/modules/date-utils";
import {
  ReservationStateChoice,
  ReservationTypeChoice,
  ReservationTypeStaffChoice,
  useCreateReservationSeriesMutation,
} from "@gql/gql-types";
import type {
  ReservationSeriesCreateMutationInput,
  ReservationSeriesReservationCreateSerializerInput,
} from "@gql/gql-types";
/* eslint-disable-next-line import/no-cycle */
import { useSession } from "@/hooks";
import type { ReservationSeriesFormValues } from "@/schemas";

// Normal and seasonal types are not valid for a reservation series, so this throws for them.
function transformReservationTypeStaffChoice(t: ReservationTypeChoice): ReservationTypeStaffChoice {
  switch (t) {
    case ReservationTypeChoice.Staff:
      return ReservationTypeStaffChoice.Staff;
    case ReservationTypeChoice.Behalf:
      return ReservationTypeStaffChoice.Behalf;
    case ReservationTypeChoice.Blocked:
      return ReservationTypeStaffChoice.Blocked;
    case ReservationTypeChoice.Normal:
    case ReservationTypeChoice.Seasonal:
      throw new Error("Invalid reservation type");
  }
}

export function useCreateReservationSeries() {
  const [create] = useCreateReservationSeriesMutation();

  const createReservationSeries = (input: ReservationSeriesCreateMutationInput) => create({ variables: { input } });

  const { user } = useSession();

  // Throws when the user pk is missing or the reservation type is not valid.
  const mutate = async (props: {
    data: Omit<ReservationSeriesFormValues, "enableBufferTimeAfter" | "enableBufferTimeBefore">;
    skipDates: Date[];
    reservationUnitPk: number;
    buffers: { before?: number; after?: number };
  }): Promise<number | null> => {
    const { data, reservationUnitPk, buffers } = props;
    const {
      ageGroup,
      type,
      seriesName,
      comments,
      startingDate,
      startTime,
      endingDate,
      endTime,
      repeatOnDays: repeatOnDayList,
      repeatPattern,
      reserveeType,
      reserveeIsUnregisteredAssociation,
      reserveeIdentifier,
      ...rest
    } = data;

    if (user?.pk == null) {
      throw new Error("Current user pk missing");
    }
    const name = data.type === "BLOCKED" ? "BLOCKED" : (seriesName ?? "");

    const reservationDetails: ReservationSeriesReservationCreateSerializerInput = {
      ...rest,
      type: transformReservationTypeStaffChoice(type),
      reserveeIdentifier: !reserveeIsUnregisteredAssociation ? reserveeIdentifier : undefined,
      reserveeType: reserveeType,
      bufferTimeBefore: buffers.before,
      bufferTimeAfter: buffers.after,
      workingMemo: comments,
      state: ReservationStateChoice.Confirmed,
      user: user.pk,
    };

    const skipDateList: string[] = props.skipDates.map((d) => formatApiDateUnsafe(d));
    const input: ReservationSeriesCreateMutationInput = {
      reservationDetails,
      skipDates: skipDateList,
      ageGroup: !Number.isNaN(ageGroup) ? ageGroup : undefined,
      reservationUnit: reservationUnitPk,
      beginDate: formatApiDateUnsafe(parseUIDateUnsafe(startingDate)),
      beginTime: startTime,
      endDate: formatApiDateUnsafe(parseUIDateUnsafe(endingDate)),
      endTime,
      weekdays: repeatOnDayList,
      recurrenceInDays: repeatPattern === "weekly" ? 7 : 14,
      name,
      description: comments,
    };

    const { data: createResponse } = await createReservationSeries(input);

    return createResponse?.createReservationSeries?.pk ?? null;
  };

  return mutate;
}

export const CREATE_RESERVATION_SERIES = gql`
  mutation CreateReservationSeries($input: ReservationSeriesCreateMutationInput!) {
    createReservationSeries(input: $input) {
      pk
    }
  }
`;
