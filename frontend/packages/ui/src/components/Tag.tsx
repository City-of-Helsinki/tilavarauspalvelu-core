import React from "react";
import styled from "styled-components";
import { SearchTag } from "../styled";
import { getStatusBackgroundColor, getStatusBorderColor } from "./StatusLabel";
import type { StatusLabelType } from "./StatusLabel";

type TagProps = Readonly<{
  ariaLabel?: string;
  type?: StatusLabelType;
  onClick?: () => void;
  children: string;
}>;

const ColoredTag = styled(SearchTag)<{ $type: StatusLabelType }>`
  & {
    --background-color: ${(props) => getStatusBackgroundColor(props.$type)};
    --tag-color: var(--color-black);
    border-width: 1px;
    border-style: solid;
    border-color: ${(props) => getStatusBorderColor(props.$type)};
    white-space: nowrap;
  }
`;

export function Tag({ ariaLabel, type = "neutral", children, onClick }: TagProps): React.ReactElement {
  return (
    <ColoredTag $type={type} aria-label={ariaLabel} onClick={onClick}>
      {children}
    </ColoredTag>
  );
}
