import React from "react";
import { useForm, useWatch, Controller } from "react-hook-form";
import type { SubmitHandler } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Checkbox, TextInput } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import { useSearchParams } from "next/navigation";
import styled from "styled-components";
import type { ReadonlyURLSearchParams } from "next/navigation";
import { ShowAllContainer } from "ui/src/components";
import { ControlledNumberInput, TimeRangePicker } from "ui/src/components/form";
import { ControlledSelect } from "ui/src/components/form/ControlledSelect";
import { SearchButton, SearchButtonContainer } from "ui/src/components/SearchButton";
import { formatDate } from "ui/src/modules/date-utils";
import { ignoreMaybeArray, mapParamToInteger, toNumber } from "ui/src/modules/helpers";
import type { OptionsListT } from "ui/src/modules/search";
import { Flex } from "ui/src/styled";
import { AccessType } from "@gql/gql-types";
import { FilterTagList } from "@/components/FilterTagList";
import { DateRangePicker } from "@/components/form";
import { SingleLabelInputGroup } from "@/components/SingleLabelInputGroup";
import { useSearchModify } from "@/hooks/useSearchValues";
import { getDurationOptions } from "@/modules/const";
import { getSearchDateLimits, SingleSearchFormSchema } from "@/modules/schemas/singleSearch";
import type { SingleSearchFormValues } from "@/modules/schemas/singleSearch";

const StyledCheckBox = styled(Checkbox)`
  margin: 0 !important;
  grid-column: -2 / span 1;
`;

function mapQueryToForm(params: ReadonlyURLSearchParams): SingleSearchFormValues {
  const durationParam = toNumber(params.get("duration"));
  const duration = durationParam != null && durationParam > 0 ? durationParam : null;
  const showOnlyReservable = ignoreMaybeArray(params.getAll("showOnlyReservable")) !== "false";
  return {
    intendedUses: mapParamToInteger(params.getAll("intendedUses"), 1),
    units: mapParamToInteger(params.getAll("units"), 1),
    equipments: mapParamToInteger(params.getAll("equipments"), 1),
    reservationUnitTypes: mapParamToInteger(params.getAll("reservationUnitTypes"), 1),
    accessTypes: params.getAll("accessTypes"),
    timeBegin: params.get("timeBegin"),
    timeEnd: params.get("timeEnd"),
    startDate: params.get("startDate"),
    endDate: params.get("endDate"),
    duration,
    personsAllowed: toNumber(params.get("personsAllowed")),
    showOnlyReservable,
    textSearch: params.get("textSearch") ?? "",
  };
}

const filterOrder = [
  "textSearch",
  "timeBegin",
  "timeEnd",
  "startDate",
  "endDate",
  "duration",
  "personsAllowed",
  "reservationUnitTypes",
  "units",
  "intendedUses",
  "equipments",
  "accessTypes",
] as const;
const multiSelectFilterList = ["units", "reservationUnitTypes", "intendedUses", "equipments", "accessTypes"] as const;
// "showOnlyReservable" has its own checkbox in the form, so it is not a FilterTag.
const hideTagList = ["showOnlyReservable", "order", "sort", "ref"];

type SingleSearchFormProps = Readonly<{
  options: Readonly<OptionsListT>;
  isLoading: boolean;
}>;

// The option value can be a number or a string.
const isValueEqual = (a: { value: unknown }, b: string) => a != null && String(a.value) === b;

