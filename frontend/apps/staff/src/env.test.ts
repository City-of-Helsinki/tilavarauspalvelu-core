// oxlint-disable vitest/valid-title
import { afterEach, describe, expect, it, vi } from "vitest";
import { createRuntimePublicEnvTests } from "../../../test-utils/runtime-public-env-tests";

const runtimeEnvTestList = createRuntimePublicEnvTests({ expect, vi }, async () => {
  return (await import("./env.mjs")).env;
});

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
  vi.resetModules();
});

describe("runtime public environment", () => {
  it(runtimeEnvTestList[0].name, runtimeEnvTestList[0].run);
  it(runtimeEnvTestList[1].name, runtimeEnvTestList[1].run);
  it(runtimeEnvTestList[2].name, runtimeEnvTestList[2].run);
});
