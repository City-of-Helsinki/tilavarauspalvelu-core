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
    // form submit -> router push has no other way to communicate with the hook that updates the query
    // than using query params, so we need to increment the ref to trigger a re-fetch
    // otherwise submitting the same search without any changes breaks pagination
    // alternative would be to disable the form submit (or make it a no-op) if the search values are the same
    // which has other issues like stale data if the page is left open for a long time
    const v = Number(ref) > 0 ? Number(ref) : null;
    const nextRef = v != null ? v + 1 : 1;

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

  /// @param hideList - list of keys to ignore when resetting the query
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
    // Forbidding resetting all filters (need to rework this so we always remove a single value)
    if (key.length === 0) {
      throw new Error("key must have at least one value");
    }

    // Oh this allows for a case of removing a single value? or no
    // yeah, the subItemKey is the actual query key we are finding from
    // the key: [] is the values we are removing
    const newValues = new URLSearchParams(searchValues);
    if (value) {
      const values = searchValues.getAll(key);
      const isOldFormat = values.length === 1 && values[0]?.includes(",");
      if (isOldFormat) {
        const newVal = isOldFormat ? (values[0]?.split(",") ?? []) : values;
        const newValue = newVal.filter((n) => n !== value);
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
