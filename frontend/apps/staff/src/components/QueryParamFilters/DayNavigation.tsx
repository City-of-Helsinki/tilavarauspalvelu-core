import React from "react";
import { addDays, subDays } from "date-fns";
import { Button, IconAngleLeft, IconAngleRight, DateInput, ButtonSize, ButtonVariant } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import { useSearchParams } from "next/navigation";
import styled from "styled-components";
import { breakpoints } from "ui/src/modules/const";
import { parseUIDate, formatDate, setMondayFirst } from "ui/src/modules/date-utils";
import { Flex } from "ui/src/styled";
import { useSetSearchParams } from "@/hooks/useSetSearchParams";

const Wrapper = styled(Flex).attrs({
  $gap: "none",
  $direction: "row",
})`
  place-items: center;
  position: relative;
`;

/* The weekday label sits inside the date input. Without absolute position the date input is not responsive. */
const WeekDay = styled.span`
  position: absolute;
  left: 17%;
  bottom: 25%;
  z-index: 10;
`;

const BorderlessDatePicker = styled(DateInput)`
  && {
    --input-border-color-default: transparent;
  }
  max-width: 180px;
  @media (min-width: ${breakpoints.m}) {
    margin-right: var(--spacing-s);
  }
  & input {
    text-align: center;
  }
`;

const StyledButton = styled(Button)`
  color: var(--color-black);
  padding: 0;
`;

type DayNavigationProps = Readonly<{
  name: string;
}>;

export function DayNavigation({ name }: DayNavigationProps): React.ReactElement {
  if (name.length === 0) {
    throw new Error("name must not be empty");
  }

  const { t } = useTranslation();
  const searchParams = useSearchParams();
  const setSearchParams = useSetSearchParams();

  const handleChange: (value: string) => Promise<void> = async (value) => {
    const params = new URLSearchParams(searchParams);
    if (value.length > 0) {
      params.set(name, value);
    } else {
      params.delete(name);
    }
    await setSearchParams(params);
  };

  const uiDate = searchParams.get(name) ?? "";
  const date = parseUIDate(uiDate) ?? new Date();

  const onPreviousDay = () => {
    void handleChange(formatDate(subDays(date, 1)));
  };
  const onNextDay = () => {
    void handleChange(formatDate(addDays(date, 1)));
  };

  const day = setMondayFirst(date.getDay());

  return (
    <Wrapper>
      <StyledButton
        aria-label={t("common:prev")}
        size={ButtonSize.Small}
        variant={ButtonVariant.Supplementary}
        onClick={onPreviousDay}
        iconStart={<IconAngleLeft />}
      >
        {" "}
      </StyledButton>
      <WeekDay>{`${t(`translation:dayShort.${day}`)} `}</WeekDay>
      <BorderlessDatePicker
        disableConfirmation
        id="date-input"
        aria-label={t("common:date")}
        initialMonth={date}
        language="fi"
        required
        onChange={(value) => handleChange(value)}
        value={uiDate}
      />
      <StyledButton
        aria-label={t("common:next")}
        size={ButtonSize.Small}
        variant={ButtonVariant.Supplementary}
        onClick={onNextDay}
        iconStart={<IconAngleRight />}
      >
        {" "}
      </StyledButton>
    </Wrapper>
  );
}
