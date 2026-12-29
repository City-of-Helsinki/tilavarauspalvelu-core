import { describe, expect, it } from "vitest";
import type { ReadonlyURLSearchParams } from "next/navigation";
import {
  AccessCodeState,
  ApplicationSectionStatusChoice,
  ApplicationStatusChoice,
  MunicipalityChoice,
  OrderStatusWithFree,
  ReservationStateChoice,
  ReservationTypeChoice,
  ReservationUnitPublishingState,
  ReserveeType,
  Weekday,
} from "@gql/gql-types";
import { VALID_ALLOCATION_APPLICATION_STATUSES } from "@/modules/const";
import { getFilterSearchParams } from "./useGetFilterSearchParams";

function toSearchParams(init: Array<[string, string]>): ReadonlyURLSearchParams {
  return new URLSearchParams(init) as ReadonlyURLSearchParams;
}

describe("getFilterSearchParams", () => {
  it("leaves every filter undefined when there are no search params", () => {
    const result = getFilterSearchParams({ searchParams: toSearchParams([]) });
    expect(result.unitFilter).toBeUndefined();
    expect(result.textFilter).toBeUndefined();
    expect(result.reservationStatusFilter).toBeUndefined();
    expect(result.weekDayFilter).toBeUndefined();
    expect(result.recurringFilter).toBeUndefined();
    // the application status filter is the one filter with a default
    expect(result.applicationStatusFilter).toEqual(VALID_ALLOCATION_APPLICATION_STATUSES);
  });

  it("transforms each enum param into its gql enum value", () => {
    const result = getFilterSearchParams({
      searchParams: toSearchParams([
        ["applicantType", ReserveeType.Individual],
        ["state", ReservationStateChoice.Confirmed],
        ["sectionStatus", ApplicationSectionStatusChoice.Handled],
        ["accessCodeState", AccessCodeState.AccessCodeCreated],
        ["reservationType", ReservationTypeChoice.Staff],
        ["orderStatus", OrderStatusWithFree.Paid],
        ["reservationUnitState", ReservationUnitPublishingState.Published],
        ["municipality", MunicipalityChoice.Helsinki],
        ["status", ApplicationStatusChoice.Handled],
        ["weekday", "1"],
      ]),
    });
    expect(result.applicantTypeFilter).toEqual([ReserveeType.Individual]);
    expect(result.reservationStatusFilter).toEqual([ReservationStateChoice.Confirmed]);
    expect(result.sectionStatusFilter).toEqual([ApplicationSectionStatusChoice.Handled]);
    expect(result.accessCodeStateFilter).toEqual([AccessCodeState.AccessCodeCreated]);
    expect(result.reservationTypeFilter).toEqual([ReservationTypeChoice.Staff]);
    expect(result.orderStatusFilter).toEqual([OrderStatusWithFree.Paid]);
    expect(result.reservationUnitStateFilter).toEqual([ReservationUnitPublishingState.Published]);
    expect(result.municipalityFilter).toEqual([MunicipalityChoice.Helsinki]);
    expect(result.applicationStatusFilter).toEqual([ApplicationStatusChoice.Handled]);
    expect(result.weekDayFilter).toEqual([Weekday.Tuesday]);
  });

  it("drops values that are not known enum members", () => {
    const result = getFilterSearchParams({
      searchParams: toSearchParams([
        ["applicantType", "NOT_A_RESERVEE_TYPE"],
        ["state", "NOT_A_STATE"],
        ["municipality", "NOT_A_MUNICIPALITY"],
        ["weekday", "7"],
        ["status", "NOT_A_STATUS"],
      ]),
    });
    expect(result.applicantTypeFilter).toBeUndefined();
    expect(result.reservationStatusFilter).toBeUndefined();
    expect(result.municipalityFilter).toBeUndefined();
    expect(result.weekDayFilter).toBeUndefined();
    // an unknown status falls back to the default instead of filtering nothing out
    expect(result.applicationStatusFilter).toEqual(VALID_ALLOCATION_APPLICATION_STATUSES);
  });

  it("reads the applicant type from the legacy applicant param", () => {
    const result = getFilterSearchParams({
      searchParams: toSearchParams([["applicant", ReserveeType.Company]]),
    });
    expect(result.applicantTypeFilter).toEqual([ReserveeType.Company]);
  });

  it("prefers the applicantType param over the legacy applicant param", () => {
    const result = getFilterSearchParams({
      searchParams: toSearchParams([
        ["applicant", ReserveeType.Company],
        ["applicantType", ReserveeType.Nonprofit],
      ]),
    });
    expect(result.applicantTypeFilter).toEqual([ReserveeType.Nonprofit]);
  });

  it("falls back to the units the user has permission to when no unit is selected", () => {
    const unitOptionList = [
      { label: "Unit 1", value: 1 },
      { label: "Unit 2", value: 2 },
    ];
    expect(getFilterSearchParams({ searchParams: toSearchParams([]), unitOptions: unitOptionList }).unitFilter).toEqual(
      [1, 2]
    );
    expect(
      getFilterSearchParams({ searchParams: toSearchParams([["unit", "2"]]), unitOptions: unitOptionList }).unitFilter
    ).toEqual([2]);
  });

  it("clips the person and surface area limits to integers", () => {
    const result = getFilterSearchParams({
      searchParams: toSearchParams([
        ["maxPersonsGte", "1.7"],
        ["surfaceAreaLte", "20.4"],
        ["minPrice", "10.5"],
      ]),
    });
    expect(result.maxPersonsGteFilter).toBe(1);
    expect(result.surfaceAreaLteFilter).toBe(20);
    // prices are not clipped
    expect(result.minPriceFilter).toBe(10.5);
  });

  it("reads the recurring and free of charge flags", () => {
    expect(getFilterSearchParams({ searchParams: toSearchParams([["recurring", "only"]]) }).recurringFilter).toBe(
      "only"
    );
    expect(getFilterSearchParams({ searchParams: toSearchParams([["recurring", "onlyNot"]]) }).recurringFilter).toBe(
      "onlyNot"
    );
    expect(
      getFilterSearchParams({ searchParams: toSearchParams([["recurring", "??"]]) }).recurringFilter
    ).toBeUndefined();
    expect(getFilterSearchParams({ searchParams: toSearchParams([["freeOfCharge", "true"]]) }).freeOfChargeFilter).toBe(
      true
    );
    expect(
      getFilterSearchParams({ searchParams: toSearchParams([["freeOfCharge", "false"]]) }).freeOfChargeFilter
    ).toBe(false);
  });
});
