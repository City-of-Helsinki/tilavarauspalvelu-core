import React, { useEffect } from "react";
import { FormProvider, useForm } from "react-hook-form";
import type { FieldErrors, Resolver, UseFormReturn } from "react-hook-form";
import type { GetServerSidePropsContext } from "next";
import { gql } from "@apollo/client";
import { zodResolver } from "@hookform/resolvers/zod";
import { uniq, uniqBy } from "lodash-es";
import { useTranslation } from "next-i18next/pages";
import { serverSideTranslations } from "next-i18next/pages/serverSideTranslations";
import { useRouter } from "next/router";
import { NOT_FOUND_SSR_VALUE } from "@ui/modules/const";
import { useDisplayError } from "ui/src/hooks";
import { parseApiDate } from "ui/src/modules/date-utils";
import {
  createNodeId,
  filterNonNullable,
  getLocalizationLang,
  getTranslation,
  ignoreMaybeArray,
  toNumber,
} from "ui/src/modules/helpers";
import { Flex } from "ui/src/styled";
import { ApplicationFormType, ApplicationPage1Document, useUpdateApplicationMutation } from "@gql/gql-types";
import type { ApplicationPage1Query, ApplicationPage1QueryVariables } from "@gql/gql-types";
import { ApplicationFunnelWrapper, Page1 as Page1Impl } from "@/components/application/funnel";
import {
  ApplicationPage1SchemaRefined,
  clearPriceOptionsIfNoneOffered,
  SPORT_OTHER_OPTION_VALUE,
  transformApplicationPage1,
  convertApplicationPage1,
} from "@/components/application/funnel/form";
import type { ApplicationPage1FormValues } from "@/components/application/funnel/form";
import { useReservationUnitList } from "@/hooks";
import { createApolloClient } from "@/modules/apolloClient";
import { getSearchOptions, translateOption } from "@/modules/search";
import { getApplicationRoundPriceOptions, toPriceOptionPkList } from "@/modules/serverUtils";
import { getApplicationPath } from "@/modules/urls";

function Page1({
  application,
  options: optionsOrig,
  priceOptionList,
  offeredPriceOptionPkList,
  sports,
  participantGenders,
}: Pick<
  PropsNarrowed,
  "application" | "options" | "priceOptionList" | "offeredPriceOptionPkList" | "sports" | "participantGenders"
>): React.ReactElement {
  const { t, i18n } = useTranslation();
  const router = useRouter();
  const dislayError = useDisplayError();
  const [mutate, { loading: isSaving }] = useUpdateApplicationMutation();

  const saveAndNavigate = async (values: ApplicationPage1FormValues) => {
    try {
      const input = transformApplicationPage1(values);
      const { data } = await mutate({ variables: { input } });
      const { pk } = data?.updateApplication ?? {};
      if (pk == null) {
        throw new Error("Failed to save application");
      }
      // Await navigation so the UI stays disabled until the route transition completes.
      await router.push(getApplicationPath(pk, "page2"));
    } catch (err) {
      dislayError(err);
    }
  };

  const { applicationRound } = application;
  const resUnitPks = applicationRound.reservationUnits?.map((resUnit) => resUnit.unit?.pk);
  const unitsInApplicationRound = filterNonNullable(uniq(resUnitPks));

  // The values that the sections have now stay options, even when they are archived.
  const sectionList = application.applicationSections ?? [];
  const currentAgeGroupOptionList = filterNonNullable(sectionList.map((section) => section.ageGroup)).map((ageGroup) => ({
    value: ageGroup.pk ?? 0,
    label: `${ageGroup.minimum} - ${ageGroup.maximum ?? ""}`,
  }));
  const sportList = uniqBy(
    filterNonNullable([...sports, ...sectionList.map((section) => section.sport)]),
    (sport) => sport.pk
  );
  const participantGenderList = uniqBy(
    filterNonNullable([...participantGenders, ...sectionList.map((section) => section.participantGender)]),
    (gender) => gender.pk
  );

  const options = {
    ...optionsOrig,
    units: optionsOrig.units.filter((u) => unitsInApplicationRound.includes(u.value)),
    ageGroups: uniqBy([...optionsOrig.ageGroups, ...currentAgeGroupOptionList], (option) => option.value),
  };
  // The reservation units selected on the round page come only from the URL, and they are saved only on submit.
  // Do not keep them in localStorage or similar, because that state goes stale and its bugs are hard to track.
  const { getReservationUnits } = useReservationUnitList(applicationRound);

  const isSportsForm = applicationRound.applicationForm === ApplicationFormType.SportsForm;
  const lang = getLocalizationLang(i18n.language);
  const participantGenderOptions = participantGenderList.map((gender) => ({
    value: gender.pk ?? 0,
    label: getTranslation(gender, "name", lang),
  }));
  const sportsFormOptions = {
    sports: [
      ...sportList.map((sport) => ({ value: sport.pk ?? 0, label: getTranslation(sport, "name", lang) })),
      { value: SPORT_OTHER_OPTION_VALUE, label: t("application:Page1.sportOtherOption") },
    ],
    participantGenders: participantGenderOptions,
    // The query orders the genders by rank, so the first one has the lowest rank.
    // The backend accepts a gender only on the sports form.
    defaultParticipantGender: isSportsForm ? (participantGenderOptions[0]?.value ?? null) : null,
  };

  const begin = parseApiDate(applicationRound.reservationPeriodBeginDate) ?? new Date();
  const end = parseApiDate(applicationRound.reservationPeriodEndDate) ?? new Date();
  // The resolver reads the errors of this form, so TypeScript needs the type here.
  const form: UseFormReturn<ApplicationPage1FormValues> = useForm<ApplicationPage1FormValues>({
    mode: "onChange",
    defaultValues: clearPriceOptionsIfNoneOffered(
      convertApplicationPage1(application, getReservationUnits(), sportsFormOptions.defaultParticipantGender),
      offeredPriceOptionPkList
    ),
    resolver: keepErrorsOnSectionAddOrRemove(
      zodResolver(ApplicationPage1SchemaRefined({ begin, end, isSportsForm }, { offeredPriceOptionPkList })),
      () => form.formState.errors
    ),
  });

  const { handleSubmit, trigger, getValues } = form;

  // Show at once why a section's saved price option is empty: the round no longer offers it.
  useEffect(() => {
    const unofferedFields = (getValues("applicationSections") ?? []).flatMap((section, index) =>
      section?.priceOption != null && !offeredPriceOptionPkList.includes(section.priceOption)
        ? [`applicationSections.${index}.priceOption` as const]
        : []
    );
    if (unofferedFields.length > 0) {
      void trigger(unofferedFields);
    }
  }, [getValues, trigger, offeredPriceOptionPkList]);

  const onSubmit = (values: ApplicationPage1FormValues) => saveAndNavigate(values);

  return (
    <FormProvider {...form}>
      <Flex as="form" noValidate onSubmit={handleSubmit(onSubmit)}>
        <ApplicationFunnelWrapper
          page="page1"
          application={application}
          offeredPriceOptionPkList={offeredPriceOptionPkList}
        >
          <Page1Impl
            applicationRound={applicationRound}
            isSaving={isSaving || form.formState.isSubmitting}
            options={options}
            priceOptionList={priceOptionList}
            sportsFormOptions={sportsFormOptions}
          />
        </ApplicationFunnelWrapper>
      </Flex>
    </FormProvider>
  );
}

