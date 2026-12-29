import { render } from "@testing-library/react";
import { vi, expect, test, describe } from "vitest";
import { ApplicationStatusChoice } from "@gql/gql-types";
import { applicationFilledUpTo, createMockApplication } from "@test/application.mocks";
import { PAGES_WITH_STEPPER, ApplicationStepper } from "./ApplicationStepper";

const { useRouter } = vi.hoisted(() => {
  const mockedRouterReplace = vi.fn();
  const query = {
    id: "1",
  };
  return {
    useRouter: () => ({
      replace: mockedRouterReplace,
      query,
      asPath: "/applications/1/page1",
      pathname: "/applications/[id]/[page]",
    }),
    mockedRouterReplace,
  };
});

vi.mock("next/router", () => ({
  useRouter,
}));

function checkStepperStep(
  view: ReturnType<typeof render>,
  label: string,
  { isDisabled, isCompleted }: Readonly<{ isDisabled: boolean; isCompleted?: boolean }>
) {
  const button = view.getByRole("button", {
    name: new RegExp(`application:navigation.${label}.+${isCompleted ? "Valmis\\.$" : ""}`),
  });
  expect(button).toBeInTheDocument();
  if (isDisabled) {
    expect(button).toBeDisabled();
  } else {
    expect(button).not.toBeDisabled();
  }
}

describe("Stepper when starting application", () => {
  test.for(PAGES_WITH_STEPPER.map((x) => ({ label: x, isDisabled: x !== "page1" })))(
    "stepper step $label should render and be disabled = $isDisabled",
    ({ label, isDisabled }) => {
      const application = createMockApplication();
      const view = render(<ApplicationStepper application={application} offeredPriceOptionPkList={[]} />);
      checkStepperStep(view, label, { isDisabled });
    }
  );
});

describe("Stepper when page 1 is valid", () => {
  test.for(
    PAGES_WITH_STEPPER.map((x) => ({
      label: x,
      isDisabled: x !== "page1" && x !== "page2",
    }))
  )("stepper step $label should render and be disabled = $isDisabled", ({ label, isDisabled }) => {
    const application = applicationFilledUpTo({ page: "page1" });
    const view = render(<ApplicationStepper application={application} offeredPriceOptionPkList={[]} />);
    checkStepperStep(view, label, { isDisabled });
  });
});

describe("Stepper when page 2 is valid", () => {
  test.for(
    PAGES_WITH_STEPPER.map((x) => ({
      label: x,
      isDisabled: x === "page4",
    }))
  )("stepper step $label should render and be disabled = $isDisabled", ({ label, isDisabled }) => {
    const application = applicationFilledUpTo({ page: "page2" });
    const view = render(<ApplicationStepper application={application} offeredPriceOptionPkList={[]} />);
    checkStepperStep(view, label, { isDisabled });
  });
});

describe("Stepper when page 3 is valid", () => {
  test.for(PAGES_WITH_STEPPER.map((x) => ({ label: x, isDisabled: false })))(
    "stepper step $label should render and be disabled = $isDisabled",
    ({ label, isDisabled }) => {
      const application = applicationFilledUpTo({ page: "page3" });
      const view = render(<ApplicationStepper application={application} offeredPriceOptionPkList={[]} />);
      checkStepperStep(view, label, { isDisabled });
    }
  );
});

describe("Stepper when application has been sent", () => {
  test.for(PAGES_WITH_STEPPER.map((x) => ({ label: x, isDisabled: false })))(
    "stepper step $label should render and be disabled = $isDisabled",
    ({ label, isDisabled }) => {
      const application = applicationFilledUpTo({ page: "page3", status: ApplicationStatusChoice.Received });
      const view = render(<ApplicationStepper application={application} offeredPriceOptionPkList={[]} />);
      checkStepperStep(view, label, { isDisabled, isCompleted: true });
    }
  );
});
