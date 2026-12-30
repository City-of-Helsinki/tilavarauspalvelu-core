import React, { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { useTranslation } from "next-i18next/pages";
import { useSearchParams } from "next/navigation";
import styled from "styled-components";
import type { ReadonlyURLSearchParams } from "next/navigation";
import { ShowAllContainer } from "ui/src/components";
import { SearchButton, SearchButtonContainer } from "ui/src/components/SearchButton";
import { mapFormToSearchParams } from "ui/src/modules/search";
import { Flex } from "ui/src/styled";
import {
  ControlledSearchFilter,
  ControlledMultiSelectFilter,
  ControlledRangeNumberFilter,
} from "@/components/QueryParamFilters";
import { SearchTags } from "@/components/SearchTags";
import { getFilterSearchParams } from "@/hooks/useGetFilterSearchParams";
import { useSetSearchParams } from "@/hooks/useSetSearchParams";
import { translateTag } from "@/modules/search";
import type { TagOptionsList } from "@/modules/search";
import { ReservationUnitSearchFormSchema } from "@/schemas";
import type { ReservationUnitSearchFormValues } from "@/schemas";

const MoreWrapper = styled(ShowAllContainer)`
  .ShowAllContainer__ToggleButton {
    color: var(--color-bus);
  }
  [class*="ShowAllContainer__ToggleButtonContainer"] {
    margin-top: 0;
  }
`;

function mapParamsToForm(searchParams: ReadonlyURLSearchParams): ReservationUnitSearchFormValues {
  const {
    unitFilter,
    reservationUnitTypeFilter,
    textFilter,
    reservationUnitStateFilter,
    unitGroupFilter,
    maxPersonsGteFilter: maxPersonsGte,
    maxPersonsLteFilter: maxPersonsLte,
    surfaceAreaGteFilter: surfaceAreaGte,
    surfaceAreaLteFilter: surfaceAreaLte,
  } = getFilterSearchParams({ searchParams });
  return {
    search: textFilter ?? "",
    unit: unitFilter ?? [],
    reservationUnitType: reservationUnitTypeFilter ?? [],
    reservationUnitState: reservationUnitStateFilter ?? [],
    unitGroup: unitGroupFilter ?? [],
    maxPersonsGte,
    maxPersonsLte,
    surfaceAreaGte,
    surfaceAreaLte,
  };
}

export function Filters({
  options,
  onChangedCriteria,
}: Readonly<{
  options: TagOptionsList;
  onChangedCriteria: () => void;
}>): React.ReactElement {
  const { t } = useTranslation();
  const setSearchParams = useSetSearchParams();
  const searchParams = useSearchParams();

  const defaultValues = mapParamsToForm(searchParams);
  const form = useForm<ReservationUnitSearchFormValues>({
    defaultValues,
    resolver: zodResolver(ReservationUnitSearchFormSchema),
  });

  const onSubmit: (data: ReservationUnitSearchFormValues) => Promise<void> = async (data) => {
    await setSearchParams(mapFormToSearchParams(data));
  };

  const { handleSubmit, control, reset } = form;
  useEffect(() => {
    reset(mapParamsToForm(searchParams));
    onChangedCriteria(); // can't have this in the dependency array, to stop infinite update loops
  }, [searchParams, reset]); // oxlint-disable-line exhaustive-deps
  const isInitiallyOpen =
    defaultValues.unitGroup.length > 0 ||
    defaultValues.maxPersonsGte != null ||
    defaultValues.maxPersonsLte != null ||
    defaultValues.surfaceAreaGte != null ||
    defaultValues.surfaceAreaLte != null;
  const [isMoreOpen, setIsMoreOpen] = useState(isInitiallyOpen);
  // The error can be on a field in the closed filters, so open them to show it
  const onInvalid = () => setIsMoreOpen(true);

  return (
    <Flex as="form" noValidate $gap="2-xs" onSubmit={handleSubmit(onSubmit, onInvalid)}>
      <MoreWrapper
        isOpen={isMoreOpen}
        onIsOpenChange={setIsMoreOpen}
        showAllLabel={t("filters:moreFilters")}
        showLessLabel={t("filters:lessFilters")}
        maximumNumber={4}
      >
        <ControlledSearchFilter control={control} name="search" labelKey="reservationUnit" />
        <ControlledMultiSelectFilter control={control} options={options.units} name="unit" isSearchEnabled />
        <ControlledMultiSelectFilter
          control={control}
          options={options.reservationUnitTypes}
          name="reservationUnitType"
          isSearchEnabled
        />
        <ControlledMultiSelectFilter
          control={control}
          options={options.reservationUnitStates}
          name="reservationUnitState"
        />
        <ControlledMultiSelectFilter control={control} name="unitGroup" options={options.unitGroups} />
        <ControlledRangeNumberFilter
          control={control}
          label={t("filters:label.maxPersons")}
          minName="maxPersonsGte"
          maxName="maxPersonsLte"
          isInteger
        />
        <ControlledRangeNumberFilter
          control={control}
          label={t("filters:label.surfaceArea")}
          minName="surfaceAreaGte"
          maxName="surfaceAreaLte"
          isInteger
        />
      </MoreWrapper>
      <SearchButtonContainer>
        <SearchTags hide={[]} translateTag={translateTag(t, options)} />
        <SearchButton />
      </SearchButtonContainer>
    </Flex>
  );
}
