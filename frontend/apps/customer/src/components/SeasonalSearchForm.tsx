import React from "react";
import { useForm } from "react-hook-form";
import type { SubmitHandler } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { TextInput } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import { useSearchParams } from "next/navigation";
import { z } from "zod";
import type { ReadonlyURLSearchParams } from "next/navigation";
import { ControlledNumberInput } from "ui/src/components/form";
import { ControlledSelect } from "ui/src/components/form/ControlledSelect";
import { SearchButton, SearchButtonContainer } from "ui/src/components/SearchButton";
import { mapParamToInteger, toNumber } from "ui/src/modules/helpers";
import type { OptionsListT } from "ui/src/modules/search";
import { AutoGrid, Flex } from "ui/src/styled";
import { AccessType } from "@gql/gql-types";
import { FilterTagList } from "./FilterTagList";

const filterOrder = [
  "textSearch",
  "personsAllowed",
  "reservationUnitTypes",
  "units",
  "purposes",
  "accessType",
] as const;

const SearchFormSchema = z.object({
  personsAllowed: z
    .number()
    .int({ error: "forms:integerNumPersons" })
    .min(1, { error: "forms:minNumPersons" })
    .nullable(),
  units: z.array(z.number()),
  reservationUnitTypes: z.array(z.number()),
  intendedUses: z.array(z.number()),
  textSearch: z.string(),
  accessTypes: z.array(z.string()),
});

export type SearchFormValues = z.infer<typeof SearchFormSchema>;

function mapSeasonalQueryToForm(params: ReadonlyURLSearchParams): SearchFormValues {
  return {
    intendedUses: mapParamToInteger(params.getAll("intendedUses"), 1),
    units: mapParamToInteger(params.getAll("units"), 1),
    reservationUnitTypes: mapParamToInteger(params.getAll("reservationUnitTypes"), 1),
    personsAllowed: toNumber(params.get("personsAllowed")),
    textSearch: params.get("textSearch") ?? "",
    accessTypes: params.getAll("accessTypes"),
  };
}

export type SearchFormProps = {
  options: Pick<OptionsListT, "intendedUses" | "reservationUnitTypes" | "units">;
  handleSearch: SubmitHandler<SearchFormValues>;
  isLoading: boolean;
};

export function SeasonalSearchForm({
  isLoading,
  options,
  handleSearch,
}: Readonly<SearchFormProps>): React.ReactElement | null {
  const { t } = useTranslation();
  const searchValues = useSearchParams();
  const {
    control,
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<SearchFormValues>({
    values: mapSeasonalQueryToForm(searchValues),
    resolver: zodResolver(SearchFormSchema),
  });

  const onSubmit: SubmitHandler<SearchFormValues> = (data: SearchFormValues) => {
    handleSearch(data);
  };

  const accessTypeOptions = Object.values(AccessType).map((value) => ({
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
        return accessTypeOptions.find((n) => String(n.value) === value)?.label;
      default:
        return "";
    }
  };

  const multiSelectFilters = ["units", "reservationUnitTypes", "intendedUses", "accessTypes"] as const;
  const hideList = ["id", "order", "sort", "ref", "selectedReservationUnits", "modalShown"] as const;

  return (
    <Flex
      as="form"
      noValidate
      onSubmit={async (evt) => {
        // React.createPortal does not stop propagation
        // the only way to handle nested forms in React is to move Modals out of the JSX tree (and vdom)
        // e.g. use context with a list of elements to render that moves the JSX out of the main tree
        // portal only moves the DOM element, while propagation works on the vdom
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
          integerOnly
          errorText={
            errors.personsAllowed?.message != null ? t(errors.personsAllowed.message, { minValue: 1 }) : undefined
          }
        />
        <ControlledSelect
          multiselect
          enableSearch
          clearable
          name="reservationUnitTypes"
          control={control}
          options={options.reservationUnitTypes}
          disabled={options.reservationUnitTypes.length === 0}
          label={t("searchForm:labels.reservationUnitTypes")}
        />
        <ControlledSelect
          multiselect
          enableSearch
          clearable
          name="units"
          control={control}
          options={options.units}
          disabled={options.units.length === 0}
          label={t("searchForm:labels.units")}
        />
        <ControlledSelect
          multiselect
          enableSearch
          clearable
          name="intendedUses"
          control={control}
          options={options.intendedUses}
          disabled={options.intendedUses.length === 0}
          label={t("searchForm:labels.intendedUses")}
        />
        <ControlledSelect
          multiselect
          clearable
          name="accessTypes"
          control={control}
          options={accessTypeOptions}
          label={t("searchForm:labels.accessTypes")}
        />
      </AutoGrid>
      <SearchButtonContainer>
        <FilterTagList
          translateTag={translateTag}
          filters={filterOrder}
          multiSelectFilters={multiSelectFilters}
          hideList={hideList}
        />
        <SearchButton isLoading={isLoading} labelKey="searchForm:searchButton" />
      </SearchButtonContainer>
    </Flex>
  );
}
