import { InMemoryCache } from "@apollo/client";
import { addDays, addHours, nextMonday, set } from "date-fns";
import { RELATED_RESERVATION_STATES } from "ui/src/modules/const";
import { formatApiDateUnsafe } from "ui/src/modules/date-utils";
import { createNodeId } from "ui/src/modules/helpers";
import {
  AuthenticationType,
  ReservationStartInterval,
  TermsOfUseTypeChoices,
  ReservationTypeChoice,
  CreateStaffReservationDocument,
  ReservationUnitDocument,
  CreateReservationSeriesDocument,
  CurrentUserDocument,
  FilterOptionsDocument,
  TermsOfUseDocument,
  AccessType,
  ReservationStateChoice,
  ReservationsByReservationUnitDocument,
  ReservationFormType,
} from "@gql/gql-types";
import type {
  ReservationUnitQuery,
  CreateStaffReservationFragment,
  CurrentUserQuery,
  FilterOptionsQuery,
  TermsOfUseQuery,
  ReservationsByReservationUnitQueryVariables,
  ReservationsByReservationUnitQuery,
  CalendarReservationFragment,
} from "@gql/gql-types";

export function createReservationUnits(): CreateStaffReservationFragment[] {
  return [
    createReservationUnitFragment({ pk: 1, nameFi: "Unit" }),
    createReservationUnitFragment({ pk: 2, nameFi: "Absolute" }),
  ];
}

const emptyTerms = {
  id: "",
  textFi: "",
  nameFi: "",
  termsType: TermsOfUseTypeChoices.Payment,
};

export const YEAR = 2024;

function createReservationUnitFragment({ pk, nameFi }: { pk: number; nameFi: string }): CreateStaffReservationFragment {
  return {
    authentication: AuthenticationType.Weak,
    nameFi,
    pk,
    id: createNodeId("ReservationUnitNode", pk),
    bufferTimeBefore: 0,
    bufferTimeAfter: 0,
    minPersons: null,
    maxPersons: null,
    reservationStartInterval: ReservationStartInterval.Interval_15Minutes,
    pricingTerms: emptyTerms,
    paymentTerms: emptyTerms,
    cancellationTerms: emptyTerms,
    serviceSpecificTerms: emptyTerms,
    reservationForm: ReservationFormType.PurposeForm,
  };
}

// The first Monday after the first day of each month has a reservation from 9:00 to 12:00.
export const mondayMorningReservationList = [...Array.from({ length: 12 }).keys()].map((x) => {
  const firstMonday = nextMonday(new Date(YEAR, x, 1));
  const begin = set(firstMonday, { hours: 9, minutes: 0, milliseconds: 0 });
  const end = set(firstMonday, { hours: 12, minutes: 0, milliseconds: 0 });
  return {
    begin,
    end,
  };
});

// Every day has five one hour reservations from 15:00 to 20:00.
const firstDay = new Date(YEAR, 1, 1);
const everydayReservationList = [...Array.from({ length: 365 }).keys()].reduce(
  (agv: Array<{ begin: Date; end: Date }>, i) => {
    const begin = set(firstDay, {
      date: i,
      hours: 15,
      minutes: 0,
      milliseconds: 0,
    });
    const end = addHours(begin, 1);
    return [
      ...agv,
      ...[...Array.from({ length: 5 }).keys()].map((j) => ({
        begin: set(begin, {
          hours: 15 + j,
        }),
        end: set(end, {
          hours: 16 + j,
        }),
      })),
    ];
  },
  []
);

const reservationsByUnitResponse: CalendarReservationFragment[] = [
  ...mondayMorningReservationList,
  ...everydayReservationList,
]
  // Sort by time, so that the Monday reservations are not all at the start.
  .sort((x, y) => x.begin.getTime() - y.begin.getTime())
  .map((x) => ({
    __typename: "ReservationNode",
    id: createNodeId("ReservationNode", 1),
    beginsAt: x.begin.toUTCString(),
    endsAt: x.end.toUTCString(),
    bufferTimeBefore: 0,
    bufferTimeAfter: 0,
    accessType: AccessType.Unrestricted,
    name: "Test reservation",
    reserveeName: "Test reservee",
    pk: 1,
    state: ReservationStateChoice.Confirmed,
    user: null,
    type: ReservationTypeChoice.Normal,
    affectedReservationUnits: [],
    reservationSeries: null,
  }));

