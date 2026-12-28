import React from "react";
import type { RefObject } from "react";
import { useTranslation } from "next-i18next/pages";
import styled from "styled-components";

type SubventionSuffixProps = Readonly<{
  setIsDialogOpen: (value: boolean) => void;
  ref?: RefObject<HTMLAnchorElement>;
}>;

const StyledSubventionButton = styled.button`
  display: inline;
  background-color: unset;
  border: unset;
  padding: unset;

  text-decoration: underline;
  color: var(--color-black);
  word-break: keep-all;
  cursor: pointer;
`;

export function SubventionSuffix({ setIsDialogOpen }: SubventionSuffixProps): React.ReactElement {
  const { t } = useTranslation();

  return (
    <StyledSubventionButton
      onClick={(e) => {
        e.preventDefault();
        setIsDialogOpen(true);
      }}
    >
      {t("reservationCalendar:subventionAvailable")}
    </StyledSubventionButton>
  );
}
