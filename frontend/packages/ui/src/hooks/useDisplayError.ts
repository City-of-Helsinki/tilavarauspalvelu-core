import { useTranslation } from "next-i18next/pages";
import type { TFunction } from "next-i18next/pages";
import { errorToast } from "../components/toast";
import { getApiErrors } from "../modules/apollo/helpers";
import type { ApiError } from "../modules/apollo/helpers";

/// Does not check for missing translation keys, because a missing key is a bug.
export function formatErrorMessage(t: TFunction, err: ApiError): string {
  if (err.code === "MUTATION_VALIDATION_ERROR") {
    const validation_code =
      "validation_code" in err && typeof err.validation_code === "string" ? err.validation_code : null;
    const trCode = validation_code ?? "generic_validation_error";
    return t(`errors:api.validation.${trCode}`);
  }
  return t(`errors:api.${err.code}`);
}

/// Shows each backend error code of a mutation error as a toast. Pass the error from the catch block.
/// Do not use it for queries, because they do not return an error code.
export function useDisplayError() {
  const { t } = useTranslation();

  return function displayError(error: unknown) {
    const errList = getApiErrors(error);
    if (errList.length > 0) {
      const msgList = errList.map((e) => formatErrorMessage(t, e));
      for (const text of msgList) {
        errorToast({
          text,
        });
      }
    } else {
      errorToast({
        text: t("errors:general_error"),
      });
    }
  };
}
