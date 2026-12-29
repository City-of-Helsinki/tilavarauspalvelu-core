import React, { useEffect } from "react";
import { startOfDay } from "date-fns";
import { Button, ButtonSize, ButtonVariant } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import { useSearchParams } from "next/navigation";
import styled from "styled-components";
import { breakpoints } from "ui/src/modules/const";
import { parseUIDate, isValidDate, formatDate } from "ui/src/modules/date-utils";
import { AutoGrid, Flex, HR } from "ui/src/styled";
import { Legend, LegendsWrapper } from "@/components/Legend";
import { MultiSelectFilter } from "@/components/QueryParamFilters";
import { DayNavigation } from "@/components/QueryParamFilters/DayNavigation";
import { SearchTags } from "@/components/SearchTags";
import { useUnitResources, useGetFilterSearchParams } from "@/hooks";
import { useSetSearchParams } from "@/hooks/useSetSearchParams";
import type { ReservationUnitOption } from "@/hooks/useUnitResources";
import { translateTag } from "@/modules/search";
import type { TagOptionsList } from "@/modules/search";
import { legend } from "./eventStyleGetter";
import { UnitCalendar } from "./UnitCalendar";

const LegendContainer = styled.div`
  max-width: 100%;
  overflow: auto hidden;
  @media (max-width: ${breakpoints.s}) {
    div {
      flex-wrap: nowrap;
    }
  }
`;

type UnitReservationsProps = Readonly<{
  unitPk: number;
  reservationUnitOptions: ReadonlyArray<ReservationUnitOption>;
  canCreateReservations: boolean;
  tagOptions: TagOptionsList;
}>;

function UnitReservationsInner({
  unitPk,
  reservationUnitOptions: reservationUnitOptionList,
  canCreateReservations,
}: Readonly<Omit<UnitReservationsProps, "tagOptions">>): React.ReactElement {
  const searchParams = useSearchParams();
  const { t } = useTranslation();
  const { reservationUnitTypeFilter } = useGetFilterSearchParams();

  const dateParam = searchParams.get("date");
  const currentDate = dateParam ? parseUIDate(dateParam) : startOfDay(new Date());

  const date = currentDate && isValidDate(currentDate) ? currentDate : new Date();

  const { loading, resources: resourceList } = useUnitResources({
    begin: date,
    unitPk,
    reservationUnitOptions: reservationUnitOptionList,
    reservationUnitTypeFilter,
  });

  return (
    <>
      <UnitCalendar
        date={date}
        resources={resourceList}
        isLoading={loading}
        canCreateReservations={canCreateReservations}
      />
      <LegendContainer>
        <LegendsWrapper>
          {legend.map((l) => (
            <Legend key={l.label} style={l.style} label={t(l.label)} />
          ))}
        </LegendsWrapper>
      </LegendContainer>
    </>
  );
}

export function UnitReservations({ tagOptions, ...props }: UnitReservationsProps): React.ReactElement {
  const { t } = useTranslation();

  const searchParams = useSearchParams();
  const setSearchParams = useSetSearchParams();

  const handleTodayClick: () => Promise<void> = async () => {
    const newSearchParams = new URLSearchParams(searchParams);
    newSearchParams.set("date", formatDate(new Date()));
    await setSearchParams(newSearchParams);
  };

  useEffect(() => {
    if (searchParams.get("date") == null) {
      void handleTodayClick();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps -- only on page load
  }, []);

  const hideTagList = ["date", "tab", "reservationUnit", "isModalOpen", "timeOffset", "cellId"];

  return (
    <Flex>
      <AutoGrid>
        <MultiSelectFilter
          style={{
            zIndex: "var(--tilavaraus-admin-stack-select-over-calendar)",
          }}
          name="reservationUnitType"
          options={tagOptions.reservationUnitTypes}
          isSearchEnabled
        />
      </AutoGrid>
      <SearchTags hide={hideTagList} translateTag={translateTag(t, tagOptions)} />
      <HR />
      <Flex $gap="none" $direction="row" $justifyContent="space-between" $alignItems="center">
        <Button size={ButtonSize.Small} variant={ButtonVariant.Secondary} onClick={handleTodayClick}>
          {t("common:today")}
        </Button>
        <DayNavigation name="date" />
        <div />
      </Flex>
      <UnitReservationsInner {...props} />
    </Flex>
  );
}
