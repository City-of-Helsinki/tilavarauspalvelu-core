import React from "react";
import type { ReactNode } from "react";
import { IconLinkExternal } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import Link from "next/link";
import styled from "styled-components";
import type { IconSize } from "hds-react";
import { HiddenText } from "ui/src/components/CalendarGrid/styles";
import { fontMedium } from "ui/src/styled";

type ExternalLinkProps = Readonly<{
  href: string;
  children: ReactNode;
  size?: IconSize;
  isBold?: boolean;
  className?: string;
}>;

const StyledLink = styled(Link)<{ $isBold?: boolean }>`
  display: inline-flex;
  align-items: center;
  gap: var(--spacing-2-xs);

  ${({ $isBold }) => ($isBold ? fontMedium : "")}

  text-decoration: none;
  &:hover {
    text-decoration: underline;
  }
`;

/** A link that opens in a new tab. The icon shows it, and a hidden text says it to a screen reader. */
export function ExternalLink({
  children,
  href,
  size,
  isBold = false,
  className,
}: ExternalLinkProps): React.ReactElement | null {
  const { t } = useTranslation();

  return (
    <StyledLink href={href} target="_blank" rel="noopener noreferrer" $isBold={isBold} className={className}>
      <span>
        {children}
        <HiddenText> ({t("common:opensInNewTab")})</HiddenText>
      </span>
      <IconLinkExternal size={size} aria-hidden />
    </StyledLink>
  );
}
