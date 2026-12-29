import React from "react";
import { StepState } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import { useRouter } from "next/router";
import type { ReadonlyDeep } from "ui/src/modules/helpers";
import type { ApplicationFormFragment } from "@gql/gql-types";
import { isSent } from "@/modules/helpers";
import { getApplicationPath } from "@/modules/urls";
import { StyledStepper } from "@/styled/utils";
import { validateApplication } from "./form";

// Ordered list of steps by page slug
export const PAGES_WITH_STEPPER = ["page1", "page2", "page3", "page4"] as const;

function getStep(slug: (typeof PAGES_WITH_STEPPER)[number]) {
  const index = PAGES_WITH_STEPPER.indexOf(slug);
  if (index === -1) {
    return 0;
  }
  return index;
}

function calculateAvailableStep(
  application: ReadonlyDeep<ApplicationFormFragment>,
  offeredPriceOptionPkList: ReadonlyArray<number>,
  step: number
) {
  if (isSent(application?.status)) {
    return StepState.completed;
  }
  const validationResult = validateApplication(application, { offeredPriceOptionPkList });
  if (validationResult.valid) {
    // Last step depends only on the application being Sent (any saves will set it back to Draft)
    if (step === PAGES_WITH_STEPPER.length - 1) {
      return StepState.available;
    }
    return StepState.completed;
  }
  if (step === validationResult.page - 1) {
    return StepState.available;
  } else if (step < validationResult.page - 1) {
    return StepState.completed;
  }
  return StepState.disabled;
}

type ApplicationStepperProps = Readonly<{
  application: ReadonlyDeep<ApplicationFormFragment>;
  offeredPriceOptionPkList: ReadonlyArray<number>;
}>;
export function ApplicationStepper({
  application,
  offeredPriceOptionPkList,
}: ApplicationStepperProps): React.ReactElement {
  const { t, i18n } = useTranslation();
  const router = useRouter();

  const { pathname, push } = router;
  const stepList = PAGES_WITH_STEPPER.map((x, i) => ({
    label: t(`application:navigation.${x}`),
    state: calculateAvailableStep(application, offeredPriceOptionPkList, i),
  }));

  const handleStepClick = async (i: number) => {
    const targetPage = PAGES_WITH_STEPPER[i];
    if (targetPage == null) {
      return;
    }
    if (pathname.endsWith(targetPage)) {
      return;
    }

    await push(getApplicationPath(application?.pk, targetPage));
  };

  const selectedStep = getStep((pathname.split("/").pop() as (typeof PAGES_WITH_STEPPER)[number]) ?? "page1");

  return (
    <StyledStepper
      language={i18n.language}
      steps={stepList}
      selectedStep={selectedStep}
      onStepClick={(_, step) => handleStepClick(step)}
    />
  );
}
