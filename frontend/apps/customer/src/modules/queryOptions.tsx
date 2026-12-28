import type { ApolloClient } from "@apollo/client";
import { logError } from "@ui/modules/errors";
import { filterNonNullable, getLocalizationLang, getTranslation, sortAgeGroups } from "@ui/modules/helpers";
import type { OptionsRecord } from "@ui/types";
import { OptionsDocument } from "@gql/gql-types";
import type { OptionsQueryVariables, OptionsQuery } from "@gql/gql-types";

export async function queryOptions(
  apolloClient: ApolloClient<unknown>,
  locale: string
): Promise<Readonly<OptionsRecord>> {
  const { data } = await apolloClient.query<OptionsQuery, OptionsQueryVariables>({
    query: OptionsDocument,
    fetchPolicy: "no-cache",
  });

  const reservationPurposeList = filterNonNullable(data.reservationPurposes?.edges?.map((e) => e?.node));
  const ageGroupList = filterNonNullable(data.ageGroups?.edges?.map((e) => e?.node));
  if (!ageGroupList || ageGroupList.length === 0) {
    logError("No ageGroups received!", "warning");
  }

  const lang = getLocalizationLang(locale);

  const purposeOptionList = reservationPurposeList.map((purpose) => ({
    label: getTranslation(purpose, "name", lang),
    value: purpose.pk ?? 0,
  }));
  const ageGroupOptionList = sortAgeGroups(ageGroupList).map((ageGroup) => ({
    label: `${ageGroup.minimum} - ${ageGroup.maximum ?? ""}`,
    value: ageGroup.pk ?? 0,
  }));

  return {
    purpose: purposeOptionList,
    ageGroup: ageGroupOptionList,
  } as const;
}
