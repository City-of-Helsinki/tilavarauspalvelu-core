import { Button, Stepper } from "hds-react";
import Link from "next/link";
import styled from "styled-components";
import { breakpoints, pixel as pixelBase } from "@ui/modules/const";
import { fontMedium, fontRegular } from "ui/src/styled";

export const pixel = pixelBase;

/// @deprecated
export const MediumButton = styled(Button)`
  font-size: var(--fontsize-body-m);
  ${fontMedium};
`;

/// @deprecated
export const BlackButton = styled(Button)`
  font-size: var(--fontsize-body-m);
  ${fontMedium};
`;

/// The submit button of a reservation. It grows to the width of the container.
export const SubmitButton = styled(Button)`
  flex-grow: 1;
`;

export const InlineStyledLink = styled(Link)`
  && {
    display: inline;
    color: var(--color-black);
    text-decoration: underline;
    ${fontRegular};
  }
`;

export const StyledStepper = styled(Stepper)`
  /* HDS gives the stepper content a fixed width. Make it wide enough for each label on one line. */
  & {
    --hds-step-width: 155px;
  }
  /* The HDS stepper breaks lines too early and adds white space. */
  p {
    white-space: nowrap;
    @media (max-width: ${breakpoints.m}) {
      white-space: unset;
    }
  }
`;
