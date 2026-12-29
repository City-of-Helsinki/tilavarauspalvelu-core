import type { ParsedUrlQueryInput } from "node:querystring";
import { useSearchParams } from "next/navigation";
import { useRouter } from "next/router";
import { ignoreMaybeArray } from "ui/src/modules/helpers";

function isEmptyParam(value: unknown): boolean {
  return value == null || value === "";
}

/// Remove empty values so the url doesn't fill up with "key=" params
export function removeEmptyParams(query: URLSearchParams): URLSearchParams;
export function removeEmptyParams(query: ParsedUrlQueryInput): ParsedUrlQueryInput;
export function removeEmptyParams(query: URLSearchParams | ParsedUrlQueryInput): URLSearchParams | ParsedUrlQueryInput;
export function removeEmptyParams(query: URLSearchParams | ParsedUrlQueryInput): URLSearchParams | ParsedUrlQueryInput {
  if (query instanceof URLSearchParams) {
    return new URLSearchParams([...query.entries()].filter(([, value]) => !isEmptyParam(value)));
  }
  const cleaned: ParsedUrlQueryInput = {};
  for (const [key, value] of Object.entries(query)) {
    if (Array.isArray(value)) {
      const values = value.filter((v: unknown) => !isEmptyParam(v));
      if (values.length > 0) {
        cleaned[key] = values;
      }
    } else if (!isEmptyParam(value)) {
      cleaned[key] = value;
    }
  }
  return cleaned;
}

export function useSearchModify() {
  const router = useRouter();
  const searchValues = useSearchParams();

  const handleRouteChange: (query: URLSearchParams | ParsedUrlQueryInput) => Promise<boolean> = (dirtyQuery) => {
    const query = removeEmptyParams(dirtyQuery);
    if (query instanceof URLSearchParams) {
      // [id] param is not included in the URLSearchParams object but required when routing
      const id = ignoreMaybeArray(router.query.id);
      if (id) {
        query.set("id", id);
      }
      return router.replace({ query: query.toString() }, undefined, {
        shallow: true,
        scroll: false,
      });
    }
    return router.replace({ query }, undefined, { shallow: true, scroll: false });
  };

  const handleSearch = async (
    criteria: Record<string, unknown>,
    { force = false }: Readonly<{ force?: boolean }> = {}
  ): Promise<void> => {
    const { sort, order, ref } = router.query;
    const newSort = sort != null && !Array.isArray(sort) ? sort : null;
    const newOrder = order != null && !Array.isArray(order) ? order : null;
    // The query params are the only way to tell the fetching hook about a submit. Increment ref, so that
    // a submit of the same search fetches again. Without it, the same search breaks pagination.
    const previousRef = Number(ref) > 0 ? Number(ref) : null;
    const nextRef = previousRef != null ? previousRef + 1 : 1;

    const newValues = {
      ...criteria,
      sort: newSort,
      order: newOrder,
      ...(force ? { ref: nextRef } : {}),
    };

    const query: ParsedUrlQueryInput = {
      ...router.query,
      ...newValues,
    };
    await handleRouteChange(query);
  };

  /// @param hideList - keys to keep when the other tags are reset
  const handleResetTags = async (hideList: ReadonlyArray<string>) => {
    const params = new URLSearchParams();
    for (const key of hideList) {
      const values = searchValues.getAll(key);
      for (const value of values) {
        params.append(key, value);
      }
    }

    await handleRouteChange(params);
  };

  const handleRemoveTag = async (key: string, value?: string) => {
    // An empty key would reset all filters
    if (key.length === 0) {
      throw new Error("key must have at least one value");
    }

    const newValues = new URLSearchParams(searchValues);
    if (value) {
      const values = searchValues.getAll(key);
      const isOldFormat = values.length === 1 && values[0]?.includes(",");
      if (isOldFormat) {
        const newValueList = isOldFormat ? (values[0]?.split(",") ?? []) : values;
        const newValue = newValueList.filter((n) => n !== value);
        newValues.set(key, newValue.join(","));
      } else {
        newValues.delete(key, value);
      }
    } else {
      newValues.delete(key);
    }

    await handleRouteChange(newValues);
  };

  return { handleSearch, handleRemoveTag, handleResetTags, handleRouteChange };
}
