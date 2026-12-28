import React from "react";
import { Dialog } from "hds-react";
import styled from "styled-components";
import { fixedDialogCss } from "ui/src/styled/fixedDialog";
import type { FixedDialogProps } from "ui/src/styled/fixedDialog";

/// Styled in each app because of Dialog export issues in the monorepo. The customer UI has a copy.
export const FixedDialog = styled(Dialog)<FixedDialogProps>`
  ${fixedDialogCss}
`;
