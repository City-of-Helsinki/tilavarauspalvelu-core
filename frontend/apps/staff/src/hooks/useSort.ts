import { useSearchParams } from "next/navigation";
import { useSetSearchParams } from "./useSetSearchParams";

function validSort(keys: string[], sort: string | null): boolean {
  if (!sort) {
    return false;
  }
  const cleanSort = sort.replaceAll("-", "");
  return keys.includes(cleanSort);
}

/// Keeps one sort key in the orderBy search param. A key is one field (pk) or combined fields (application_id,pk).
/// The current key again reverses the order (pk -> -pk). A new key replaces the old one.
export function useSort(validSortKeys: string[]): [string | null, (field: string) => void] {
  const searchParams = useSearchParams();
  const setParams = useSetSearchParams();

  const sort = searchParams.get("orderBy");
  const orderBy = validSort(validSortKeys, sort) ? sort : null;

  const handleSortChanged: (field: string) => Promise<void> = async (field) => {
    const params = new URLSearchParams(searchParams);
    if (field === orderBy) {
      // Handle combined keys (e.g. application_id,pk)
      const sortParams = orderBy.split(",");
      const newParams = sortParams.join(",-");
      params.set("orderBy", `-${newParams}`);
    } else {
      params.set("orderBy", field);
    }
    await setParams(params);
  };

  return [orderBy, handleSortChanged];
}
