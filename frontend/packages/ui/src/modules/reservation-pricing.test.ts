import { describe, test, expect } from "vitest";
import { getReservationPrice } from "./reservation-pricing";

describe("getReservationPrice", () => {
  // The expected prices have a non-breaking space before the €.
  test("with no price", () => {
    expect(getReservationPrice("0", "Maksuton", { trailingZeros: false })).toBe("Maksuton");
  });

  test("with a price", () => {
    expect(getReservationPrice("10", "Maksuton", { trailingZeros: false })).toBe("10 €");
  });

  test("with a price and a decimal", () => {
    expect(getReservationPrice("10.2", "Maksuton", { trailingZeros: false })).toBe("10,2 €");
  });

  test("with a price and a decimal and a forced leading one", () => {
    expect(getReservationPrice("10.2", "Maksuton", { trailingZeros: true })).toBe("10,20 €");
  });

  test("with a price and decimals", () => {
    expect(getReservationPrice("10.23", "Maksuton", { trailingZeros: false })).toBe("10,23 €");
  });

  test("with a price and forced decimals", () => {
    expect(getReservationPrice("10", "Maksuton", { trailingZeros: true })).toBe("10,00 €");
  });
});
