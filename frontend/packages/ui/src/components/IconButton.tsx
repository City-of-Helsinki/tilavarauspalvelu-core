import React from "react";
import type { HTMLAttributes } from "react";
import Link from "next/link";
import styled, { css } from "styled-components";
import { anchorStyles, focusStyles, fontMedium, visitedStyles, Flex } from "../styled";

type IconButtonProps = Readonly<
  HTMLAttributes<HTMLElement> & {
    label: string;
    // Use null for no icon.
    icon: React.ReactNode;
    // Without an href, it renders a button.
    href?: string | null;
    // Defaults to true for an href that starts with "http".
    shouldOpenInNewTab?: boolean;
    onClick?: (e?: React.MouseEvent<HTMLElement>) => void;
    disabled?: boolean;
  }
>;

const linkStyleList = css`
  --color-link: var(--color-black);
  color: var(--color-link);
  text-decoration: none;
  &:hover {
    text-decoration: none;
  }
`;

// Allow disabling the visited color so internal links look like buttons without borders
const StyledLink = styled(Link)<{ $areVisitedStylesDisabled?: boolean }>`
  ${({ $areVisitedStylesDisabled }) => $areVisitedStylesDisabled && "--link-visited-color: var(--color-link)"};
  ${linkStyleList}
  ${focusStyles}
  ${anchorStyles}
  ${visitedStyles}

  /* required for the focus outline to work */
  display: inline-flex;
`;

const StyledLinkButton = styled.button`
  background: none;
  border: none;
  /* stylelint-disable-next-line property-no-vendor-prefix -- iOS problems */
  -webkit-appearance: none;
  padding: 0;
  ${linkStyleList}
  ${focusStyles}
  ${fontMedium}

  /* The user agent font size of a button is very small */
  font-size: var(--fontsize-body-m);

  cursor: pointer;
  &:disabled {
    color: var(--color-black-50);
    & * :hover {
      cursor: not-allowed;
      border-color: transparent;
    }
  }
`;

const Anchor = styled.a`
  width: fit-content;
  display: inline-flex;
  ${focusStyles}
  ${anchorStyles}
  ${visitedStyles}
`;

const Container = styled(Flex).attrs({
  $gap: "xs",
  $direction: "row",
  $alignItems: "center",
})<{ $disabled?: boolean }>`
  border-bottom: 1px solid transparent;
  ${({ $disabled }) => $disabled && "pointer-events: none;"}
  &:hover {
    ${({ $disabled }) => !$disabled && "border-color: var(--color-black-30);"}
  }
  &:active {
    border-width: 2px;
    border-color: var(--color-black);
  }
`;

const Label = styled.span`
  ${fontMedium}
`;

const LinkElement = ({
  label,
  icon,
  disabled,
}: Readonly<{ label: string; icon: React.ReactNode; disabled?: boolean }>) => (
  <Container $disabled={disabled}>
    <Label>{label}</Label>
    {icon}
  </Container>
);

type LinkWrapperProps = Readonly<
  HTMLAttributes<HTMLElement> & {
    label: string;
    icon: React.ReactNode;
    href: string;
    target?: string;
    rel?: string;
  }
>;

function LinkWrapper({ label, icon, href, ...rest }: LinkWrapperProps) {
  const isExternal = href.startsWith("http");

  // next/link doesn't work with empty hrefs
  if (href === "") {
    return (
      <Anchor {...rest}>
        <LinkElement label={label} icon={icon} disabled />
      </Anchor>
    );
  }
  if (isExternal) {
    return (
      <Anchor {...rest} href={href}>
        <LinkElement label={label} icon={icon} />
      </Anchor>
    );
  }
  return (
    <StyledLink {...rest} href={href} $areVisitedStylesDisabled>
      <LinkElement label={label} icon={icon} />
    </StyledLink>
  );
}

function IconButtonImpl({
  icon,
  label,
  href,
  shouldOpenInNewTab = !!href && href.startsWith("http"),
  ...rest
}: IconButtonProps): React.ReactElement {
  if (href == null || href === "") {
    return (
      <StyledLinkButton type="button" {...rest}>
        <LinkElement label={label} icon={icon} />
      </StyledLinkButton>
    );
  }

  return (
    <LinkWrapper
      target={shouldOpenInNewTab ? "_blank" : undefined}
      rel={shouldOpenInNewTab ? "noopener noreferrer" : undefined}
      {...rest}
      href={href}
      label={label}
      icon={icon}
    />
  );
}

/** A label with an icon on its right. It renders a next Link, an <a> for an external href, or a button without an href. */
export function IconButton(props: IconButtonProps): React.ReactElement {
  return (
    // A block wrapper, so that clicks outside the content do not reach the inner element.
    <div>
      <IconButtonImpl {...props} />
    </div>
  );
}
