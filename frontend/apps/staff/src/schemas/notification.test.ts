import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { BannerNotificationLevel, BannerNotificationTarget } from "@gql/gql-types";
import { NotificationFormSchema } from "./notification";

type DateFields = {
  isDraft?: boolean;
  activeFrom?: string;
  activeFromTime?: string;
  activeUntil?: string;
  activeUntilTime?: string;
};

function createNotification(fields: DateFields = {}) {
  return {
    name: "Huoltokatko",
    inFuture: false,
    isDraft: fields.isDraft ?? false,
    activeFrom: fields.activeFrom ?? "1.6.2026",
    activeFromTime: fields.activeFromTime ?? "08:00",
    activeUntil: fields.activeUntil ?? "2.6.2026",
    activeUntilTime: fields.activeUntilTime ?? "16:00",
    messageFi: "<p>Palvelu on poissa käytöstä</p>",
    messageEn: "",
    messageSv: "",
    targetGroup: BannerNotificationTarget.All,
    level: BannerNotificationLevel.Normal,
    pk: 0,
  };
}

function erroredFields(fields: DateFields): string[] {
  const result = NotificationFormSchema.safeParse(createNotification(fields));
  return [...new Set((result.error?.issues ?? []).map((i) => i.path.join(".")))].sort();
}

const EMPTY_PERIOD = { activeFrom: "", activeFromTime: "", activeUntil: "", activeUntilTime: "" };

describe("NotificationFormSchema dates", () => {
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date(2026, 4, 1, 12, 0));
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  test("accepts a published notification with a full period", () => {
    expect(erroredFields({})).toEqual([]);
  });

  test("requires both dates on a published notification", () => {
    expect(erroredFields(EMPTY_PERIOD)).toEqual(["activeFrom", "activeFromTime", "activeUntil", "activeUntilTime"]);
  });

  test("refuses a past end date on a published notification", () => {
    expect(erroredFields({ activeFrom: "1.4.2026", activeUntil: "2.4.2026" })).toEqual(["activeUntil"]);
  });

  test("accepts a draft without dates", () => {
    expect(erroredFields({ isDraft: true, ...EMPTY_PERIOD })).toEqual([]);
  });

  test("accepts a past end date on a draft", () => {
    expect(erroredFields({ isDraft: true, activeFrom: "1.4.2026", activeUntil: "2.4.2026" })).toEqual([]);
  });

  test("refuses a draft date without its time", () => {
    expect(erroredFields({ isDraft: true, activeFromTime: "", activeUntilTime: "" })).toEqual([
      "activeFromTime",
      "activeUntilTime",
    ]);
  });

  test("accepts a draft time without its date", () => {
    expect(erroredFields({ isDraft: true, activeUntil: "" })).toEqual([]);
  });
});
