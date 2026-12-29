import React, { useEffect } from "react";
import { FormProvider, useForm, useFormContext } from "react-hook-form";
import type { GetServerSidePropsContext } from "next";
import { gql } from "@apollo/client";
import { zodResolver } from "@hookform/resolvers/zod";
import { Button, ButtonSize, ButtonVariant, IconArrowLeft, IconArrowRight } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import { serverSideTranslations } from "next-i18next/pages/serverSideTranslations";
import { useRouter } from "next/router";
import { NOT_FOUND_SSR_VALUE } from "@ui/modules/const";
import { useDisplayError } from "ui/src/hooks";
import { createNodeId, ignoreMaybeArray, toNumber } from "ui/src/modules/helpers";
import { AutoGrid, ButtonContainer, Flex } from "ui/src/styled";
import {
  ApplicationFormType,
  ApplicationPage3Document,
  ReserveeType,
  useUpdateApplicationMutation,
} from "@gql/gql-types";
import type { ApplicationPage3Query, ApplicationPage3QueryVariables } from "@gql/gql-types";
import {
  ApplicantTypeSelector,
  ApplicationFunnelWrapper,
  CompanyForm,
  IndividualForm,
  OrganisationForm,
} from "@/components/application/funnel/";
import { convertApplicationPage3, transformPage3Application } from "@/components/application/funnel/form";
import { useUnsavedChangesWarning } from "@/hooks";
import { createApolloClient } from "@/modules/apolloClient";
import { ApplicationPage3Schema } from "@/modules/schemas/application";
import type { ApplicationPage3FormValues } from "@/modules/schemas/application";
import { getApplicationRoundPriceOptions, toPriceOptionPkList } from "@/modules/serverUtils";
import { getApplicationPath } from "@/modules/urls";
import { FormSubHeading } from "@/styled/application";

function Page3Form({ isSportsForm }: Readonly<{ isSportsForm: boolean }>): React.ReactElement | null {
  const { watch, unregister, register, setValue } = useFormContext<ApplicationPage3FormValues>();
  const type = watch("applicantType");

  const hasRegistration = watch("isRegisteredAssociation");
  useEffect(() => {
    if (type === ReserveeType.Individual) {
      unregister("organisationName");
      unregister("organisationIdentifier");
      unregister("organisationCoreBusiness");
      unregister("organisationStreetAddress");
      unregister("organisationCity");
      unregister("organisationPostCode");
      register("additionalInformation");
    } else if (type === ReserveeType.Company || hasRegistration) {
      register("organisationIdentifier", { required: true });
      unregister("additionalInformation");
    } else {
      unregister("organisationIdentifier");
      unregister("additionalInformation");
    }
  }, [hasRegistration, type, register, unregister, setValue]);

  const hasBillingAddress = watch("hasBillingAddress");
  useEffect(() => {
    if (!hasBillingAddress) {
      unregister("billingStreetAddress");
      unregister("billingPostCode");
      unregister("billingCity");
    }
  }, [hasBillingAddress, unregister]);

  switch (type) {
    case ReserveeType.Individual:
      return <IndividualForm />;
    case ReserveeType.Nonprofit:
      return <OrganisationForm isSportsForm={isSportsForm} />;
    case ReserveeType.Company:
      return <CompanyForm isSportsForm={isSportsForm} />;
    case undefined:
      return null;
  }
}

function BasicInfoHeading(): React.ReactElement {
  const { t } = useTranslation();
  const { watch } = useFormContext<ApplicationPage3FormValues>();
  const type = watch("applicantType");

  switch (type) {
    case ReserveeType.Individual:
      return <FormSubHeading>{t("application:Page3.sectionHeadings.basicInfoIndividual")}</FormSubHeading>;
    case ReserveeType.Nonprofit:
      return <FormSubHeading>{t("application:Page3.sectionHeadings.basicInfoNonprofit")}</FormSubHeading>;
    case ReserveeType.Company:
      return <FormSubHeading>{t("application:Page3.sectionHeadings.basicInfoCompany")}</FormSubHeading>;
    case undefined:
      return <FormSubHeading>{t("application:Page3.sectionHeadings.basicInfo")}</FormSubHeading>;
  }
}

