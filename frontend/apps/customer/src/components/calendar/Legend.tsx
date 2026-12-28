import React from "react";
import { useTranslation } from "next-i18next/pages";
import styled, { css } from "styled-components";
import type { RuleSet } from "styled-components";
import { unavailableBackgroundSVG } from "@ui/components/calendar/utils";
import { Flex, truncatedText } from "ui/src/styled";

type LegendItemT = {
  title: string;
  color?: string;
  border?: string;
  css?: RuleSet<object>;
};

type LegendProps = Readonly<{
  items?: LegendItemT[];
}>;

const Wrapper = styled(Flex).attrs({
  $wrap: "wrap",
  $justifyContent: "space-between",
  $direction: "row",
})`
  margin-top: var(--spacing-m);
  margin-bottom: var(--spacing-l);
  width: 100%;
  gap: var(--spacing-s) var(--spacing-xs);
`;

const LegendItem = styled.div<{
  $color?: string;
  $border?: string;
  $inlineCss?: RuleSet<object>;
}>`
  &:before {
    content: "";
    display: block;
    background-color: ${({ $color }) => $color};
    ${({ $border }) => ($border ? `border: 2px solid ${$border}` : "border: 1px solid var(--color-black-20)")};
    width: 30px;
    height: 40px;
    position: relative;
    box-sizing: border-box;
    ${({ $inlineCss }) => $inlineCss}
  }

  display: flex;
  place-content: flex-start;
  gap: var(--spacing-3-xs);
  position: relative;
  /* the time indicator ball on the left side of the line */
  &:last-child:after {
    content: "";
    display: block;
    background-color: var(--color-bus-dark);
    width: var(--tilavaraus-calendar-time-indicator-size);
    height: var(--tilavaraus-calendar-time-indicator-size);
    border-radius: 50%;
    position: absolute;
    left: 0;
    top: 18px;
  }
`;

const LegendTitle = styled.div`
  display: block;
  font-size: var(--fontsize-body-s);
  align-self: center;
  ${truncatedText}
`;

const defaultItemList: LegendItemT[] = [
  {
    title: "initial",
    color: "var(--tilavaraus-event-initial-color)",
    border: "var(--tilavaraus-event-initial-border)",
    css: css`
      border-style: dashed;
    `,
  },
  {
    title: "busy",
    color: "var(--tilavaraus-event-reservation-color)",
    border: "var(--tilavaraus-event-reservation-border)",
  },
  {
    title: "unavailable",
    color: "var(--color-black-10)",
    border: "var(--color-black-20)",
    css: css`
      background-image: ${unavailableBackgroundSVG};
      background-size: auto var(--tilavaraus-calendar-unavailable-stripe-size);
    `,
  },
  {
    title: "free",
    color: "var(--color-white)",
  },
  {
    title: "timeIndicator",
    border: "transparent",
    css: css`
      border-top: 2px solid var(--color-bus-dark);
      top: 20px;
    `,
  },
] as const;

export function Legend({ items: itemList = defaultItemList }: LegendProps): React.ReactElement {
  const { t } = useTranslation();

  return (
    <Wrapper aria-hidden>
      {itemList.map(({ title, color, border, css: inlineCss }) => (
        <LegendItem key={title} $color={color} $border={border} $inlineCss={inlineCss}>
          <LegendTitle>{t(`reservationCalendar:legend.${title}`)}</LegendTitle>
        </LegendItem>
      ))}
    </Wrapper>
  );
}
