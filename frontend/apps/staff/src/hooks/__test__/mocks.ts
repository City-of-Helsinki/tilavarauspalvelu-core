import { addDays, addHours, startOfDay } from "date-fns";
import { GraphQLError } from "graphql";
import { createNodeId } from "ui/src/modules/helpers";
import {
  ReservationSeriesDocument,
  ReservationStartInterval,
  ReservationStateChoice,
  ReservationTypeChoice,
  ReserveeType,
  UpdateReservationSeriesDocument,
  UpdateStaffReservationDocument,
} from "@gql/gql-types";
import type { ReservationSeriesQuery } from "@gql/gql-types";

export const CHANGED_WORKING_MEMO = "Sisaisen kommentti";

export const MUTATION_DATA = {
  input: {
    pk: 1,
    reservationUnitPks: [1],
    type: ReservationTypeChoice.Behalf,
    reservationBlockWholeDay: false,
    bufferTimeBefore: 0,
    bufferTimeAfter: 0,
    reserveeType: ReserveeType.Company,
    reserveeFirstName: "Etunimi",
    reserveeLastName: "Sukunimi",
    reserveeOrganisationName: "Yhdistys007",
    reserveePhone: "43434343",
    reserveeEmail: "",
    reserveeIdentifier: "44444444",
    reserveeIsUnregisteredAssociation: true,
    freeOfChargeReason: "",
    name: "New name",
    description: "",
    numPersons: 10,
  },
  workingMemo: {
    pk: 1,
    workingMemo: CHANGED_WORKING_MEMO,
  },
};

function getValidInterval(daysToAdd: number) {
  const now = new Date();
  const begin = addHours(addDays(startOfDay(now), daysToAdd + 1), 6);
  return [begin.toISOString(), addHours(begin, 1).toISOString()];
}

type ReservationEdgeProps = {
  startingPk: number;
  recurringPk: number;
  state?: ReservationStateChoice;
};

function createReservation({
  pk,
  recurringPk,
  beginsAt,
  endsAt,
  state = ReservationStateChoice.Confirmed,
}: {
  pk: number;
  recurringPk: number;
  beginsAt: string;
  endsAt: string;
  state?: ReservationStateChoice;
}): NonNullable<ReservationSeriesQuery["reservationSeries"]>["reservations"][number] {
  return {
    bufferTimeAfter: 0,
    bufferTimeBefore: 0,
    totalPrice: null,
    paymentOrder: null,
    reservationUnit: {
      id: createNodeId("ReservationUnitNode", 1),
      pk: null,
      bufferTimeBefore: 0,
      bufferTimeAfter: 0,
      reservationStartInterval: ReservationStartInterval.Interval_15Minutes,
      unit: {
        id: createNodeId("UnitNode", 1),
        pk: 0,
      },
    },
    type: ReservationTypeChoice.Behalf,
    handlingDetails: null,
    reservationSeries: {
      id: createNodeId("ReservationSeriesNode", recurringPk),
      pk: recurringPk,
      weekdays: [],
      beginDate: "",
      endDate: "",
    },
    state,
    id: createNodeId("ReservationNode", pk),
    pk,
    beginsAt,
    endsAt,
  };
}

function createReservationEdge({
  startingPk,
  recurringPk,
  state = ReservationStateChoice.Confirmed,
}: ReservationEdgeProps): NonNullable<ReservationSeriesQuery["reservationSeries"]>["reservations"] {
  const begin1 = getValidInterval(0)[0];
  const end1 = getValidInterval(0)[1];
  const begin2 = getValidInterval(7)[0];
  const end2 = getValidInterval(7)[1];
  if (begin1 == null || end1 == null || begin2 == null || end2 == null) {
    throw new Error("Invalid dates");
  }
  return [
    createReservation({
      pk: startingPk,
      recurringPk,
      state,
      beginsAt: begin1,
      endsAt: end1,
    }),
    createReservation({
      pk: startingPk + 1,
      recurringPk,
      state,
      beginsAt: begin1,
      endsAt: end1,
    }),
  ];
}

