import React from "react";
import { useTranslation } from "next-i18next/pages";
import { useSearchParams } from "next/navigation";
import type { TFunction } from "i18next";
import { SearchTagContainer, SearchTag, TagResetButton } from "ui/src/styled/tags";
import { useSearchModify } from "@/hooks/useSearchValues";

type FilterTagListProps = Readonly<{
  filters: ReadonlyArray<string>;
  multiSelectFilters: ReadonlyArray<string>;
  hideList: ReadonlyArray<string>;
  translateTag: (key: string, value: string) => string | undefined;
}>;

const inHours = (minutes: number): number => Math.round((minutes / 60) * 100) / 100; // two decimal places

function translateDuration(t: TFunction, duration: number): string {
  let unit = t("common:abbreviations.hour", { count: inHours(duration) });
  if (duration <= 90) {
    unit = t("common:abbreviations.minute", { count: duration });
  }
  return t("searchForm:filters.duration", { unit });
}

/// Shows the search query params as removable tags, on both reservation unit search pages.
/// @param filters - the filters in display order
export function FilterTagList({
  filters: filterList,
  multiSelectFilters: multiSelectFilterList,
  hideList,
  translateTag,
}: FilterTagListProps) {
  const { t } = useTranslation();

  const { handleRemoveTag, handleResetTags } = useSearchModify();
  const searchValues = useSearchParams();

  const possibleKeys = searchValues.keys() ?? ([] as const);

  const formValueKeyList: string[] = [];
  for (const key of possibleKeys) {
    if (!formValueKeyList.includes(key)) {
      formValueKeyList.push(key);
    }
  }

  const keyList = [...formValueKeyList].sort((a, b) => filterList.indexOf(a) - filterList.indexOf(b));

  const filteredTagList = keyList
    .filter((key) => !hideList.includes(key))
    .filter((key) => {
      const value = searchValues.get(key);
      if (value == null || value === "") {
        return false;
      }
      if (key === "duration" && !(Number(value) > 0)) {
        return false;
      }
      return true;
    });
  const hasTags = filteredTagList.length > 0;

  return (
    <SearchTagContainer data-testid="search-form__filter--tags">
      {filteredTagList.map((key) => {
        const value = searchValues.getAll(key);
        const label = t(`searchForm:filters.${key}`, {
          label: key,
          value,
          count: Number(value),
        });
        // Accept both key=v1&key=v2 and the comma format key=v1,v2 that saved links can still have
        const isMultiSelect = multiSelectFilterList.includes(key);
        if (isMultiSelect) {
          const isOldFormat = value.length === 1 && value[0]?.includes(",");
          const values = isOldFormat ? (value[0]?.split(",") ?? []) : value;
          return values.map((val) => (
            <SearchTag
              id={`filter-tag__${key}-${val}`}
              onClick={() => handleRemoveTag(key, val)}
              onDelete={() => handleRemoveTag(key, val)}
              key={`${key}-${val}`}
              aria-label={t(`searchForm:removeFilter`, {
                value: translateTag(key, val),
              })}
            >
              {translateTag(key, val) ?? ""}
            </SearchTag>
          ));
        }
        return (
          <SearchTag
            id={`filter-tag__${key}`}
            onDelete={() => handleRemoveTag(key)}
            onClick={() => handleRemoveTag(key)}
            key={key}
            aria-label={t(`searchForm:removeFilter`, {
              value: label,
            })}
          >
            {key === "duration" && !Number.isNaN(Number(value)) ? translateDuration(t, Number(value)) : label}
          </SearchTag>
        );
      })}
      {hasTags && (
        <TagResetButton
          onClick={() => handleResetTags(hideList)}
          onDelete={() => handleResetTags(hideList)}
          data-testid="search-form__reset-button"
        >
          {t("common:clear")}
        </TagResetButton>
      )}
    </SearchTagContainer>
  );
}
