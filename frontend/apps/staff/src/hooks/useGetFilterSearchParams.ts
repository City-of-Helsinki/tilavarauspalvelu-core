import { useSearchParams } from "next/navigation";
import type { ReadonlyURLSearchParams } from "next/navigation";
import type { DayT } from "ui/src/modules/const";
import {
  transformAccessCodeState,
  transformApplicationSectionStatus,
  transformApplicationStatus,
  transformMunicipality,
  transformPaymentStatus,
  transformReservationState,
  transformReservationType,
  transformReservationUnitState,
  transformReserveeType,
  transformWeekday,
} from "ui/src/modules/conversion";
import { filterEmptyArray, filterNonNullable, mapParamToInteger, toInteger, toNumber } from "ui/src/modules/helpers";
import { Priority } from "@gql/gql-types";
import type { ApplicationStatusChoice } from "@gql/gql-types";
import { VALID_ALLOCATION_APPLICATION_STATUSES } from "@/modules/const";

export function getFilterSearchParams({
  searchParams,
  unitOptions = [],
}: {
  searchParams: ReadonlyURLSearchParams;
  unitOptions?: Array<{ label: string; value: number }>;
}) {
  // If unitParam is empty, use all units the user has permission to as the filter
  // This is required on some endpoints, in case the user is missing permissions for some units
  const unitParam = mapParamToInteger(searchParams.getAll("unit"), 1);
  const unitFilter = unitParam.length > 0 ? unitParam : unitOptions.map((u) => u.value);

  const applicantTypeParam =
    searchParams.getAll("applicantType").length > 0
      ? searchParams.getAll("applicantType")
      : searchParams.getAll("applicant");
  const applicantTypeFilter = filterEmptyArray(
    filterNonNullable(applicantTypeParam.map((reserveeType) => transformReserveeType(reserveeType)))
  );

  const priorityFilter = filterEmptyArray(transformPriorityFilter(searchParams.getAll("priority")));
  const orderFilter = filterEmptyArray(mapParamToInteger(searchParams.getAll("order")));
  const ageGroupFilter = filterEmptyArray(mapParamToInteger(searchParams.getAll("ageGroup"), 1));
  const purposeFilter = filterEmptyArray(mapParamToInteger(searchParams.getAll("purpose"), 1));
  return {
    textFilter: searchParams.get("search") ?? undefined,
    unitFilter: filterEmptyArray(unitFilter),
    unitGroupFilter: filterEmptyArray(mapParamToInteger(searchParams.getAll("unitGroup"), 1)),
    reservationUnitFilter: filterEmptyArray(mapParamToInteger(searchParams.getAll("reservationUnit"), 1)),
    reservationUnitTypeFilter: filterEmptyArray(mapParamToInteger(searchParams.getAll("reservationUnitType"), 1)),
    applicationStatusFilter: filterEmptyArray(transformApplicationStatusList(searchParams.getAll("status"))),
    reservationStatusFilter: filterEmptyArray(
      filterNonNullable(searchParams.getAll("state").map((state) => transformReservationState(state)))
    ),
    sectionStatusFilter: filterEmptyArray(
      filterNonNullable(searchParams.getAll("sectionStatus").map((status) => transformApplicationSectionStatus(status)))
    ),
    applicantTypeFilter,
    accessCodeStateFilter: filterEmptyArray(
      filterNonNullable(searchParams.getAll("accessCodeState").map((state) => transformAccessCodeState(state)))
    ),
    reservationTypeFilter: filterEmptyArray(
      filterNonNullable(searchParams.getAll("reservationType").map((type) => transformReservationType(type)))
    ),
    orderStatusFilter: filterEmptyArray(
      filterNonNullable(searchParams.getAll("orderStatus").map((status) => transformPaymentStatus(status)))
    ),
    reservationUnitStateFilter: filterEmptyArray(
      filterNonNullable(
        searchParams.getAll("reservationUnitState").map((state) => transformReservationUnitState(state))
      )
    ),
    recurringFilter: convertRecurringParam(searchParams.get("recurring")),
    priorityFilter,
    orderFilter,
    ageGroupFilter,
    municipalityFilter: filterEmptyArray(
      filterNonNullable(searchParams.getAll("municipality").map((municipality) => transformMunicipality(municipality)))
    ),
    purposeFilter,
    // backend error if these are floats
    // could show validation errors for these but since it's not that important just clip the values to integers
    maxPersonsGteFilter: toInteger(searchParams.get("maxPersonsGte")) ?? undefined,
    maxPersonsLteFilter: toInteger(searchParams.get("maxPersonsLte")) ?? undefined,
    surfaceAreaGteFilter: toInteger(searchParams.get("surfaceAreaGte")) ?? undefined,
    surfaceAreaLteFilter: toInteger(searchParams.get("surfaceAreaLte")) ?? undefined,
    dateGteFilter: searchParams.get("dateGte") ?? undefined,
    dateLteFilter: searchParams.get("dateLte") ?? undefined,
    minPriceFilter: toNumber(searchParams.get("minPrice")) ?? undefined,
    maxPriceFilter: toNumber(searchParams.get("maxPrice")) ?? undefined,
    createdAtGteFilter: searchParams.get("createdAtGte") ?? undefined,
    createdAtLteFilter: searchParams.get("createdAtLte") ?? undefined,
    freeOfChargeFilter: searchParams.get("freeOfCharge") ? searchParams.get("freeOfCharge") === "true" : undefined,
    weekDayFilter: filterEmptyArray(
      mapParamToInteger(searchParams.getAll("weekday"))
        .filter((n): n is DayT => n >= 0 && n <= 6)
        .map((weekday) => transformWeekday(weekday))
    ),
  };
}

function convertRecurringParam(recurring: string | null): "only" | "onlyNot" | undefined {
  if (recurring === "only") {
    return "only";
  } else if (recurring === "onlyNot") {
    return "onlyNot";
  }
  return undefined;
}

function transformPriorityFilter(values: string[]): Priority[] {
  const result: Priority[] = [];
  for (const x of values) {
    if (x === Priority.Primary) {
      result.push(Priority.Primary);
    } else if (x === Priority.Secondary) {
      result.push(Priority.Secondary);
    }
  }
  return result;
}

export function useGetFilterSearchParams({
  unitOptions = [],
}: Readonly<{ unitOptions?: Array<{ label: string; value: number }> }> = {}) {
  // Process search params from the URL to get filter values used in the application review data loaders
  const searchParams = useSearchParams();

  return getFilterSearchParams({ searchParams, unitOptions });
}

function transformApplicationStatusList(filters: string[]): ApplicationStatusChoice[] {
  const vals = filterNonNullable(filters.map((status) => transformApplicationStatus(status)));
  if (vals.length === 0) {
    return VALID_ALLOCATION_APPLICATION_STATUSES;
  }
  return vals;
}
