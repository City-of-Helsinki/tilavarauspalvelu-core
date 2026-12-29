import React from "react";
import { useTranslation } from "next-i18next/pages";
import { useSearchParams } from "next/navigation";
import { SearchTagContainer, SearchTag, TagResetButton } from "ui/src/styled/tags";
import { useSetSearchParams } from "@/hooks/useSetSearchParams";

type SearchTagsProps = Readonly<{
  translateTag: (key: string, value: string) => string;
  hide?: Readonly<string[]>;
  defaultTags?: Readonly<Array<{ key: string; value: string | string[] }>>;
  clearButtonLabel?: string;
  clearButtonAriaLabel?: string;
}>;

/// Shows the search params as tags.
/// @param hide the search param keys that do not show as tags
/// @param defaultTags the values to set when the user clears the tags
export function SearchTags({
  translateTag,
  hide = [],
  defaultTags: defaultTagList = [],
  clearButtonLabel,
  clearButtonAriaLabel,
}: SearchTagsProps): React.ReactElement {
  const { t } = useTranslation();
  const params = useSearchParams();
  const setParams = useSetSearchParams();

  const handleDelete: (tag: { key: string; value: string }) => Promise<void> = async (tag) => {
    const searchParams = new URLSearchParams(params);
    searchParams.delete(tag.key, tag.value);
    // Use an empty proxy so default values don't override user choices
    if (!searchParams.has(tag.key) && defaultTagList.some((d) => d.key === tag.key)) {
      searchParams.set(tag.key, "");
    }
    await setParams(searchParams);
  };

  const handleReset: () => Promise<void> = async () => {
    const newParams = new URLSearchParams();
    for (const [key, value] of params) {
      if (hide.includes(key) && value !== "") {
        newParams.append(key, value);
      }
    }
    for (const tag of defaultTagList) {
      if (Array.isArray(tag.value)) {
        for (const tagValue of tag.value) {
          newParams.append(tag.key, tagValue);
        }
      } else {
        newParams.set(tag.key, tag.value);
      }
    }
    await setParams(newParams);
  };

  const tagList: Array<{ key: string; value: string; tr: string }> = [];
  for (const [key, value] of params) {
    if (hide.includes(key) || value === "") {
      continue;
    }
    const translatedTag = translateTag(key, value);
    if (translatedTag !== "") {
      tagList.push({ key, value, tr: translatedTag });
    }
  }

  const shouldShowResetButton = tagList.length > 0 || defaultTagList.length > 0;

  return (
    <SearchTagContainer>
      {tagList.map((tag) => (
        <SearchTag
          onDelete={() => handleDelete(tag)}
          key={`${tag.key}-${tag.value}`}
          id={`search-tag-${tag.key}`}
          aria-label={t("common:removeTag", { tag: tag.tr })}
        >
          {tag.tr}
        </SearchTag>
      ))}
      {shouldShowResetButton && (
        <TagResetButton
          onClick={handleReset}
          onDelete={handleReset}
          aria-label={clearButtonAriaLabel ?? t("common:clearTags")}
        >
          {clearButtonLabel ?? t("common:clear")}
        </TagResetButton>
      )}
    </SearchTagContainer>
  );
}
