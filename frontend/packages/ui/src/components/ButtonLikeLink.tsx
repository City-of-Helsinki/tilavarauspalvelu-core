import type { CSSProperties } from "react";
import Link from "next/link";
import styled, { css } from "styled-components";
import { fontMedium, ButtonCss } from "../styled";
import type { ButtonStyleProps } from "../styled";

type ButtonLikeLinkProps = Readonly<{
  href: string;
  children: React.ReactNode;
  target?: "_blank" | "_self";
  rel?: "noopener noreferrer";
  className?: string;
  title?: string;
  fontSize?: "small" | "normal" | undefined;
  style?: CSSProperties;
  role?: string;
  disabled?: boolean;
  isExternal?: boolean;
  variant?: "primary" | "secondary" | "inverted";
  size?: "normal" | "large";
  width?: "full" | "auto";
  dataTestId?: string;
}>;

const buttonStyleList = css`
  ${ButtonCss}
  ${fontMedium}
  gap: var(--spacing-s);
  white-space: nowrap;
`;

export const NextLink = styled(Link)<ButtonStyleProps>`
  ${buttonStyleList}
`;

export const AnchorLink = styled.a<ButtonStyleProps>`
  ${buttonStyleList}
`;

export const ButtonLikeLink = ({
  disabled,
  href,
  isExternal,
  variant,
  size,
  fontSize,
  width,
  ...rest
}: ButtonLikeLinkProps) => {
  const realHref = disabled || href == null || href === "" ? undefined : href;
  if (!realHref || !!isExternal) {
    return (
      <AnchorLink
        {...rest}
        href={realHref}
        disabled={realHref == null}
        // An anchor without href has no role, so name it a disabled link for screen readers.
        role={realHref == null ? "link" : undefined}
        aria-disabled={realHref == null ? true : undefined}
        $variant={variant}
        $size={size}
        $fontSize={fontSize}
        $width={width}
      />
    );
  }
  return <NextLink {...rest} href={href} $variant={variant} $size={size} $fontSize={fontSize} $width={width} />;
};