const AdminUserMock: CurrentUserQuery = {
  currentUser: {
    id: "UserNode:1",
    username: "test",
    firstName: "Test",
    lastName: "User",
    email: "test@foobar.com",
    isSuperuser: true,
    isAdAuthenticated: true,
    pk: 1,
    unitRoles: [],
    generalRoles: [],
  },
};

const OptionsMock: FilterOptionsQuery = {
  reservationPurposes: {
    edges: [],
  },
  ageGroups: {
    edges: [],
  },
  unitGroups: {
    edges: [],
  },
  reservationUnitTypes: {
    edges: [],
  },
  reservationUnitsAll: [],
  unitsAll: [],
};

const TermsOfUseMock: TermsOfUseQuery = {
  termsOfUse: {
    edges: [],
  },
};

const otherMockList = [
  {
    request: {
      query: FilterOptionsDocument,
    },
    result: {
      data: OptionsMock,
    },
  },
  {
    request: {
      query: TermsOfUseDocument,
      variables: {
        termsType: TermsOfUseTypeChoices.Generic,
        pk: "booking",
      },
    },
    result: {
      data: TermsOfUseMock,
    },
  },
  {
    request: {
      query: CurrentUserDocument,
    },
    result: {
      data: AdminUserMock,
    },
  },
  {
    request: {
      query: ReservationUnitDocument,
      variables: { id: createNodeId("ReservationUnitNode", 1) },
    },
    result: {
      data: createReservationUnitResponse(),
    },
  },
  {
    request: {
      query: CreateStaffReservationDocument,
    },
    result: {
      data: {
        pk: 1,
      },
    },
  },
  {
    request: {
      query: CreateReservationSeriesDocument,
    },
    result: {
      data: {
        pk: 1,
      },
    },
  },
];

function createInIntervalQueryMock({ begin, end }: { begin: Date; end: Date }) {
  const beginDate = formatApiDateUnsafe(begin);
  const endDate = formatApiDateUnsafe(end);
  const variables: ReservationsByReservationUnitQueryVariables = {
    id: createNodeId("ReservationUnitNode", 1),
    pk: 1,
    beginDate,
    endDate,
    state: RELATED_RESERVATION_STATES,
  };
  return {
    request: {
      query: ReservationsByReservationUnitDocument,
      variables,
    },
    result: {
      data: createReservationsInIntervalResponse(),
    },
  };
}

export function createGraphQLMocks({ begin, end }: { begin: Date; end: Date }) {
  const now = new Date();
  return [
    createInIntervalQueryMock({ begin: now, end: addDays(Date.now(), 1) }),
    createInIntervalQueryMock({ begin, end }),
    // The Apollo mock provider uses each mock once, so add one result for each fetch.
    createInIntervalQueryMock({ begin, end: addDays(end, 1) }),
    createInIntervalQueryMock({ begin, end: addDays(end, 1) }),
    ...otherMockList,
  ];
}

export function createNotReservableSeriesMock() {
  return {
    request: {
      query: CreateReservationSeriesDocument,
    },
    variableMatcher: () => true,
    result: {
      errors: [
        {
          message: "Not all reservations can be made due to falling outside reservable times.",
          extensions: {
            code: "RESERVATION_SERIES_NOT_OPEN",
            not_reservable: [{ begin: "2024-06-04T10:00:00+03:00", end: "2024-06-04T11:00:00+03:00" }],
          },
        },
      ],
    },
  };
}

/// The session hook reads the current user only from the cache.
export function createCacheWithCurrentUser(): InMemoryCache {
  const cache = new InMemoryCache({ addTypename: false });
  cache.writeQuery({ query: CurrentUserDocument, data: AdminUserMock });
  return cache;
}

function createReservationUnitResponse(): ReservationUnitQuery {
  return {
    reservationUnit: createReservationUnitFragment({
      pk: 1,
      nameFi: "Studiohuone 1 + soittimet",
    }),
  };
}

function createReservationsInIntervalResponse(): ReservationsByReservationUnitQuery {
  return {
    reservationUnit: {
      id: createNodeId("ReservationUnitNode", 1),
      reservations: reservationsByUnitResponse,
    },
    affectingReservations: reservationsByUnitResponse,
  };
}