function correctReservationSeriesQueryResult(
  startingPk: number,
  recurringPk: number,
  options?: {
    shouldFailAll?: boolean;
    shouldFailOnce?: boolean;
    allDenied?: boolean;
  }
) {
  const reservationList = createReservationEdge({
    startingPk,
    recurringPk,
  });
  const reservationSeries: NonNullable<ReservationSeriesQuery["reservationSeries"]> = {
    id: createNodeId("ReservationSeriesNode", recurringPk),
    reservations: reservationList,
    rejectedOccurrences: [],
  };

  return [
    {
      request: {
        query: ReservationSeriesDocument,
        variables: {
          id: createNodeId("ReservationSeriesNode", recurringPk),
        },
      },
      result: {
        data: {
          reservationSeries,
        },
      },
    },
    {
      request: {
        query: UpdateReservationSeriesDocument,
        variables: {
          input: {
            name: "Modify recurring name",
            pk: recurringPk,
            description: CHANGED_WORKING_MEMO,
          },
        },
      },
      result: {
        data: {
          updateReservationSeries: {
            pk: recurringPk,
            errors: null,
          },
        },
      },
    },
    {
      request: {
        query: UpdateStaffReservationDocument,
        variables: {
          input: { ...MUTATION_DATA.input, pk: startingPk },
          workingMemo: { ...MUTATION_DATA.workingMemo, pk: startingPk },
        },
      },
      result: {
        data: {
          staffReservationModify: { pk: startingPk, errors: null },
          updateReservationWorkingMemo: {
            workingMemo: CHANGED_WORKING_MEMO,
            errors: null,
          },
        },
      },
    },
    // Apollo uses each mock only once, so the retry needs a second mock.
    ...[
      { fail: (options?.shouldFailAll || options?.shouldFailOnce) ?? false },
      { fail: options?.shouldFailAll ?? false },
    ].map(({ fail }) => ({
      request: {
        query: UpdateStaffReservationDocument,
        variables: {
          input: { ...MUTATION_DATA.input, pk: startingPk + 1 },
          workingMemo: { ...MUTATION_DATA.workingMemo, pk: startingPk + 1 },
        },
      },
      ...(fail
        ? { error: new Error("Error") }
        : {
            result: {
              data: {
                staffReservationModify: { pk: startingPk + 1, errors: null },
                updateReservationWorkingMemo: {
                  workingMemo: CHANGED_WORKING_MEMO,
                  errors: null,
                },
              },
            },
          }),
    })),
  ];
}

export function createMocks() {
  return [
    // A single reservation that succeeds
    {
      request: {
        query: UpdateStaffReservationDocument,
        variables: MUTATION_DATA,
      },
      result: {
        data: {
          staffReservationModify: { pk: 1, errors: null },
          updateReservationWorkingMemo: {
            workingMemo: CHANGED_WORKING_MEMO,
            errors: null,
          },
        },
      },
    },
    // A single reservation that gets a network error once, then succeeds
    ...[{ fail: true }, { fail: false }].map(({ fail }) => ({
      request: {
        query: UpdateStaffReservationDocument,
        variables: {
          input: { ...MUTATION_DATA.input, pk: 101 },
          workingMemo: { ...MUTATION_DATA.workingMemo, pk: 101 },
        },
      },
      error: fail ? new Error("Error") : undefined,
      result: !fail
        ? {
            data: {
              staffReservationModify: { pk: 101, errors: null },
              updateReservationWorkingMemo: {
                workingMemo: CHANGED_WORKING_MEMO,
                errors: null,
              },
            },
          }
        : undefined,
    })),
    // networkError twice
    ...[1, 2].map(() => ({
      request: {
        query: UpdateStaffReservationDocument,
        variables: {
          input: { ...MUTATION_DATA.input, pk: 102 },
          workingMemo: { ...MUTATION_DATA.workingMemo, pk: 102 },
        },
      },
      error: new Error("Error"),
    })),
    // reservation that does not exist
    {
      request: {
        query: UpdateStaffReservationDocument,
        variables: {
          input: { ...MUTATION_DATA.input, pk: 666 },
          workingMemo: { ...MUTATION_DATA.workingMemo, pk: 666 },
        },
      },
      error: new Error("Error"),
    },
    // graphQLError
    {
      request: {
        query: UpdateStaffReservationDocument,
        variables: {
          input: { ...MUTATION_DATA.input, pk: 111 },
          workingMemo: { ...MUTATION_DATA.workingMemo, pk: 111 },
        },
      },
      result: {
        errors: [new GraphQLError("Error")],
      },
    },
    ...correctReservationSeriesQueryResult(21, 1),
    ...correctReservationSeriesQueryResult(31, 2, { shouldFailOnce: true }),
    ...correctReservationSeriesQueryResult(41, 3, { allDenied: true }),
    ...correctReservationSeriesQueryResult(51, 4, { shouldFailAll: true }),
  ];
}
