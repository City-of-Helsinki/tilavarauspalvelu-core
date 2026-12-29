import React, { useState } from "react";
import { addDays, startOfDay, subDays } from "date-fns";
import { useSearchParams } from "next/navigation";
import { toNumber } from "ui/src/modules/helpers";
import { AutoGrid, Flex } from "ui/src/styled";
import { SelectFilter } from "@/components/QueryParamFilters";
import { ReservationUnitCalendar } from "./ReservationUnitCalendar";
import { WeekNavigation } from "./WeekNavigation";

export function ReservationUnitCalendarView({
  reservationUnitOptions: reservationUnitOptionList,
  unitPk,
}: Readonly<{
  reservationUnitOptions: Array<{ label: string; value: number }>;
  unitPk: number;
}>): React.ReactElement {
  const params = useSearchParams();
  const reservationUnitPk = toNumber(params.get("reservationUnit")) ?? reservationUnitOptionList[0]?.value;
  const [begin, setBegin] = useState(() => startOfDay(new Date()));

  return (
    <>
      <AutoGrid>
        <SelectFilter
          name="reservationUnit"
          style={{ zIndex: "var(--tilavaraus-admin-stack-select-over-calendar)" }}
          isClearable={false}
          options={reservationUnitOptionList}
          isSearchEnabled
        />
      </AutoGrid>
      <Flex $justifyContent="center" $direction="row">
        <WeekNavigation
          date={begin}
          onPrev={() => {
            setBegin(subDays(begin, 7));
          }}
          onNext={() => {
            setBegin(addDays(begin, 7));
          }}
        />
      </Flex>
      {reservationUnitPk && (
        <ReservationUnitCalendar begin={begin} reservationUnitPk={reservationUnitPk} unitPk={unitPk} />
      )}
    </>
  );
}
