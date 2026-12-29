import React from "react";
import { gql } from "@apollo/client";
import { ButtonVariant, IconArrowRight, IconCross, IconEuroSign, IconLock } from "hds-react";
import { trim } from "lodash-es";
import { useTranslation } from "next-i18next/pages";
import { ButtonLikeLink } from "ui/src/components/ButtonLikeLink";
import { Card } from "ui/src/components/Card";
import { ReservationStatusLabel, OrderStatusLabel } from "ui/src/components/statuses";
import { formatDateTimeRange } from "ui/src/modules/date-utils";
import { capitalize, getImageSource, getLocalizationLang, getTranslation, getMainImage } from "ui/src/modules/helpers";
import { ReservationStateChoice } from "@gql/gql-types";
import type { ReservationCardFragment } from "@gql/gql-types";
import { usePaymentUrl } from "@/hooks/usePaymentUrl";
import { getReservationPriceDisplayFromLines, getReservationPriceString, isDiscountPending } from "@/modules/price";
import { getNormalizedReservationOrderStatus, isReservationCancellable } from "@/modules/reservation";
import { getReservationPath } from "@/modules/urls";

type CardType = "upcoming" | "past" | "cancelled";

type ReservationCardProps = Readonly<{
  reservation: ReservationCardFragment;
  type?: CardType;
}>;

export function ReservationCard({ reservation, type }: ReservationCardProps): React.ReactElement | null {
  const { t, i18n } = useTranslation();

  const reservationUnit = reservation.reservationUnit;
  const link = reservation.pk ? `/reservations/${reservation.pk}` : "";

  const { beginsAt, endsAt } = reservation;
  const timeString = capitalize(
    formatDateTimeRange(new Date(beginsAt), new Date(endsAt), { locale: getLocalizationLang(i18n.language) })
  );

  const lang = getLocalizationLang(i18n.language);
  const paymentUrl = usePaymentUrl(reservation, lang);

  if (!reservationUnit) {
    return null;
  }

  const priceDisplay = getReservationPriceDisplayFromLines(reservation, lang);
  const price = getReservationPriceString(t, priceDisplay, {
    isDiscountRange: isDiscountPending(reservation),
    lang,
  });

  const name = getTranslation(reservationUnit, "name", lang);
  const unitName = getTranslation(reservationUnit.unit, "name", lang);
  const title = trim(`${name}, ${unitName}`, ", ");

  const normalizedOrderStatus = getNormalizedReservationOrderStatus(reservation);

  const image = getMainImage(reservationUnit);
  const imageSrc = getImageSource(image, "medium");
  const tagList = [];
  if (normalizedOrderStatus != null)
    tagList.push(
      <OrderStatusLabel status={normalizedOrderStatus} testId="reservation-card__order-status" key="order-status" />
    );
  tagList.push(
    <ReservationStatusLabel
      data-testid="reservation-card__status"
      state={reservation.state ?? ReservationStateChoice.Created}
      key="status"
    />
  );

  const infoList = [
    {
      key: "price",
      icon: <IconEuroSign aria-label={t("common:price")} aria-hidden="false" />,
      value: price ?? "",
    },
    {
      key: "accessType",
      icon: <IconLock aria-label={t("reservationUnit:accessType")} aria-hidden="false" />,
      value: t(`reservationUnit:accessTypes.${reservation.accessType}`),
    },
  ];

  const buttonList = [];
  if (type === "upcoming" && isReservationCancellable(reservation)) {
    buttonList.push(
      <ButtonLikeLink
        href={getReservationPath(reservation.pk, "cancel")}
        data-testid="reservation-card__button--cancel-reservation"
        key="cancel"
        width="full"
      >
        {t("reservation:cancel.reservationAbbreviated")}
        <IconCross />
      </ButtonLikeLink>
    );
  }
  buttonList.push(
    <ButtonLikeLink href={link} data-testid="reservation-card__button--goto-reservation" key="show" width="full">
      {t("common:show")}
      <IconArrowRight />
    </ButtonLikeLink>
  );

  if (paymentUrl) {
    buttonList.push(
      <ButtonLikeLink
        variant={ButtonVariant.Primary}
        href={paymentUrl}
        data-testid="reservation-card__button--goto-payment"
        key="payment"
        width="full"
        isExternal
      >
        {t("reservation:payReservation")}
        <IconArrowRight />
      </ButtonLikeLink>
    );
  }
  return (
    <Card
      heading={title}
      headingTestId="reservation-card__name"
      headingLevel={2}
      text={timeString}
      textTestId="reservation-card__time"
      imageSrc={imageSrc}
      link={link}
      testId="reservation-card__container"
      tags={tagList}
      infos={infoList}
      buttons={buttonList}
    />
  );
}

export const RESERVATION_CARD_FRAGMENT = gql`
  fragment ReservationCard on ReservationNode {
    pk
    beginsAt
    endsAt
    state
    accessType
    reservationUnit {
      id
      nameFi
      nameSv
      nameEn
      images {
        ...Image
      }
      unit {
        id
        nameFi
        nameSv
        nameEn
      }
    }
    applyingForFreeOfCharge
    ...ReservationPriceLinesFields
    ...ReservationOrderStatus
    ...ReservationPaymentUrl
    ...CanUserCancelReservation
  }
`;
