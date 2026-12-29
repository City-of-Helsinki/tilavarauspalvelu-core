import React from "react";
import { StatusLabel as HDSStatusLabel } from "hds-react";
import styled from "styled-components";
import type { StatusLabelType as HDSStatusLabelType } from "hds-react";

type StatusLabelProps = Readonly<{
  type: StatusLabelType;
  icon?: React.ReactElement;
  isSlim?: boolean;
  children: React.ReactNode;
  className?: string;
  style?: React.CSSProperties;
}>;

const ColoredLabel = styled(HDSStatusLabel)<{
  $type: StatusLabelType;
  $isSlim?: boolean;
}>`
  && {
    --status-label-background: ${(props) => getStatusBackgroundColor(props.$type)} !important;
    --status-label-color: var(--color-black);
    border-width: 1px;
    border-style: solid;
    border-color: ${(props) => getStatusBorderColor(props.$type)};
    white-space: nowrap;
    margin-block: ${(props) => (props.$isSlim ? "-6px" : "unset")};
  }
  svg {
    scale: 0.8;
  }
`;

/** The HDS StatusLabel with an extra "draft" type. slim uses negative block margins for tight layouts such as tables. */
export function StatusLabel({ type, icon, isSlim = false, children, ...rest }: StatusLabelProps): React.ReactElement {
  return (
    <ColoredLabel
      {...rest}
      type={type === "draft" ? "neutral" : type} // HDS has no "draft" type, so use "neutral".
      iconStart={icon}
      $type={type}
      $isSlim={isSlim}
    >
      {children}
    </ColoredLabel>
  );
}

export type StatusLabelType = HDSStatusLabelType | "draft";

export const getStatusBorderColor = ($type: StatusLabelType) => {
  switch ($type) {
    case "info":
      return "var(--color-coat-of-arms-medium-light)";
    case "alert":
      return "var(--color-engel-dark)";
    case "success":
      return "var(--color-tram-medium-light)";
    case "error":
      // No HDS colour fits. --color-metro is too dark.
      return "#FBA782";
    case "draft":
      return "var(--color-suomenlinna)";
    case "neutral":
      return "var(--color-silver-dark)";
  }
};

export const getStatusBackgroundColor = ($type: StatusLabelType) => {
  switch ($type) {
    case "info":
      return "var(--color-coat-of-arms-light)";
    case "alert":
      return "var(--color-engel-medium-light)";
    case "success":
      return "var(--color-tram-light)";
    case "error":
      return "var(--color-metro-medium-light)";
    case "draft":
      return "var(--color-suomenlinna-medium-light)";
    case "neutral":
      return "var(--color-silver)";
  }
};
