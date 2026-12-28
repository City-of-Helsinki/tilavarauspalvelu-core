import React from "react";
import { Dialog } from "hds-react";
import styled from "styled-components";
import { fixedDialogCss } from "ui/src/styled/fixedDialog";
import type { FixedDialogProps } from "ui/src/styled/fixedDialog";

/// Works around the export issues of Dialog in the monorepo. The admin UI has a copy.
export const FixedDialog = styled(Dialog)<FixedDialogProps>`
  ${fixedDialogCss}
`;
