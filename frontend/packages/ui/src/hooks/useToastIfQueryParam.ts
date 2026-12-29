import { useEffect } from "react";
import { useTranslation } from "next-i18next/pages";
import { useRouter } from "next/router";
import { toast } from "../components/toast";

export function useToastIfQueryParam({
  key,
  message,
  type = "success",
  title,
}: Readonly<{
  key: string | string[];
  message: string | (() => string);
  type?: "success" | "error" | "alert";
  title?: string | (() => string);
}>) {
  const router = useRouter();
  const { t } = useTranslation();

  useEffect(() => {
    const removeTimeUpdatedParam: () => Promise<boolean> = () => {
      const { pathname, query } = router;
      const removedKeyList = Array.isArray(key) ? key : [key];
      // Keep the query as an object. A param can repeat, so its value can be an array.
      const restQuery = Object.fromEntries(Object.entries(query).filter(([k]) => !removedKeyList.includes(k)));

      return router.replace(
        {
          pathname,
          query: restQuery,
        },
        undefined,
        {
          shallow: true,
          scroll: false,
        }
      );
    };
    const query = router.query;

    const titleText = title ? (typeof title === "string" ? title : title()) : undefined;
    const text = typeof message === "string" ? message : message();
    const handle = async () => {
      toast({
        text,
        type,
        label: titleText,
      });
      await removeTimeUpdatedParam();
    };
    if (Array.isArray(key)) {
      if (key.every((k) => query[k])) {
        void handle();
      }
    } else if (query[key]) {
      void handle();
    }
  }, [router, t, key, message, type, title]);
}
