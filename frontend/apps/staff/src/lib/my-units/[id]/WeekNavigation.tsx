import React from "react";
import { endOfISOWeek, getISOWeek, startOfISOWeek } from "date-fns";
import { Button, ButtonSize, ButtonVariant, IconAngleLeft, IconAngleRight } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import styled from "styled-components";
import { formatDateRange } from "ui/src/modules/date-utils";
import { Flex } from "ui/src/styled";

const StyledButton = styled(Button)`
  color: var(--color-black);
  padding: 0;
`;

type WeekNavigationProps = Readonly<{
  date: Date;
  onNext: () => void;
  onPrev: () => void;
}>;

export function WeekNavigation({ date, onNext, onPrev }: WeekNavigationProps): React.ReactElement {
  const { t } = useTranslation();

  const week = getISOWeek(date);
  const dateRange = formatDateRange(startOfISOWeek(date), endOfISOWeek(date), { showYear: false });
  return (
    <Flex $alignItems="center" $direction="row">
      <StyledButton
        aria-label={t("common:prev")}
        size={ButtonSize.Small}
        variant={ButtonVariant.Supplementary}
        onClick={onPrev}
        iconStart={<IconAngleLeft />}
      >
        {" "}
      </StyledButton>
      <div style={{ minWidth: "10em", textAlign: "center" }}>
        {t("common:week")} {week} / {dateRange}
      </div>
      <StyledButton
        aria-label={t("common:next")}
        size={ButtonSize.Small}
        variant={ButtonVariant.Supplementary}
        onClick={onNext}
        iconStart={<IconAngleRight />}
      >
        {" "}
      </StyledButton>
    </Flex>
  );
}
