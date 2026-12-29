import { useRouter } from "next/router";
import { ignoreMaybeArray } from "ui/src/modules/helpers";

/// @param keysToCopy the route params to copy from the current query.
/// Next.js does not fill them in, so without them a path such as .../8 turns into .../[id].
export function useSetSearchParams(keysToCopy: string[] = ["id", "pk"]): (params: URLSearchParams) => Promise<boolean> {
  const router = useRouter();

  return (params: URLSearchParams) => {
    const { pathname, query } = router;

    for (const key of keysToCopy) {
      const value = ignoreMaybeArray(query[key]);
      if (value != null) {
        params.set(key, value);
      }
    }

    return router.replace(
      {
        pathname,
        query: params.toString(),
      },
      undefined,
      {
        shallow: true,
        scroll: false,
      }
    );
  };
}
