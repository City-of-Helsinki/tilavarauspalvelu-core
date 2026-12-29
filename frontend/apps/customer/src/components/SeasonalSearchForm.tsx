import React from "react";
import { useForm } from "react-hook-form";
import type { SubmitHandler } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { TextInput } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import { useSearchParams } from "next/navigation";
import type { ReadonlyURLSearchParams } from "next/navigation";
import { ControlledNumberInput } from "ui/src/components/form";
import { ControlledSelect } from "ui/src/components/form/ControlledSelect";
import { SearchButton, SearchButtonContainer } from "ui/src/components/SearchButton";
import { mapParamToInteger, toNumber } from "ui/src/modules/helpers";
import type { OptionsListT } from "ui/src/modules/search";
import { AutoGrid, Flex } from "ui/src/styled";
import { AccessType } from "@gql/gql-types";
import { SeasonalSearchFormSchema } from "@/modules/schemas/seasonalSearch";
import type { SeasonalSearchFormValues } from "@/modules/schemas/seasonalSearch";
import { FilterTagList } from "./FilterTagList";

const filterOrder = [
  "textSearch",
  "personsAllowed",
  "reservationUnitTypes",
  "units",
  "purposes",
  "accessType",
] as const;

function mapSeasonalQueryToForm(params: ReadonlyURLSearchParams): SeasonalSearchFormValues {
  return {
    intendedUses: mapParamToInteger(params.getAll("intendedUses"), 1),
    units: mapParamToInteger(params.getAll("units"), 1),
    reservationUnitTypes: mapParamToInteger(params.getAll("reservationUnitTypes"), 1),
    personsAllowed: toNumber(params.get("personsAllowed")),
    textSearch: params.get("textSearch") ?? "",
    accessTypes: params.getAll("accessTypes"),
  };
}

export type SeasonalSearchFormProps = Readonly<{
  options: Pick<OptionsListT, "intendedUses" | "reservationUnitTypes" | "units">;
  handleSearch: SubmitHandler<SeasonalSearchFormValues>;
  isLoading: boolean;
}>;

export function SeasonalSearchForm({
  isLoading,
  options,
  handleSearch,
}: SeasonalSearchFormProps): React.ReactElement | null {
  const { t } = useTranslation();
  const searchValues = useSearchParams();
  const {
    control,
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<SeasonalSearchFormValues>({
    values: mapSeasonalQueryToForm(searchValues),
    resolver: zodResolver(SeasonalSearchFormSchema),
  });

  const onSubmit: SubmitHandler<SeasonalSearchFormValues> = (data: SeasonalSearchFormValues) => {
    handleSearch(data);
  };

  const accessTypeOptionList = Object.values(AccessType).map((value) => ({
    value,
    label: t(`reservationUnit:accessTypes.${value}`),
  }));

  const translateTag = (key: string, value: string): string | undefined => {
    switch (key) {
      case "units":
        return options.units.find((n) => String(n.value) === value)?.label;
      case "reservationUnitTypes":
        return options.reservationUnitTypes.find((n) => String(n.value) === value)?.label;
      case "intendedUses":
        return options.intendedUses.find((n) => String(n.value) === value)?.label;
      case "accessTypes":
        return accessTypeOptionList.find((n) => String(n.value) === value)?.label;
      default:
        return "";
    }
  };

  const multiSelectFilterList = ["units", "reservationUnitTypes", "intendedUses", "accessTypes"] as const;
  const hideList = ["id", "order", "sort", "ref", "selectedReservationUnits", "modalShown"] as const;

  return (
    <Flex
      as="form"
      noValidate
      onSubmit={async (evt) => {
        // A portal moves only the DOM element. Events still propagate through the React tree,
        // so the submit of a form in a modal also reaches this form.
        evt.stopPropagation();
        evt.preventDefault();
        await handleSubmit(onSubmit)();
      }}
    >
      <AutoGrid>
        <TextInput
          id="search"
          label={t("searchForm:labels.textSearch")}
          {...register("textSearch")}
          placeholder={t("searchForm:placeholders.textSearch")}
          onKeyDown={async (e) => {
            if (e.key === "Enter") {
              await handleSubmit(onSubmit)();
            }
          }}
        />
        <ControlledNumberInput
          label={t("searchForm:labels.personsAllowed")}
          name="personsAllowed"
          control={control}
          min={1}
          isInteger
          errorText={
            errors.personsAllowed?.message != null ? t(errors.personsAllowed.message, { minValue: 1 }) : undefined
          }
        />
        <ControlledSelect
          isMultiselect
          isSearchEnabled
          isClearable
          name="reservationUnitTypes"
          control={control}
          options={options.reservationUnitTypes}
          disabled={options.reservationUnitTypes.length === 0}
          label={t("searchForm:labels.reservationUnitTypes")}
        />
        <ControlledSelect
          isMultiselect
          isSearchEnabled
          isClearable
          name="units"
          control={control}
          options={options.units}
          disabled={options.units.length === 0}
          label={t("searchForm:labels.units")}
        />
        <ControlledSelect
          isMultiselect
          isSearchEnabled
          isClearable
          name="intendedUses"
          control={control}
          options={options.intendedUses}
          disabled={options.intendedUses.length === 0}
          label={t("searchForm:labels.intendedUses")}
        />
        <ControlledSelect
          isMultiselect
          isClearable
          name="accessTypes"
          control={control}
          options={accessTypeOptionList}
          label={t("searchForm:labels.accessTypes")}
        />
      </AutoGrid>
      <SearchButtonContainer>
        <FilterTagList
          translateTag={translateTag}
          filters={filterOrder}
          multiSelectFilters={multiSelectFilterList}
          hideList={hideList}
        />
        <SearchButton isLoading={isLoading} labelKey="searchForm:searchButton" />
      </SearchButtonContainer>
    </Flex>
  );
}
