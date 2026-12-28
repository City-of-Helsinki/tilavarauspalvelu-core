import React from "react";
import styled from "styled-components";
import { breakpoints } from "ui/src/modules/const";

const MobileWrapper = styled.div<{ $breakpoint: string }>`
  @media (min-width: ${({ $breakpoint }) => $breakpoint}) {
    display: none;
  }
`;

export function JustForMobile({
  children,
  customBreakpoint = breakpoints.m,
  style,
}: Readonly<{
  children: React.ReactNode;
  customBreakpoint?: string;
  style?: React.CSSProperties;
}>): React.ReactElement {
  return (
    <MobileWrapper $breakpoint={customBreakpoint} style={style}>
      {children}
    </MobileWrapper>
  );
}

const DesktopWrapper = styled.div<{ $breakpoint: string }>`
  @media (max-width: ${({ $breakpoint }) => $breakpoint}) {
    display: none;
  }
`;

export function JustForDesktop({
  children,
  customBreakpoint = breakpoints.m,
  style,
}: Readonly<{
  children: React.ReactNode;
  customBreakpoint?: string;
  style?: React.CSSProperties;
}>): React.ReactElement {
  return (
    <DesktopWrapper $breakpoint={customBreakpoint} style={style}>
      {children}
    </DesktopWrapper>
  );
}