export default function Page3({
  application,
  offeredPriceOptionPkList,
}: Readonly<Pick<PropsNarrowed, "application" | "offeredPriceOptionPkList">>): React.ReactElement {
  const router = useRouter();
  const isSportsForm = application.applicationRound.applicationForm === ApplicationFormType.SportsForm;

  const form = useForm<ApplicationPage3FormValues>({
    mode: "onChange",
    values: convertApplicationPage3(application, { isSportsForm }),
    resolver: zodResolver(ApplicationPage3Schema),
    reValidateMode: "onChange",
  });

  const { handleSubmit } = form;
  const { isDirty, isSubmitting } = form.formState;
  // Submit saves and then navigates. Do not ask during it.
  useUnsavedChangesWarning(isDirty && !isSubmitting);

  const { t } = useTranslation();
  const [mutate, { loading: isSaving }] = useUpdateApplicationMutation();
  const displayError = useDisplayError();

  const onSubmit = async (values: ApplicationPage3FormValues) => {
    try {
      const input = transformPage3Application(values);
      const { data } = await mutate({ variables: { input } });
      const { pk } = data?.updateApplication ?? {};
      if (pk == null) {
        throw new Error("Failed to save application");
      }
      // Await navigation so the form stays "submitting" until the transition completes.
      await router.push(getApplicationPath(pk, "page4"));
    } catch (err) {
      displayError(err);
    }
  };

  const onPrevious = () => router.push(getApplicationPath(application.pk, "page2"));
  const disableNav = isSubmitting || isSaving;

  return (
    <FormProvider {...form}>
      <ApplicationFunnelWrapper
        page="page3"
        application={application}
        offeredPriceOptionPkList={offeredPriceOptionPkList}
      >
        <Flex as="form" noValidate onSubmit={handleSubmit(onSubmit)} data-testid="application__page3--form">
          <ApplicantTypeSelector />
          <AutoGrid>
            <BasicInfoHeading />
            <Page3Form isSportsForm={isSportsForm} />
          </AutoGrid>
          <ButtonContainer>
            <Button
              variant={ButtonVariant.Secondary}
              iconStart={<IconArrowLeft />}
              size={ButtonSize.Small}
              onClick={onPrevious}
              disabled={disableNav}
            >
              {t("common:prev")}
            </Button>
            <Button
              id="button__application--next"
              iconEnd={<IconArrowRight />}
              size={ButtonSize.Small}
              type="submit"
              disabled={disableNav}
            >
              {t("application:navigation.continue")}
            </Button>
          </ButtonContainer>
        </Flex>
      </ApplicationFunnelWrapper>
    </FormProvider>
  );
}

type ServerSideProps = Awaited<ReturnType<typeof getServerSideProps>>["props"];
type PropsNarrowed = Exclude<ServerSideProps, { notFound: boolean }>;

export async function getServerSideProps(ctx: GetServerSidePropsContext) {
  const { locale, query } = ctx;
  const pk = toNumber(ignoreMaybeArray(query.id));
  if (pk == null || !(pk > 0)) {
    return NOT_FOUND_SSR_VALUE;
  }

  const apolloClient = createApolloClient(ctx);
  const { data } = await apolloClient.query<ApplicationPage3Query, ApplicationPage3QueryVariables>({
    query: ApplicationPage3Document,
    variables: { id: createNodeId("ApplicationNode", pk) },
  });
  const { application } = data;
  if (application == null) {
    return NOT_FOUND_SSR_VALUE;
  }

  const priceOptionList = await getApplicationRoundPriceOptions(apolloClient, application.applicationRound.pk);

  return {
    props: {
      application,
      offeredPriceOptionPkList: toPriceOptionPkList(priceOptionList),
      ...(await serverSideTranslations(locale ?? "fi")),
    },
  };
}

export const APPLICATION_PAGE3_QUERY = gql`
  query ApplicationPage3($id: ID!) {
    application(id: $id) {
      ...ApplicationForm
    }
  }
`;
