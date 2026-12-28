import React, { useMemo } from "react";
import { gql } from "@apollo/client";
import { differenceInMinutes } from "date-fns";
import { useTranslation } from "next-i18next/pages";
import styled from "styled-components";
import { Card } from "@ui/components";
import { formatters as getFormatters } from "@ui/index";
import { breakpoints } from "@ui/modules/const";
import { formatDateTimeRange, formatDuration } from "@ui/modules/date-utils";
import {
  createNodeId,
  capitalize,
  getImageSource,
  getLocalizationLang,
  getTranslation,
  getMainImage,
} from "@ui/modules/helpers";
import { Flex, fontMedium, Strong } from "@ui/styled";
import { AccessType, ReservationStateChoice, useAccessCodeQuery } from "@gql/gql-types";
import type { ReservationInfoCardFragment, ReservationPriceCalculationFieldsFragment } from "@gql/gql-types";
import {
  getMaterialPriceSuffix,
  getPriceLineStringList,
  getReservationPriceDisplay,
  getReservationPriceDisplayFromLines,
  getReservationPriceString,
  getReservationTotalString,
  isDiscountPending,
} from "@/modules/price";
import { getReservationUnitPath } from "@/modules/urls";

const InfoCard = styled(Card)`
  && h2 {
    margin: 0;
    color: var(--color-black-90);
    font-size: var(--fontsize-heading-s);
    ${fontMedium};
    text-decoration: underline;
    text-underline-offset: 4px;
    @media (min-width: ${breakpoints.s}) {
      font-size: var(--fontsize-heading-m);
    }
  }
  [class*="Card__ImageWrapper"],
  img {
    height: 291px;
    max-height: 291px;
  }
  .card-with-image {
    gap: var(--spacing-xs);
  }
`;

const Subheading = styled.p`
  margin: 0;
`;

type ReservationInfoCardProps = Readonly<{
  reservation: ReservationInfoCardFragment;
  /// The price calculated by the backend for the time of the reservation.
  /// Without it, the card shows the price lines of the reservation.
  reservationPrice?: ReservationPriceCalculationFieldsFragment | null;
  /// Show the price as a range from 0, because the customer applies for a discount
  isDiscountRange?: boolean;
  // Background color of the card
  bgColor?: "gold" | "silver";
  // Hide the reservation unit image
  disableImage?: boolean;
  className?: string;
  style?: React.CSSProperties;
}>;

export function ReservationInfoCard({
  reservation,
  bgColor = "silver",
  reservationPrice,
  isDiscountRange,
  disableImage = false,
  className,
  style,
}: ReservationInfoCardProps): React.ReactElement | null {
  const { t, i18n } = useTranslation();
  const reservationUnit = reservation.reservationUnit;
  const { data: accessCodeData } = useAccessCodeQuery({
    skip: !reservation || reservation.accessType !== AccessType.AccessCode,
    variables: {
      id: createNodeId("ReservationNode", reservation.pk ?? 0),
    },
  });
  const { accessCode } = accessCodeData?.reservation?.pindoraInfo ?? {};
  const shouldDisplayAccessCode = accessCodeData?.reservation?.pindoraInfo?.accessCodeIsActive;

  const { beginsAt, endsAt } = reservation || {};
  // NOTE can be removed after this has been refactored not to be used for PendingReservation

  const timeString = capitalize(
    formatDateTimeRange(new Date(beginsAt), new Date(endsAt), {
      locale: getLocalizationLang(i18n.language),
      includeWeekday: true,
    })
  );

  const formatters = useMemo(() => getFormatters(i18n.language), [i18n.language]);

  if (!reservation || !reservationUnit) {
    return null;
  }

  const duration = differenceInMinutes(new Date(endsAt), new Date(beginsAt));
  const lang = getLocalizationLang(i18n.language);
  const priceDisplay =
    reservationPrice != null
      ? getReservationPriceDisplay(reservationPrice, lang)
      : getReservationPriceDisplayFromLines(reservation, lang);
  const isPriceRange = isDiscountRange ?? isDiscountPending(reservation);
  const priceLineList = getPriceLineStringList(priceDisplay, lang);
  const taxPercentage = priceDisplay.total > 0 ? priceDisplay.taxPercentage : null;
  // The tax is for the reservation price, so it comes before the material price
  const price =
    taxPercentage != null
      ? getReservationTotalString(priceDisplay, { isDiscountRange: isPriceRange, lang })
      : getReservationPriceString(t, priceDisplay, { isDiscountRange: isPriceRange, lang });
  const materialPriceSuffix = taxPercentage != null && priceDisplay.hasMaterialPrice ? getMaterialPriceSuffix(t) : "";

  const { state } = reservation;

  const showReservationNumber = state != null && state !== ReservationStateChoice.Created;

  const name = getTranslation(reservationUnit, "name", lang);
  const img = getMainImage(reservationUnit);
  const imgSrc = getImageSource(img, "medium");

  const unitName = reservationUnit.unit != null ? getTranslation(reservationUnit.unit, "name", lang) : "-";

  return (
    <InfoCard
      variant="vertical"
      backgroundColor={bgColor === "gold" ? "var(--color-gold-light)" : "var(--color-silver-light)"}
      className={className}
      style={{ ...style, height: "auto" }}
      imageSrc={!disableImage ? imgSrc : undefined}
      imageAlt={!disableImage ? name : undefined}
      heading={name}
      headingLevel={2}
      link={getReservationUnitPath(reservationUnit.pk)}
    >
      <Flex data-testid="reservation__reservation-info-card__content" $gap="xs">
        {showReservationNumber && (
          <Subheading>
            {t("reservation:reservationNumber")}:{" "}
            <span data-testid="reservation__reservation-info-card__reservationNumber">{reservation.pk ?? "-"}</span>
          </Subheading>
        )}
        <Subheading>{unitName}</Subheading>
        <div data-testid="reservation__reservation-info-card__duration">
          <Strong>
            {capitalize(timeString)}, {formatDuration(t, { minutes: duration })}
          </Strong>
        </div>
        <div data-testid="reservation__reservation-info-card__price">
          {t("common:price")}: <Strong>{price}</Strong>{" "}
          {taxPercentage != null &&
            `(${t("common:inclTax", {
              taxPercentage: formatters.strippedDecimal?.format(taxPercentage),
            })})`}
          {materialPriceSuffix !== "" && <Strong>{materialPriceSuffix}</Strong>}
          {priceLineList.map((priceLine, index) => (
            // oxlint-disable-next-line react/no-array-index-key -- two lines can have the same text, and the list never changes order
            <div key={index}>{priceLine}</div>
          ))}
        </div>
        {reservation.accessType !== AccessType.Unrestricted && (
          <div data-testid="reservation__reservation-info-card__accessType">
            {!shouldDisplayAccessCode && `${t("reservationUnit:accessType")}: `}
            {t(`reservationUnit:accessTypes.${reservation.accessType}`)}
            {shouldDisplayAccessCode && accessCode && `: ${accessCode}`}
          </div>
        )}
      </Flex>
    </InfoCard>
  );
}

export const RESERVATION_INFO_CARD_FRAGMENT = gql`
  fragment ReservationInfoCard on ReservationNode {
    id
    pk
    beginsAt
    endsAt
    applyingForFreeOfCharge
    ...ReservationPriceLinesFields
    state
    accessType
    pindoraInfo {
      accessCode
    }
    reservationUnit {
      id
      pk
      nameFi
      nameEn
      nameSv
      images {
        ...Image
      }
      unit {
        id
        nameFi
        nameEn
        nameSv
      }
    }
  }
`;
