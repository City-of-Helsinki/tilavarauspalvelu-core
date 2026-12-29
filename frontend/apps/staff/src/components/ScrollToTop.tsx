import React, { useEffect, useState } from "react";
import { IconAngleUp } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import styled from "styled-components";
import { focusStyles } from "ui/src/styled";

const Button = styled.button`
  --min-size: 34px;
  & {
    --background-color-focus: var(--color-black);
    --color-focus: var(--color-white);
  }

  border: none;
  background-color: var(--color-black);
  color: var(--color-white);

  position: fixed;
  right: var(--spacing-l);
  bottom: var(--spacing-l);
  min-height: var(--min-size);
  min-width: var(--min-size);

  display: flex;
  align-items: center;
  justify-content: center;

  &:hover {
    background-color: var(--color-black-80);
  }
  ${focusStyles}
`;

const handleClick = () => {
  window.scroll({ top: 0, left: 0, behavior: "smooth" });
};

export function ScrollToTop(): React.ReactElement | null {
  const { t } = useTranslation();
  const [isVisible, setIsVisible] = useState(false);

  useEffect(() => {
    const POLL_INTERVAL = 300;
    const timer = setInterval(() => {
      const height = window.innerHeight;
      const currentPosition = window.scrollY;
      const yPosition = currentPosition + window.innerHeight;
      setIsVisible(yPosition > height + 100);
    }, POLL_INTERVAL);
    return () => clearInterval(timer);
  }, []);

  if (!isVisible) {
    return null;
  }
  return (
    <Button aria-label={t("common:scrollToTop")} onClick={handleClick}>
      <IconAngleUp />
    </Button>
  );
}