export function SingleSearchForm({
  options: {
    reservationUnitTypes: reservationUnitTypeList,
    intendedUses: intendedUseList,
    units: unitList,
    equipments: equipmentList,
  },
  isLoading,
}: SingleSearchFormProps): React.ReactElement | null {
  const { handleSearch } = useSearchModify();
  const { t } = useTranslation();
  const searchValues = useSearchParams();
  const formValues = mapQueryToForm(searchValues);
  const form = useForm<SingleSearchFormValues>({
    values: formValues,
    resolver: zodResolver(SingleSearchFormSchema),
  });
  const {
    handleSubmit,
    setValue,
    trigger,
    control,
    register,
    formState: { errors },
  } = form;
  const [startDate, endDate] = useWatch({ control, name: ["startDate", "endDate"] });
  const dateLimits = getSearchDateLimits();

  const translateDateError = (message: string | undefined): string | undefined =>
    message != null
      ? t(message, {
          minDate: formatDate(dateLimits.min),
          maxDate: formatDate(dateLimits.max),
        })
      : undefined;

  const handleDateChange = async (name: "startDate" | "endDate", value: string) => {
    setValue(name, value !== "" ? value : null);
    // validate both, because the end date is compared to the start date
    await trigger(["startDate", "endDate"]);
  };

  const durationOptionList = getDurationOptions(t);
  const accessTypeOptionList = Object.values(AccessType).map((value) => ({
    value,
    label: t(`reservationUnit:accessTypes.${value}`),
  }));

  const translateTag = (key: string, value: string): string | undefined => {
    switch (key) {
      case "units":
        return unitList.find((n) => isValueEqual(n, value))?.label;
      case "reservationUnitTypes":
        return reservationUnitTypeList.find((n) => isValueEqual(n, value))?.label;
      case "intendedUses":
        return intendedUseList.find((n) => isValueEqual(n, value))?.label;
      case "equipments":
        return equipmentList.find((n) => isValueEqual(n, value))?.label;
      case "duration":
        return durationOptionList.find((n) => isValueEqual(n, value))?.label;
      case "accessTypes":
        return accessTypeOptionList.find((n) => isValueEqual(n, value))?.label;
      case "startDate":
      case "endDate":
      case "timeBegin":
      case "timeEnd":
        return value;
      default:
        return "";
    }
  };

  const onSearch: SubmitHandler<SingleSearchFormValues> = async (criteria: SingleSearchFormValues) => {
    // Pass all form values, also the empty ones, so the handler updates or clears every search param.
    await handleSearch(criteria, { force: true });
  };

  // Show the optional filters if one of them has a value.
  const shouldShowOptionalFilters = !!(
    formValues.timeBegin ||
    formValues.timeEnd ||
    formValues.duration ||
    formValues.units.length > 0 ||
    formValues.personsAllowed != null ||
    formValues.intendedUses.length > 0 ||
    formValues.equipments.length > 0 ||
    formValues.accessTypes.length > 0
  );

  return (
    <Flex as="form" noValidate onSubmit={handleSubmit(onSearch)}>
      <ShowAllContainer
        showAllLabel={t("searchForm:showMoreFilters")}
        showLessLabel={t("searchForm:showLessFilters")}
        maximumNumber={3}
        data-testid="search-form__filters--optional"
        isInitiallyOpen={shouldShowOptionalFilters}
        extraShowMoreContent={
          <Controller
            name="showOnlyReservable"
            control={control}
            render={({ field: { value, onChange } }) => (
              <StyledCheckBox
                id="showOnlyReservable"
                name="showOnlyReservable"
                label={t("searchForm:labels.showOnlyReservable")}
                onChange={onChange}
                checked={value}
              />
            )}
          />
        }
      >
        <TextInput
          id="search"
          label={t("searchForm:labels.textSearch")}
          placeholder={t("searchForm:placeholders.textSearch")}
          {...register("textSearch")}
          onKeyDown={async (e) => {
            if (e.key === "Enter") {
              await handleSubmit(onSearch)();
            }
          }}
        />
        <ControlledSelect
          name="reservationUnitTypes"
          label={t("searchForm:labels.reservationUnitTypes")}
          control={control}
          options={reservationUnitTypeList}
          isMultiselect
          isClearable
          isSearchEnabled
        />
        <SingleLabelInputGroup label={t("common:dateLabel")}>
          <DateRangePicker
            labels={{
              begin: t("dateSelector:labelStartDate"),
              end: t("dateSelector:labelEndDate"),
            }}
            placeholder={{
              begin: t("common:beginLabel"),
              end: t("common:endLabel"),
            }}
            startDate={startDate ?? ""}
            endDate={endDate ?? ""}
            onChangeStartDate={(date) => handleDateChange("startDate", date)}
            onChangeEndDate={(date) => handleDateChange("endDate", date)}
            errors={{
              begin: translateDateError(errors.startDate?.message),
              end: translateDateError(errors.endDate?.message),
            }}
            limits={{
              startMinDate: dateLimits.min,
              startMaxDate: dateLimits.max,
              endMinDate: dateLimits.min,
              endMaxDate: dateLimits.max,
            }}
          />
        </SingleLabelInputGroup>

        <SingleLabelInputGroup label={t("common:timeLabel")}>
          <TimeRangePicker
            names={{ begin: "timeBegin", end: "timeEnd" }}
            labels={{
              begin: t("common:timeLabelBegin"),
              end: t("common:timeLabelEnd"),
            }}
            placeholders={{
              begin: t("common:beginLabel"),
              end: t("common:endLabel"),
            }}
            control={control}
            clearable={{ begin: true, end: true }}
          />
        </SingleLabelInputGroup>
        <ControlledSelect
          name="duration"
          label={t("searchForm:labels.duration", { duration: "" })}
          control={control}
          options={durationOptionList}
          isClearable
        />
        <ControlledSelect
          name="units"
          label={t("searchForm:labels.units")}
          control={control}
          options={unitList}
          isMultiselect
          isClearable
          isSearchEnabled
        />

        <ControlledNumberInput
          name="personsAllowed"
          label={t("searchForm:labels.personsAllowed")}
          control={control}
          min={1}
          isInteger
          errorText={
            errors.personsAllowed?.message != null ? t(errors.personsAllowed.message, { minValue: 1 }) : undefined
          }
        />
        <ControlledSelect
          name="intendedUses"
          label={t("searchForm:labels.intendedUses")}
          options={intendedUseList}
          control={control}
          isMultiselect
          isClearable
          isSearchEnabled
        />
        <ControlledSelect
          name="equipments"
          label={t("searchForm:labels.equipments")}
          control={control}
          options={equipmentList}
          isMultiselect
          isClearable
          isSearchEnabled
        />

        <ControlledSelect
          name="accessTypes"
          label={t("searchForm:labels.accessTypes")}
          control={control}
          options={accessTypeOptionList}
          isMultiselect
          isClearable
        />
      </ShowAllContainer>
      <SearchButtonContainer>
        <FilterTagList
          translateTag={translateTag}
          filters={filterOrder}
          multiSelectFilters={multiSelectFilterList}
          hideList={hideTagList}
        />
        <SearchButton isLoading={isLoading} labelKey="searchForm:searchButton" />
      </SearchButtonContainer>
    </Flex>
  );
}
