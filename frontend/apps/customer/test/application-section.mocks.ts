import { addDays, addMonths } from "date-fns";
import { createNodeId } from "ui/src/modules/helpers";
import { ApplicationSectionStatusChoice, Priority, Weekday } from "@gql/gql-types";
import type { ApplicationSectionMock, ReservationUnitOptionMock, SuitableTimeRangeMock } from "./application.mocks";
import { createMockReservationUnit } from "./reservation-unit.mocks";
import { generateNameFragment } from "./test.gql.utils";

type SectionFields = Omit<ApplicationSectionMock, "reservationUnitOptions" | "suitableTimeRanges">;

/// Builds an application section. By default it has valid page 1 data and one reservation unit.
/// It has no suitable time ranges, so page 2 is not valid until `withSuitableTimeRange` is called.
/// A method exists only for a change that touches more than one field, or a change that must keep fields in step.
/// Use `with` for a change to one field.
export class ApplicationSectionBuilder {
  private section: SectionFields;
  private reservationUnitOptionList: ReservationUnitOptionMock[] = [];
  private readonly suitableTimeRangeList: SuitableTimeRangeMock[] = [];

  /// @param now the reservations start one day after the default reservation period of the round starts
  constructor({ pk, now }: { pk: number; now: Date }) {
    const reservationPeriodBegin = addMonths(now, 1);
    this.section = {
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
    };
    this.withReservationUnitOptions({ count: 1 });
  }

  /// Replaces the options with `count` options. The reservation units have the pks 1 to `count`, in that order.
  withReservationUnitOptions({ count }: { count: number }): this {
    this.reservationUnitOptionList = Array.from({ length: count }, (_, i) => {
      const order = i + 1;
      const pk = this.childPk(order);
      return {
        id: createNodeId("ReservationUnitOptionNode", pk),
        pk,
        preferredOrder: order,
        reservationUnit: createMockReservationUnit({ pk: order }),
      };
    });
    return this;
  }

  /// Adds a suitable time range. The default is a primary range on Wednesday from 08:00 to 16:00.
  withSuitableTimeRange(overrides: Partial<SuitableTimeRangeMock> = {}): this {
    const pk = this.childPk(this.suitableTimeRangeList.length + 1);
    this.suitableTimeRangeList.push({
      id: createNodeId("SuitableTimeRangeNode", pk),
      pk,
      beginTime: "08:00",
      endTime: "16:00",
      dayOfTheWeek: Weekday.Wednesday,
      priority: Priority.Primary,
      ...overrides,
    });
    return this;
  }

  withPriceOption({ pk, nameFi = `Price option ${pk}` }: { pk: number; nameFi?: string }): this {
    return this.with({
      priceOption: { id: createNodeId("PriceOptionNode", pk), pk, nameFi, nameEn: null, nameSv: null },
    });
  }

  with(overrides: Partial<SectionFields>): this {
    this.section = { ...this.section, ...overrides };
    return this;
  }

  /// Returns a new object on each call. A later change to the builder does not change an object that is already built.
  build(): ApplicationSectionMock {
    return {
      ...this.section,
      reservationUnitOptions: [...this.reservationUnitOptionList],
      suitableTimeRanges: [...this.suitableTimeRangeList],
    };
  }

  /// A pk for a child node. It is unique in the application if no section has 100 children of one type.
  /// The children of section 1 have the pks 1, 2, 3 and so on. The children of section 2 start from 101.
  private childPk(index: number): number {
    return ((this.section.pk ?? 1) - 1) * 100 + index;
  }
}
