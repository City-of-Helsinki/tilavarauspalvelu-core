import React from "react";
import { render, screen } from "@testing-library/react";
import { describe, expect, test } from "vitest";
import { FeatureFlagName } from "../../gql/gql-types";
import { FeatureFlagProvider, useFeatureFlag } from "./FeatureFlagProvider";

function ExampleFeature(): React.ReactElement {
  const isExampleFlagActive = useFeatureFlag(FeatureFlagName.ExampleFlag);
  return <p>{isExampleFlagActive ? "on" : "off"}</p>;
}

describe("useFeatureFlag", () => {
  test("is on when the flag is in the active list", () => {
    render(
      <FeatureFlagProvider activeFeatureFlagList={[FeatureFlagName.ExampleFlag]}>
        <ExampleFeature />
      </FeatureFlagProvider>
    );
    expect(screen.getByText("on")).toBeInTheDocument();
  });

  test("is off when the flag is not in the active list", () => {
    render(
      <FeatureFlagProvider activeFeatureFlagList={[]}>
        <ExampleFeature />
      </FeatureFlagProvider>
    );
    expect(screen.getByText("off")).toBeInTheDocument();
  });

  test("is off without a provider", () => {
    render(<ExampleFeature />);
    expect(screen.getByText("off")).toBeInTheDocument();
  });
});
