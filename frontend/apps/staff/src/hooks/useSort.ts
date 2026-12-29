import { useSearchParams } from "next/navigation";
import { useSetSearchParams } from "./useSetSearchParams";

function isValidSort(keyList: string[], sort: string | null): boolean {
  if (!sort) {
    return false;
  }
  const cleanSort = sort.replaceAll("-", "");
  return keyList.includes(cleanSort);
}

/// Keeps one sort key in the orderBy search param. A key is one field (pk) or combined fields (application_id,pk).
/// The current key again reverses the order (pk -> -pk). A new key replaces the old one.
export function useSort(validSortKeyList: string[]): [string | null, (field: string) => void] {
  const searchParams = useSearchParams();
  const setParams = useSetSearchParams();

  const sort = searchParams.get("orderBy");
  const orderBy = isValidSort(validSortKeyList, sort) ? sort : null;

  const handleSortChanged: (field: string) => Promise<void> = async (field) => {
    const params = new URLSearchParams(searchParams);
    if (field === orderBy) {
      // Handle combined keys (e.g. application_id,pk)
      const sortParamList = orderBy.split(",");
      const newParams = sortParamList.join(",-");
      params.set("orderBy", `-${newParams}`);
    } else {
      params.set("orderBy", field);
    }
    await setParams(params);
  };

  return [orderBy, handleSortChanged];
}
