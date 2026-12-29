import { ReadonlyURLSearchParams } from "next/navigation";
import { ApplicationStatusChoice } from "@gql/gql-types";
import type { Maybe } from "@gql/gql-types";
import { isBrowser } from "./const";

export function getPostLoginUrl(params: Readonly<URLSearchParams> = new ReadonlyURLSearchParams()): string | undefined {
  if (!isBrowser) {
    return undefined;
  }
  const { origin, pathname, searchParams } = new URL(window.location.href);
  const newSearchParams = new URLSearchParams(searchParams);
  for (const [key, value] of params) {
    newSearchParams.append(key, value);
  }
  newSearchParams.set("isPostLogin", "true");
  return `${origin}${pathname}?${newSearchParams.toString()}`;
}

export function isSent(status: Maybe<ApplicationStatusChoice> | undefined): boolean {
  if (status == null) {
    return false;
  }
  switch (status) {
    case ApplicationStatusChoice.Draft:
    case ApplicationStatusChoice.Expired:
    case ApplicationStatusChoice.Cancelled:
      return false;
    case ApplicationStatusChoice.Received:
    case ApplicationStatusChoice.ResultsSent:
    case ApplicationStatusChoice.Handled:
    case ApplicationStatusChoice.InAllocation:
      return true;
  }
}
