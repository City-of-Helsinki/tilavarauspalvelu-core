import { uniqBy } from "lodash-es";
import type { ApolloClient } from "@apollo/client";
import { logError } from "@ui/modules/errors";
import { filterNonNullable, getLocalizationLang, getTranslation, sortAgeGroups } from "@ui/modules/helpers";
import type { OptionsRecord } from "@ui/types";
import { OptionsDocument } from "@gql/gql-types";
import type { OptionsQueryVariables, OptionsQuery } from "@gql/gql-types";

type PurposeOption = NonNullable<OptionsQuery["reservationPurposesAll"]>[number];
type AgeGroupOption = NonNullable<OptionsQuery["ageGroupsAll"]>[number];

/// The current values of the reservation stay options, even when they are archived.
type CurrentOptionValues = Readonly<{
  purpose?: PurposeOption | null;
  ageGroup?: AgeGroupOption | null;
}>;

export async function queryOptions(
  apolloClient: ApolloClient<unknown>,
  locale: string,
  currentValueRecord: CurrentOptionValues = {}
): Promise<Readonly<OptionsRecord>> {
  const { data } = await apolloClient.query<OptionsQuery, OptionsQueryVariables>({
    query: OptionsDocument,
    fetchPolicy: "no-cache",
  });

  const reservationPurposes = uniqBy(
    filterNonNullable([...(data.reservationPurposesAll ?? []), currentValueRecord.purpose]),
    (purpose) => purpose.pk
  );
  const ageGroups = uniqBy(
    filterNonNullable([...(data.ageGroupsAll ?? []), currentValueRecord.ageGroup]),
    (ageGroup) => ageGroup.pk
  );
  if (!ageGroups || ageGroups.length === 0) {
    logError("No ageGroups received!", "warning");
  }

  const lang = getLocalizationLang(locale);

  const purposeOptions = reservationPurposes.map((purpose) => ({
    label: getTranslation(purpose, "name", lang),
    value: purpose.pk ?? 0,
  }));
  const ageGroupOptions = sortAgeGroups(ageGroups).map((ageGroup) => ({
    label: `${ageGroup.minimum} - ${ageGroup.maximum ?? ""}`,
    value: ageGroup.pk ?? 0,
  }));

  return {
    purpose: purposeOptions,
    ageGroup: ageGroupOptions,
  } as const;
}
