import React, { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { useTranslation } from "next-i18next/pages";
import { useSearchParams } from "next/navigation";
import styled from "styled-components";
import type { ReadonlyURLSearchParams } from "next/navigation";
import { ControlledSelect } from "@ui/components/form";
import { ShowAllContainer } from "ui/src/components";
import { SearchButton, SearchButtonContainer } from "ui/src/components/SearchButton";
import { mapParamToInteger } from "ui/src/modules/helpers";
import { mapFormToSearchParams } from "ui/src/modules/search";
import { Flex } from "ui/src/styled";
import {
  ControlledCheckboxFilter,
  ControlledMultiSelectFilter,
  ControlledSearchFilter,
  ControlledSelectFilter,
  ControlledDateRangeFilter,
  ControlledRangeNumberFilter,
} from "@/components/QueryParamFilters";
import { SearchTags } from "@/components/SearchTags";
import { useFilterOptions } from "@/hooks/useFilterOptions";
import { getFilterSearchParams } from "@/hooks/useGetFilterSearchParams";
import { useSetSearchParams } from "@/hooks/useSetSearchParams";
import { translateTag } from "@/modules/search";
import { ReservationSearchFormSchema } from "@/schemas";
import type { ReservationSearchFormValues } from "@/schemas";

const MoreWrapper = styled(ShowAllContainer)`
  .ShowAllContainer__ToggleButton {
    color: var(--color-bus);
  }
`;

function mapParamsToForm(searchParams: ReadonlyURLSearchParams): ReservationSearchFormValues {
  const {
    unitFilter,
    reservationStatusFilter,
    reservationUnitFilter,
    reservationTypeFilter,
    reservationUnitTypeFilter,
    orderStatusFilter,
    textFilter,
    recurringFilter,
    dateGteFilter: dateGte,
    dateLteFilter: dateLte,
    minPriceFilter: minPrice,
    maxPriceFilter: maxPrice,
    createdAtGteFilter: createdAtGte,
    createdAtLteFilter: createdAtLte,
    freeOfChargeFilter: freeOfCharge,
  } = getFilterSearchParams({ searchParams });

  return {
    reservationType: reservationTypeFilter ?? [],
    state: reservationStatusFilter ?? [],
    reservationUnit: reservationUnitFilter ?? [],
    search: textFilter,
    dateGte,
    dateLte,
    unit: unitFilter ?? [],
    reservationUnitType: reservationUnitTypeFilter ?? [],
    minPrice,
    maxPrice,
    orderStatus: orderStatusFilter ?? [],
    createdAtGte,
    createdAtLte,
    freeOfCharge,
    recurring: recurringFilter,
  };
}

type FiltersProps = Readonly<{
  defaultFilters?: Readonly<Array<{ key: string; value: string | string[] }>>;
  clearButtonLabel?: string;
  clearButtonAriaLabel?: string;
}>;

export function Filters({
  defaultFilters: defaultFilterList = [],
  clearButtonLabel,
  clearButtonAriaLabel,
}: FiltersProps): React.ReactElement {
  const { t } = useTranslation();
  const setSearchParams = useSetSearchParams();
  const searchParams = useSearchParams();

  const unitFilter = mapParamToInteger(searchParams.getAll("unit"), 1);
  const options = useFilterOptions(unitFilter);

  const defaultValues = mapParamsToForm(searchParams);
  const form = useForm<ReservationSearchFormValues>({
    defaultValues,
    resolver: zodResolver(ReservationSearchFormSchema),
  });
  const { handleSubmit, control, reset } = form;
  useEffect(() => {
    reset(mapParamsToForm(searchParams));
  }, [searchParams, reset]);

  const onSubmit: (data: ReservationSearchFormValues) => Promise<void> = async (data) => {
    await setSearchParams(mapFormToSearchParams(data));
  };

  const isInitiallyOpen =
    defaultValues.dateGte != null ||
    defaultValues.dateLte != null ||
    defaultValues.unit.length > 0 ||
    defaultValues.reservationUnitType.length > 0 ||
    defaultValues.minPrice != null ||
    defaultValues.maxPrice != null ||
    defaultValues.orderStatus.length > 0 ||
    defaultValues.createdAtGte != null ||
    defaultValues.createdAtLte != null ||
    defaultValues.recurring != null ||
    defaultValues.freeOfCharge != null;
  const [isMoreOpen, setIsMoreOpen] = useState(isInitiallyOpen);
  // The error can be on a field in the closed filters, so open them to show it
  const onInvalid = () => setIsMoreOpen(true);

  return (
    <Flex as="form" noValidate onSubmit={handleSubmit(onSubmit, onInvalid)} $direction="column" $gap="s">
      <MoreWrapper
        showAllLabel={t("filters:moreFilters")}
        showLessLabel={t("filters:lessFilters")}
        maximumNumber={4}
        isOpen={isMoreOpen}
        onIsOpenChange={setIsMoreOpen}
      >
        <ControlledMultiSelectFilter
          control={control}
          options={options.reservationTypeChoices}
          name="reservationType"
        />
        <ControlledMultiSelectFilter control={control} options={options.stateChoices} name="state" />
        <ControlledMultiSelectFilter
          control={control}
          options={options.reservationUnits}
          name="reservationUnit"
          isSearchEnabled
        />
        <ControlledSearchFilter control={control} name="search" labelKey="searchReservation" />
        <ControlledDateRangeFilter control={control} nameBegin="dateGte" nameEnd="dateLte" />
        <ControlledMultiSelectFilter control={control} options={options.units} name="unit" isSearchEnabled />
        <ControlledSelect
          label={t("filters:label.reservationUnitType")}
          control={control}
          options={options.reservationUnitTypes}
          name="reservationUnitType"
          isMultiselect
          isSearchEnabled
          isClearable
        />
        <ControlledRangeNumberFilter
          control={control}
          label={t("filters:label.price")}
          minName="minPrice"
          maxName="maxPrice"
          isInteger={false}
        />
        <ControlledMultiSelectFilter control={control} name="orderStatus" options={options.orderStatus} />
        <ControlledDateRangeFilter control={control} nameBegin="createdAtGte" nameEnd="createdAtLte" />
        <ControlledSelectFilter control={control} name="recurring" options={options.recurringChoices} isClearable />
        <ControlledCheckboxFilter control={control} name="freeOfCharge" />
      </MoreWrapper>
      <SearchButtonContainer>
        <SearchTags
          translateTag={translateTag(t, options)}
          defaultTags={defaultFilterList}
          clearButtonLabel={clearButtonLabel}
          clearButtonAriaLabel={clearButtonAriaLabel}
        />
        <SearchButton />
      </SearchButtonContainer>
    </Flex>
  );
}
