import React from "react";
import type { NavigateAction, View } from "react-big-calendar";
import { endOfWeek, isSameYear, isThisYear, startOfWeek } from "date-fns";
import { IconAngleLeft, IconAngleRight, IconCalendarRecurring } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import styled from "styled-components";
import { breakpoints } from "@ui/modules/const";
import { formatDate, formatDateRange } from "@ui/modules/date-utils";
import { getLocalizationLang } from "@ui/modules/helpers";
import { Flex, fontMedium, NoWrap } from "@ui/styled";

const DateNavigationWrapper = styled(Flex).attrs({
  $direction: "row",
  $alignItems: "center",
})`
  flex-grow: 1;

  > span {
    flex-grow: 1;
  }

  /* looks better as last on mobile
   * could also make it first but then it has to be greedy
   * so the buttons will always break to the next line  */
  order: 2;
  @media (min-width: ${breakpoints.s}) {
    order: unset;
  }
`;

const Label = styled(NoWrap)`
  display: inline-flex;
  justify-content: center;
  text-transform: capitalize;
  ${fontMedium};
  font-size: var(--fontsize-body-l);
`;

export const ToolbarBtn = styled.button.attrs({ type: "button" })<{
  $borderless?: boolean;
  $active?: boolean;
}>`
  /* rbc-toolbar button overrides these */

  && {
    display: inline-flex;
    align-items: center;
    gap: var(--spacing-2-xs);
    border: 2px solid var(--color-black);
    border-radius: 0;
    cursor: pointer;
    user-select: none;
    color: var(--color-black);
    font-size: var(--fontsize-body-m);
    height: 44px;

    ${fontMedium}
    ${(props) =>
      props.$borderless &&
      `
      border: none;
      color: var(--color-gray-dark);
    `}
    ${(props) =>
      props.$active &&
      `
      cursor: default;
      background-color: var(--color-bus);
      color: var(--color-white);
      border-color: var(--color-bus);
    `}
    &[disabled] {
      cursor: not-allowed;
      border-color: var(--color-black-30);
      color: var(--color-black-30);
    }
  }
`;

type ToolbarProps = Readonly<{
  onNavigate: (n: NavigateAction) => void;
  onView: (n: View) => void;
  view: string;
  date: Date;
  children?: React.ReactNode;
}>;

export function Toolbar({ onNavigate, onView, view, date, children }: ToolbarProps) {
  const { t, i18n } = useTranslation();
  const locale = getLocalizationLang(i18n.language);

  let title = "";
  switch (view) {
    case "day":
      title = formatDate(date, { includeWeekday: true, locale });
      break;
    case "week":
    case "month":
    case "work_week":
    case "agenda": {
      const start = startOfWeek(date, { weekStartsOn: 1 });
      const end = endOfWeek(date, { weekStartsOn: 1 });
      const showYear = !isSameYear(start, end) || !isThisYear(end);
      title = formatDateRange(start, end, { includeWeekday: false, showYear, locale });
    }
  }

  return (
    <Flex
      $direction="row"
      $gap="xs"
      $justifyContent="space-between"
      $alignItems="center"
      $wrap="wrap"
      className="rbc-toolbar"
    >
      <Flex $direction="row">
        <ToolbarBtn onClick={() => onNavigate("TODAY")}>
          <IconCalendarRecurring />
          {t("common:today")}
        </ToolbarBtn>
        {children}
      </Flex>
      <DateNavigationWrapper>
        <ToolbarBtn $borderless aria-label={t("common:prev")} onClick={() => onNavigate("PREV")}>
          <IconAngleLeft />
        </ToolbarBtn>
        <Label>{title}</Label>
        <ToolbarBtn $borderless aria-label={t("common:next")} onClick={() => onNavigate("NEXT")}>
          <IconAngleRight />
        </ToolbarBtn>
      </DateNavigationWrapper>
      <div>
        <ToolbarBtn $active={view === "day"} onClick={() => onView("day")}>
          {t("common:day")}
        </ToolbarBtn>
        <ToolbarBtn $active={view === "week"} onClick={() => onView("week")}>
          {t("common:week")}
        </ToolbarBtn>
      </div>
    </Flex>
  );
}