/// In the onChange mode, useFieldArray runs the resolver for all sections after a section is added or removed.
/// A new section is empty, so each of its fields then shows an error before the user touches it.
/// RHF already moves the errors of the other sections to their new indexes, so keep the errors as they are.
/// A change in a field and the submit still run the full validation.
function keepErrorsOnSectionAddOrRemove(
  resolver: Resolver<ApplicationPage1FormValues>,
  getErrors: () => FieldErrors<ApplicationPage1FormValues>
): Resolver<ApplicationPage1FormValues> {
  return (values, context, options) => {
    const isSectionAddOrRemove = options.names?.length === 1 && options.names[0] === "applicationSections";
    if (isSectionAddOrRemove) {
      return { values: {}, errors: getErrors() };
    }
    return resolver(values, context, options);
  };
}

type Props = Awaited<ReturnType<typeof getServerSideProps>>["props"];
type PropsNarrowed = Exclude<Props, { notFound: boolean }>;

export async function getServerSideProps(ctx: GetServerSidePropsContext) {
  const { locale, query } = ctx;
  const pk = toNumber(ignoreMaybeArray(query.id));

  if (pk == null) {
    return NOT_FOUND_SSR_VALUE;
  }

  const client = createApolloClient(ctx);
  const { data } = await client.query<ApplicationPage1Query, ApplicationPage1QueryVariables>({
    query: ApplicationPage1Document,
    variables: {
      id: createNodeId("ApplicationNode", pk),
    },
  });
  const { application, sportsAll, participantGendersAll } = data;
  if (application == null) {
    return NOT_FOUND_SSR_VALUE;
  }
  const searchOptionsPromise = getSearchOptions(client, "seasonal", locale ?? "fi");
  const roundPriceOptionListPromise = getApplicationRoundPriceOptions(client, application.applicationRound.pk);

  const [searchOptionsList, roundPriceOptionList] = await Promise.all([
    searchOptionsPromise,
    roundPriceOptionListPromise,
  ]);
  const lang = getLocalizationLang(locale);
  return {
    props: {
      application,
      options: searchOptionsList,
      priceOptionList: roundPriceOptionList.map((priceOption) => translateOption(priceOption, lang)),
      offeredPriceOptionPkList: toPriceOptionPkList(roundPriceOptionList),
      sports: sportsAll ?? [],
      participantGenders: participantGendersAll ?? [],
      ...(await serverSideTranslations(locale ?? "fi")),
    },
  };
}

export default Page1;

export const APPLICATION_PAGE1_QUERY = gql`
  query ApplicationPage1($id: ID!) {
    application(id: $id) {
      ...ApplicationForm
    }
    sportsAll(orderBy: [rankAsc]) {
      id
      pk
      nameFi
      nameEn
      nameSv
    }
    participantGendersAll(orderBy: [rankAsc]) {
      id
      pk
      nameFi
      nameEn
      nameSv
    }
  }
`;
