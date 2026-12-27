import { addDays, addMonths } from "date-fns";
import { createNodeId } from "ui/src/modules/helpers";
import { ApplicationSectionStatusChoice, Priority, Weekday } from "@gql/gql-types";
import type { ApplicationSectionMock, ReservationUnitOptionMock, SuitableTimeRangeMock } from "./application.mocks";
import { createMockReservationUnit } from "./reservation-unit.mocks";
import { generateNameFragment } from "./test.gql.utils";

type SectionFields = Omit<ApplicationSectionMock, "reservationUnitOptions" | "suitableTimeRanges">;

export type ApplicationSectionMockOptions = Partial<SectionFields> &
  Readonly<{
    /// The number of reservation unit options. The reservation units have the pks 1 to `count`, in that order.
    reservationUnitOptionCount?: number;
    /// One suitable time range for each item. Each range changes the fields of the default range, which is a primary
    /// range on Wednesday from 08:00 to 16:00.
    suitableTimeRangeList?: ReadonlyArray<Partial<SuitableTimeRangeMock>>;
  }>;

/// Creates an application section. By default it has valid page 1 data and one reservation unit.
/// It has no suitable time ranges, so page 2 is not valid until `suitableTimeRangeList` has a range.
/// An option exists only for a change that touches more than one field, or a change that must keep fields in step.
/// Give the field itself for a change to one field.
///
/// @param now the reservations start one day after the default reservation period of the round starts
export function createMockApplicationSection({
  pk,
  now,
  reservationUnitOptionCount = 1,
  suitableTimeRangeList = [],
  ...overrides
}: ApplicationSectionMockOptions & Readonly<{ pk: number; now: Date }>): ApplicationSectionMock {
  const reservationPeriodBegin = addMonths(now, 1);
  return {
    id: createNodeId("ApplicationSectionNode", pk),
    pk,
    status: ApplicationSectionStatusChoice.Unallocated,
    name: "foobar",
    reservationMinDuration: 2 * 60 * 60,
    reservationMaxDuration: 4 * 60 * 60,
    numPersons: 1,
    reservationsBeginDate: addDays(reservationPeriodBegin, 1).toISOString(),
    reservationsEndDate: addDays(reservationPeriodBegin, 31).toISOString(),
    appliedReservationsPerWeek: 1,
    ageGroup: {
      id: createNodeId("AgeGroupNode", 1),
      pk: 1,
      minimum: 1,
      maximum: null,
    },
    purpose: {
      id: createNodeId("IntendedUseNode", 1),
      pk: 1,
      ...generateNameFragment("IntendedUseNode"),
    },
    priceOption: null,
    sport: null,
    sportOther: "",
    participantGender: null,
    leagueLevel: "",
    multipleReservationsPerDayWish: "",
    ...overrides,
    reservationUnitOptions: Array.from({ length: reservationUnitOptionCount }, (_, i) =>
      createReservationUnitOption({ sectionPk: pk, order: i + 1 })
    ),
    suitableTimeRanges: suitableTimeRangeList.map((rangeOverrides, i) => {
      const childPk = getChildPk(pk, i + 1);
      return {
        id: createNodeId("SuitableTimeRangeNode", childPk),
        pk: childPk,
        beginTime: "08:00",
        endTime: "16:00",
        dayOfTheWeek: Weekday.Wednesday,
        priority: Priority.Primary,
        ...rangeOverrides,
      };
    }),
  };
}

export function createMockPriceOption({
  pk,
  nameFi = `Price option ${pk}`,
}: Readonly<{ pk: number; nameFi?: string }>): SectionFields["priceOption"] {
  return { id: createNodeId("PriceOptionNode", pk), pk, nameFi, nameEn: null, nameSv: null };
}

function createReservationUnitOption({
  sectionPk,
  order,
}: Readonly<{ sectionPk: number; order: number }>): ReservationUnitOptionMock {
  const pk = getChildPk(sectionPk, order);
  return {
    id: createNodeId("ReservationUnitOptionNode", pk),
    pk,
    preferredOrder: order,
    reservationUnit: createMockReservationUnit({ pk: order }),
  };
}

/// A pk for a child node. It is unique in the application if no section has 100 children of one type.
/// The children of section 1 have the pks 1, 2, 3 and so on. The children of section 2 start from 101.
function getChildPk(sectionPk: number, index: number): number {
  return (sectionPk - 1) * 100 + index;
}
