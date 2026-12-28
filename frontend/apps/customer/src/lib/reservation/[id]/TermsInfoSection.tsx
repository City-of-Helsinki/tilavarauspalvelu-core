import React, { useMemo } from "react";
import { gql } from "@apollo/client";
import { useTranslation } from "next-i18next/pages";
import { getLocalizationLang, getTranslation } from "@ui/modules/helpers";
import { Sanitize } from "ui/src/components/Sanitize";
import type { TermsInfoSectionFragment, TermsOfUseFieldsFragment } from "@gql/gql-types";
import { AccordionWithState as Accordion } from "@/components/Accordion";
import { getReservationPriceDisplayFromLines } from "@/modules/price";

type TermsInfoSectionProps = Readonly<{
  reservation: TermsInfoSectionFragment;
  termsOfUse: Readonly<{ genericTerms: TermsOfUseFieldsFragment | null }>;
}>;

export function TermsInfoSection({ reservation, termsOfUse }: TermsInfoSectionProps) {
  const { t, i18n } = useTranslation();
  const reservationUnit = reservation.reservationUnit;
  const lang = getLocalizationLang(i18n.language);

  const shouldDisplayPricingTerms: boolean = useMemo(() => {
    if (!reservationUnit) {
      return false;
    }
    const isFreeOfCharge = getReservationPriceDisplayFromLines(reservation, lang).total === 0;
    const canApplyForDiscount = reservationUnit.priceSummary?.canApplyForDiscount === true;
    return reservation.applyingForFreeOfCharge || (canApplyForDiscount && !isFreeOfCharge);
  }, [reservation, reservationUnit, lang]);
  const paymentTermsContent =
    reservationUnit.paymentTerms != null ? getTranslation(reservationUnit.paymentTerms, "text", lang) : undefined;
  const cancellationTermsContent =
    reservationUnit.cancellationTerms != null
      ? getTranslation(reservationUnit.cancellationTerms, "text", lang)
      : undefined;
  const pricingTermsContent =
    reservationUnit.pricingTerms != null ? getTranslation(reservationUnit.pricingTerms, "text", lang) : undefined;
  const serviceSpecificTermsContent =
    reservationUnit.serviceSpecificTerms != null
      ? getTranslation(reservationUnit.serviceSpecificTerms, "text", lang)
      : undefined;

  return (
    <div>
      {(paymentTermsContent || cancellationTermsContent) && (
        <Accordion
          heading={t(`reservationUnit:${paymentTermsContent ? "paymentAndCancellationTerms" : "cancellationTerms"}`)}
          data-testid="reservation__payment-and-cancellation-terms"
        >
          {paymentTermsContent && <Sanitize html={paymentTermsContent} />}
          {cancellationTermsContent && <Sanitize html={cancellationTermsContent} />}
        </Accordion>
      )}
      {shouldDisplayPricingTerms && pricingTermsContent && (
        <Accordion heading={t("reservationUnit:pricingTerms")} data-testid="reservation__pricing-terms">
          <Sanitize html={pricingTermsContent} />
        </Accordion>
      )}
      <Accordion heading={t("reservationUnit:termsOfUse")} data-testid="reservation__terms-of-use">
        {serviceSpecificTermsContent && <Sanitize html={serviceSpecificTermsContent} />}
        {termsOfUse?.genericTerms != null && <Sanitize html={getTranslation(termsOfUse.genericTerms, "text", lang)} />}
      </Accordion>
    </div>
  );
}

export const TERMS_INFO_SECTION_FRAGMENT = gql`
  fragment TermsInfoSection on ReservationNode {
    id
    applyingForFreeOfCharge
    ...ReservationPriceLinesFields
    reservationUnit {
      id
      ...PriceSummaryFields
      ...TermsOfUse
    }
  }
`;
