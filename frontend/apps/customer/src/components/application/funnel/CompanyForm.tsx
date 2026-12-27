import React from "react";
import { useFormContext } from "react-hook-form";
import { useTranslation } from "next-i18next/pages";
import { ControlledCheckbox } from "ui/src/components/form";
import { ApplicationFormTextInput } from "@/components/application/funnel/ApplicationFormTextInput";
import type { ApplicationPage3FormValues } from "@/modules/schemas/application";
import { FormSubHeading, PostCodeCityRow } from "@/styled/application";
import { BillingAddress } from "./BillingAddress";
import { OrganisationActiveMembersInput } from "./OrganisationActiveMembersInput";

export function CompanyForm({ isSportsForm }: Readonly<{ isSportsForm: boolean }>): React.ReactElement {
  const { t } = useTranslation();

  const { watch, control } = useFormContext<ApplicationPage3FormValues>();

  const hasBillingAddress = watch("hasBillingAddress");

  return (
    <>
      <ApplicationFormTextInput name="organisationName" label={t("application:Page3.companyName")} />
      <ApplicationFormTextInput name="organisationCoreBusiness" />
      <ApplicationFormTextInput name="organisationIdentifier" />
      {isSportsForm && <OrganisationActiveMembersInput />}
      <FormSubHeading>{t("application:Page3.sectionHeadings.postalAddress")}</FormSubHeading>
      <ApplicationFormTextInput name="organisationStreetAddress" />
      <PostCodeCityRow>
        <ApplicationFormTextInput name="organisationPostCode" />
        <ApplicationFormTextInput name="organisationCity" />
      </PostCodeCityRow>
      <ControlledCheckbox
        control={control}
        label={t("application:Page3.organisationSeparateInvoicingAddress")}
        id="organisation.hasInvoicingAddress"
        name="hasBillingAddress"
      />
      {hasBillingAddress ? <BillingAddress /> : null}
      <ContactPersonSection />
    </>
  );
}

export function ContactPersonSection(): React.ReactElement {
  const { t } = useTranslation();

  return (
    <>
      <FormSubHeading>{t("application:Page3.sectionHeadings.contactInfo")}</FormSubHeading>
      <ApplicationFormTextInput name="contactPersonFirstName" />
      <ApplicationFormTextInput name="contactPersonLastName" />
      <ApplicationFormTextInput name="contactPersonPhoneNumber" />
      <ApplicationFormTextInput name="contactPersonEmail" />
    </>
  );
}
