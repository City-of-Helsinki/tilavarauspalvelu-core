import React, { useEffect } from "react";
import { useForm } from "react-hook-form";
import { useTranslation } from "next-i18next/pages";
import { useSearchParams } from "next/navigation";
import type { ReadonlyURLSearchParams } from "next/navigation";
import { SearchButton, SearchButtonContainer } from "ui/src/components/SearchButton";
import type { DayT } from "ui/src/modules/const";
import { convertWeekday } from "ui/src/modules/conversion";
import { mapFormToSearchParams } from "ui/src/modules/search";
import { AutoGrid, Flex, HR } from "ui/src/styled";
import { AccessCodeState, ApplicationSectionStatusChoice, ReserveeType } from "@gql/gql-types";
import type { ApplicationStatusChoice } from "@gql/gql-types";
import { ControlledMultiSelectFilter, ControlledSearchFilter } from "@/components/QueryParamFilters";
import { SearchTags } from "@/components/SearchTags";
import { getFilterSearchParams } from "@/hooks/useGetFilterSearchParams";
import { useSetSearchParams } from "@/hooks/useSetSearchParams";
import { VALID_ALLOCATION_APPLICATION_STATUSES } from "@/modules/const";
import { translateTag } from "@/modules/search";
import type { TagOptionsList } from "@/modules/search";

type FiltersProps = Readonly<{
  options: TagOptionsList;
  statusOption?: "application" | "section";
  isApplicantEnabled?: boolean;
  isWeekdayEnabled?: boolean;
  isReservationUnitEnabled?: boolean;
  isAccessCodeStateEnabled?: boolean;
}>;

type SearchFormValues = {
  unitGroup: number[];
  unit: number[];
  sectionStatus: ApplicationSectionStatusChoice[];
  status: ApplicationStatusChoice[];
  reservationUnit: number[];
  applicant: ReserveeType[];
  weekday: DayT[];
  accessCodeState: AccessCodeState[];
  search: string;
};

function mapParamsToForm(params: ReadonlyURLSearchParams): SearchFormValues {
  const {
    unitGroupFilter,
    unitFilter,
    sectionStatusFilter,
    applicationStatusFilter,
    reservationUnitFilter,
    applicantTypeFilter,
    weekDayFilter,
    accessCodeStateFilter,
    textFilter,
  } = getFilterSearchParams({ searchParams: params });
  return {
    unitGroup: unitGroupFilter ?? [],
    unit: unitFilter ?? [],
    sectionStatus: sectionStatusFilter ?? [],
    status: applicationStatusFilter ?? [],
    reservationUnit: reservationUnitFilter ?? [],
    applicant: applicantTypeFilter ?? [],
    weekday: (weekDayFilter ?? []).map((weekday) => convertWeekday(weekday)),
    accessCodeState: accessCodeStateFilter ?? [],
    search: textFilter ?? "",
  };
}

export function Filters({
  options,
  statusOption = "application",
  isApplicantEnabled = false,
  isWeekdayEnabled = false,
  isReservationUnitEnabled = false,
  isAccessCodeStateEnabled = false,
}: FiltersProps): React.ReactElement {
  const { t } = useTranslation();
  const searchParams = useSearchParams();
  const setSearchParams = useSetSearchParams();

  const defaultValues = mapParamsToForm(searchParams);
  const form = useForm<SearchFormValues>({
    defaultValues,
  });

  const { handleSubmit, control, reset } = form;
  const onSubmit: (data: SearchFormValues) => Promise<void> = async (data) => {
    await setSearchParams(mapFormToSearchParams(data));
  };
  useEffect(() => {
    reset(mapParamsToForm(searchParams));
  }, [reset, searchParams]);

  const statusOptionList = VALID_ALLOCATION_APPLICATION_STATUSES.map((status) => ({
    label: t(`application:statuses.${status}`),
    value: status,
  }));

  const applicantOptionList = Object.values(ReserveeType).map((applicant) => ({
    label: t(`translation:reserveeType.${applicant}`),
    value: applicant,
  }));

  const accessCodeOptionList = Object.values(AccessCodeState).map((s) => ({
    label: t(`accessType:accessCodeState.${s}`),
    value: s,
  }));

  const weekdayOptionList = Array.from({ length: 7 }).map((_, i) => ({
    label: t(`translation:dayLong.${i}`),
    value: i,
  }));

  const sectionStatusOptionList = Object.values(ApplicationSectionStatusChoice).map((status) => ({
    label: t(`translation:ApplicationSectionStatusChoice.${status}`),
    value: status,
  }));

  const hideSearchTagList: string[] = [
    "tab",
    "orderBy",
    ...(statusOption !== "application" ? ["status"] : ["sectionStatus"]),
    ...(!isWeekdayEnabled ? ["weekday"] : []),
    ...(!isReservationUnitEnabled ? ["reservationUnit"] : []),
  ];

  return (
    <Flex as="form" noValidate onSubmit={handleSubmit(onSubmit)}>
      <AutoGrid>
        <ControlledMultiSelectFilter control={control} name="unitGroup" options={options.unitGroups} />
        <ControlledMultiSelectFilter control={control} name="unit" options={options.units} isSearchEnabled />
        {statusOption === "section" ? (
          <ControlledMultiSelectFilter control={control} name="sectionStatus" options={sectionStatusOptionList} />
        ) : statusOption === "application" ? (
          <ControlledMultiSelectFilter control={control} name="status" options={statusOptionList} />
        ) : null}

        {isReservationUnitEnabled && (
          <ControlledMultiSelectFilter
            control={control}
            name="reservationUnit"
            options={options.reservationUnits}
            isSearchEnabled
          />
        )}
        {isApplicantEnabled && (
          <ControlledMultiSelectFilter control={control} name="applicant" options={applicantOptionList} />
        )}
        {isWeekdayEnabled && (
          <ControlledMultiSelectFilter control={control} name="weekday" options={weekdayOptionList} />
        )}
        {isAccessCodeStateEnabled && (
          <ControlledMultiSelectFilter control={control} name="accessCodeState" options={accessCodeOptionList} />
        )}
        <ControlledSearchFilter control={control} name="search" />
      </AutoGrid>
      <SearchButtonContainer>
        <SearchTags hide={hideSearchTagList} translateTag={translateTag(t, options)} />
        <SearchButton />
      </SearchButtonContainer>
      <HR />
    </Flex>
  );
}
