import { describe, expect, test } from "vitest";
import { SpaceUpdateSchema } from "./SpaceForm";

function createValidSpace(overrides: { surfaceArea?: number; maxPersons?: number } = {}) {
  return {
    nameFi: "Tila",
    nameSv: "",
    nameEn: "",
    unit: 1,
    parent: null,
    surfaceArea: overrides.surfaceArea ?? 20,
    maxPersons: overrides.maxPersons ?? 10,
  };
}

function messagesFor(result: ReturnType<typeof SpaceUpdateSchema.safeParse>, field: string): string[] {
  return (result.error?.issues ?? []).filter((i) => i.path.join(".") === field).map((i) => i.message);
}

describe("SpaceUpdateSchema", () => {
  test("accepts whole numbers", () => {
    expect(SpaceUpdateSchema.safeParse(createValidSpace()).success).toBe(true);
  });

  test("refuses a decimal surface area and number of persons", () => {
    const result = SpaceUpdateSchema.safeParse(createValidSpace({ surfaceArea: 2.5, maxPersons: 2.5 }));
    expect(messagesFor(result, "surfaceArea")).toEqual(["integer"]);
    expect(messagesFor(result, "maxPersons")).toEqual(["integer"]);
  });

  test("refuses zero with an error that the staff locale translates", () => {
    const result = SpaceUpdateSchema.safeParse(createValidSpace({ surfaceArea: 0, maxPersons: 0 }));
    expect(messagesFor(result, "surfaceArea")).toEqual(["Number must be greater than or equal to 1"]);
    expect(messagesFor(result, "maxPersons")).toEqual(["Number must be greater than or equal to 1"]);
  });
});
