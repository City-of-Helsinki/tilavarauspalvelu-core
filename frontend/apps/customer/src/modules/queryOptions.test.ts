import { describe, test, expect, vi } from "vitest";
import type { ApolloClient } from "@apollo/client";
import type { OptionsQuery } from "@gql/gql-types";
import { queryOptions } from "./queryOptions";

function createMockApolloClient(data: OptionsQuery): ApolloClient<unknown> {
  return {
    query: vi.fn().mockResolvedValue({ data }),
  } as unknown as ApolloClient<unknown>;
}

function createOptionsData(overrides: Partial<OptionsQuery> = {}): OptionsQuery {
  return {
    reservationUnitTypesAll: [],
    intendedUsesAll: [],
    reservationPurposesAll: [
      { id: "p-2", pk: 2, nameFi: "Kokous", nameEn: "Meeting", nameSv: "Möte" },
      { id: "p-1", pk: 1, nameFi: "Liikunta", nameEn: "Sports", nameSv: "Sport" },
    ],
    ageGroupsAll: [
      { id: "a-1", pk: 1, minimum: 18, maximum: 30 },
      { id: "a-2", pk: 2, minimum: 1, maximum: 17 },
    ],
    equipmentsAll: [],
    unitsAll: [],
    ...overrides,
  };
}

describe("queryOptions", () => {
  test("maps reservation purposes to translated label/value options", async () => {
    const client = createMockApolloClient(createOptionsData());
    const result = await queryOptions(client, "fi");

    expect(result.purpose).toEqual([
      { label: "Kokous", value: 2 },
      { label: "Liikunta", value: 1 },
    ]);
  });

  test("maps and sorts age groups", async () => {
    const client = createMockApolloClient(createOptionsData());
    const result = await queryOptions(client, "fi");

    expect(result.ageGroup).toEqual([
      { label: "1 - 17", value: 2 },
      { label: "18 - 30", value: 1 },
    ]);
  });

  test("handles missing ageGroups without throwing", async () => {
    const client = createMockApolloClient(createOptionsData({ ageGroupsAll: [] }));
    const result = await queryOptions(client, "fi");

    expect(result.ageGroup).toEqual([]);
  });

  test("falls back to 0 for missing purpose/ageGroup pks", async () => {
    const client = createMockApolloClient(
      createOptionsData({
        reservationPurposesAll: [{ id: "p-1", pk: null, nameFi: "Foo", nameEn: "Foo", nameSv: "Foo" }],
      })
    );
    const result = await queryOptions(client, "fi");

    expect(result.purpose).toEqual([{ label: "Foo", value: 0 }]);
  });

  test("keeps the current archived values of the reservation as options", async () => {
    const client = createMockApolloClient(createOptionsData());
    const result = await queryOptions(client, "fi", {
      purpose: { id: "p-3", pk: 3, nameFi: "Arkistoitu", nameEn: "Archived", nameSv: "Arkiverad" },
      ageGroup: { id: "a-3", pk: 3, minimum: 31, maximum: 64 },
    });

    expect(result.purpose).toEqual([
      { label: "Kokous", value: 2 },
      { label: "Liikunta", value: 1 },
      { label: "Arkistoitu", value: 3 },
    ]);
    expect(result.ageGroup).toEqual([
      { label: "1 - 17", value: 2 },
      { label: "18 - 30", value: 1 },
      { label: "31 - 64", value: 3 },
    ]);
  });

  test("does not repeat a current value that is already an option", async () => {
    const client = createMockApolloClient(createOptionsData());
    const result = await queryOptions(client, "fi", {
      purpose: { id: "p-1", pk: 1, nameFi: "Liikunta", nameEn: "Sports", nameSv: "Sport" },
    });

    expect(result.purpose).toEqual([
      { label: "Kokous", value: 2 },
      { label: "Liikunta", value: 1 },
    ]);
  });
});
