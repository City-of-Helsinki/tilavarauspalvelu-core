import React, { useEffect } from "react";
import { FormProvider, useForm } from "react-hook-form";
import type { GetServerSidePropsContext } from "next";
import { gql } from "@apollo/client";
import { zodResolver } from "@hookform/resolvers/zod";
import * as Sentry from "@sentry/nextjs";
import { serverSideTranslations } from "next-i18next/pages/serverSideTranslations";
import { useRouter } from "next/router";
import { NOT_FOUND_SSR_VALUE } from "@ui/modules/const";
import { useDisplayError } from "ui/src/hooks";
import { createNodeId, ignoreMaybeArray, toNumber } from "ui/src/modules/helpers";
import { ApplicationPage2Document, useUpdateApplicationMutation } from "@gql/gql-types";
import type { ApplicationPage2Query, ApplicationPage2QueryVariables } from "@gql/gql-types";
import { ApplicationFunnelWrapper, Page2 as Page2Impl } from "@/components/application/funnel";
import {
  transformApplicationPage2,
  convertApplicationPage2,
  getSectionsOpeningHours,
} from "@/components/application/funnel/form";
import { useUnsavedChangesWarning } from "@/hooks";
import { createApolloClient } from "@/modules/apolloClient";
import { ApplicationPage2SchemaRefined } from "@/modules/schemas/application";
import type { ApplicationPage2FormValues } from "@/modules/schemas/application";
import { getApplicationRoundPriceOptions, toPriceOptionPkList } from "@/modules/serverUtils";
import { getApplicationPath } from "@/modules/urls";

function Page2({
  application,
  offeredPriceOptionPkList,
}: Readonly<Pick<PropsNarrowed, "application" | "offeredPriceOptionPkList">>): React.ReactElement {
  const router = useRouter();
  const [mutate] = useUpdateApplicationMutation();
  const displayError = useDisplayError();

  const saveAndNavigate = async (values: ApplicationPage2FormValues) => {
    try {
      // Log to Sentry if not number (should not happen but has happened)
      const isInvalidPk = values.applicationSections.some((section) => typeof (section.pk as unknown) !== "number");
      if (isInvalidPk) {
        const context = {
          level: "error" as const,
          extra: {
            formValues: values,
          },
        };
        Sentry.captureMessage("Invalid type in section pk (not number) in application form", context);
      }
      const input = transformApplicationPage2(values);
      const { data } = await mutate({ variables: { input } });
      const { pk } = data?.updateApplication ?? {};
      if (pk == null) {
        throw new Error("Failed to save application");
      }
      // Await navigation so form "submitting" state covers the full transition.
      await router.push(getApplicationPath(pk, "page3"));
    } catch (err) {
      displayError(err);
    }
  };

  const form = useForm<ApplicationPage2FormValues>({
    mode: "onChange",
    defaultValues: convertApplicationPage2(application),
    // Times outside a section's opening hours (e.g. copied from another section) can't be applied for.
    resolver: zodResolver(
      ApplicationPage2SchemaRefined(getSectionsOpeningHours(application.applicationSections ?? []))
    ),
  });
  // Submit saves and then navigates. Do not ask during it.
  const { isDirty, isSubmitting } = form.formState;
  useUnsavedChangesWarning(isDirty && !isSubmitting);

  useEffect(() => {
    const isInvalidPk = (application.applicationSections ?? []).some((section) => typeof section.pk !== "number");
    if (isInvalidPk) {
      const context = {
        level: "error" as const,
        extra: {
          application,
        },
      };
      Sentry.captureMessage("Invalid type in section pk (not number) in application gql query", context);
    }
  }, [application]);

  return (
    <FormProvider {...form}>
      <ApplicationFunnelWrapper
        page="page2"
        application={application}
        offeredPriceOptionPkList={offeredPriceOptionPkList}
      >
        <Page2Impl application={application} onNext={saveAndNavigate} />
      </ApplicationFunnelWrapper>
    </FormProvider>
  );
}

type ServerSideProps = Awaited<ReturnType<typeof getServerSideProps>>["props"];
type PropsNarrowed = Exclude<ServerSideProps, { notFound: boolean }>;

export async function getServerSideProps(ctx: GetServerSidePropsContext) {
  const { locale, query } = ctx;
  const pk = toNumber(ignoreMaybeArray(query.id));

  if (pk == null) {
    return NOT_FOUND_SSR_VALUE;
  }

  const client = createApolloClient(ctx);
  const { data } = await client.query<ApplicationPage2Query, ApplicationPage2QueryVariables>({
    query: ApplicationPage2Document,
    variables: {
      id: createNodeId("ApplicationNode", pk),
    },
  });
  const { application } = data;
  if (application == null) {
    return NOT_FOUND_SSR_VALUE;
  }

  const priceOptionList = await getApplicationRoundPriceOptions(client, application.applicationRound.pk);

  return {
    props: {
      application,
      offeredPriceOptionPkList: toPriceOptionPkList(priceOptionList),
      ...(await serverSideTranslations(locale ?? "fi")),
    },
  };
}

export default Page2;

export const APPLICATION_PAGE2_QUERY = gql`
  query ApplicationPage2($id: ID!) {
    application(id: $id) {
      ...ApplicationForm
      applicationSections {
        id
        reservationUnitOptions {
          id
          reservationUnit {
            id
            pk
            nameFi
            nameEn
            nameSv
            unit {
              id
              nameFi
              nameEn
              nameSv
            }
            applicationRoundTimeSlots {
              ...TimeSelector
            }
          }
        }
      }
    }
  }
`;
