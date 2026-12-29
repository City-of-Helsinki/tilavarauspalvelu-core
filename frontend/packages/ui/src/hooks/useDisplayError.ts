import { useTranslation } from "next-i18next/pages";
import type { TFunction } from "next-i18next/pages";
import { errorToast } from "../components/toast";
import { getApiErrors } from "../modules/apollo/helpers";
import type { ApiError } from "../modules/apollo/helpers";

/// Does not check for missing translation keys, because a missing key is a bug.
export function formatErrorMessage(t: TFunction, error: ApiError): string {
  if (error.code === "MUTATION_VALIDATION_ERROR") {
    const validation_code =
      "validation_code" in error && typeof error.validation_code === "string" ? error.validation_code : null;
    const translationCode = validation_code ?? "generic_validation_error";
    return t(`errors:api.validation.${translationCode}`);
  }
  return t(`errors:api.${error.code}`);
}

/// Shows each backend error code of a mutation error as a toast. Pass the error from the catch block.
/// Do not use it for queries, because they do not return an error code.
export function useDisplayError() {
  const { t } = useTranslation();

  return function displayError(error: unknown) {
    const errorList = getApiErrors(error);
    if (errorList.length > 0) {
      const messageList = errorList.map((e) => formatErrorMessage(t, e));
      for (const text of messageList) {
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
