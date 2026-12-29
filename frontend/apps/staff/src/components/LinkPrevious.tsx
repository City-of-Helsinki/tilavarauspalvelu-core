import React from "react";
import { IconAngleLeft, IconSize } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import { useRouter } from "next/router";
import styled from "styled-components";
import { focusStyles, removeButtonStyles } from "ui/src/styled";

const StyledLink = styled.button`
  ${removeButtonStyles}
  display: inline-flex;
  font-size: var(--fontsize-body-m);
  color: var(--color-black-90);
  padding-right: var(--spacing-s);
  text-decoration: none;
  user-select: none;
  gap: var(--spacing-2-xs);
  align-content: center;
  align-items: center;

  ${focusStyles}
  &:hover {
    text-decoration: underline;
    cursor: pointer;
  }
`;

type LinkPrevProps = Readonly<{
  route?: string;
  style?: React.CSSProperties;
  className?: string;
}>;

function LinkPreviousInner({ route, style, className }: LinkPrevProps): React.ReactElement {
  const { t } = useTranslation();
  const router = useRouter();
  const handleClick: () => Promise<void> = async () => {
    if (route) {
      await router.replace(route);
    } else {
      router.back();
    }
  };

  return (
    <StyledLink onClick={handleClick} style={style} className={className} data-testid="link__previous">
      <IconAngleLeft size={IconSize.Small} />
      {t("common:prev")}
    </StyledLink>
  );
}

const PreviousLinkWrapper = styled.div`
  padding: var(--spacing-s) 0 0;
`;

export function LinkPrevious(props: LinkPrevProps): React.ReactElement {
  return (
    <PreviousLinkWrapper>
      <LinkPreviousInner {...props} />
    </PreviousLinkWrapper>
  );
}
