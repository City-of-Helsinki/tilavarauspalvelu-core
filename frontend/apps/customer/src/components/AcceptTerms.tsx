import React from "react";
import { useTranslation } from "next-i18next/pages";
import { getLocalizationLang, getTranslation } from "@ui/modules/helpers";
import { Sanitize } from "ui/src/components/Sanitize";
import { TermsBox } from "ui/src/components/TermsBox";
import type { TermsOfUseTextFieldsFragment, Maybe, TermsOfUseFragment } from "@gql/gql-types";

export function AcceptTerms({
  reservationUnit,
  acceptedTerms,
  setIsTermsAccepted,
}: Readonly<{
  reservationUnit: Pick<TermsOfUseFragment, "cancellationTerms" | "paymentTerms" | "serviceSpecificTerms">;
  acceptedTerms: { space: boolean; service: boolean };
  setIsTermsAccepted: (key: "space" | "service", value: boolean) => void;
}>): React.ReactElement {
  const { t } = useTranslation();

  const { cancellationTerms, paymentTerms, serviceSpecificTerms } = reservationUnit;

  const paymentTermsHeading = t(
    `reservationCalendar:heading.${
      cancellationTerms && paymentTerms
        ? "cancellationPaymentTerms"
        : cancellationTerms
          ? "cancellationTerms"
          : "paymentTerms"
    }`
  );
  const paymentTermsAcceptLabel = t(
    `reservationCalendar:label.${
      cancellationTerms && paymentTerms
        ? "termsCancellationPayment"
        : cancellationTerms
          ? "termsCancellation"
          : "termsPayment"
    }`
  );
  const serviceSpecificAcceptLabel = t(
    `reservationCalendar:label.${serviceSpecificTerms ? "termsGeneralSpecific" : "termsGeneral"}`
  );

  return (
    <>
      <TermsBox
        id="cancellation-and-payment-terms"
        heading={paymentTermsHeading}
        body={
          <>
            <SanitizedTerms terms={cancellationTerms} />
            <br />
            <SanitizedTerms terms={paymentTerms} />
          </>
        }
        acceptLabel={paymentTermsAcceptLabel}
        isAccepted={acceptedTerms.service}
        setAccepted={(val) => setIsTermsAccepted("service", val)}
      />
      <TermsBox
        id="generic-and-service-specific-terms"
        heading={t("reservationCalendar:heading.termsOfUse")}
        body={<SanitizedTerms terms={serviceSpecificTerms} shouldReturnEmpty />}
        links={[
          {
            href: "/terms/booking",
            text: t("reservationCalendar:heading.generalTerms"),
          },
        ]}
        acceptLabel={serviceSpecificAcceptLabel}
        isAccepted={acceptedTerms.space}
        setAccepted={(val) => setIsTermsAccepted("space", val)}
      />
    </>
  );
}

function SanitizedTerms({
  terms,
  shouldReturnEmpty,
}: Readonly<{
  terms: Maybe<TermsOfUseTextFieldsFragment> | undefined;
  shouldReturnEmpty?: boolean;
}>): React.ReactElement | null {
  const { i18n } = useTranslation();
  const lang = getLocalizationLang(i18n.language);

  if (terms == null && shouldReturnEmpty) {
    return <span />;
  } else if (terms == null) {
    return null;
  }

  const localTerms = getTranslation(terms, "text", lang);
  return <Sanitize html={localTerms} />;
}
