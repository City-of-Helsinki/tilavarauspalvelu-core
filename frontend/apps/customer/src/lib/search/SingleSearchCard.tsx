import React from "react";
import { gql } from "@apollo/client";
import { isToday, isTomorrow, isValid } from "date-fns";
import { IconArrowRight, IconEuroSign, IconGroup, IconHome, IconLock, IconSize } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import { useSearchParams } from "next/navigation";
import { Card, Tag } from "ui/src/components/";
import { ButtonLikeLink } from "ui/src/components/ButtonLikeLink";
import { formatDate, formatTime } from "ui/src/modules/date-utils";
import { getImageSource, getLocalizationLang, getTranslation, getMainImage } from "ui/src/modules/helpers";
import type { SingleSearchCardFragment } from "@gql/gql-types";
import { isBrowser } from "@/modules/const";
import { getPriceSummaryString } from "@/modules/price";
import { getReservationUnitPath } from "@/modules/urls";

function StatusTag(
  props: Readonly<Pick<SingleSearchCardFragment, "isClosed" | "firstReservableDatetime">>
): React.ReactElement {
  const { t } = useTranslation();
  const { isClosed, firstReservableDatetime } = props;

  if (isClosed) {
    return <Tag type="error">{t("reservationUnitCard:closed")}</Tag>;
  }

  const availableAt = firstReservableDatetime ? new Date(firstReservableDatetime) : null;
  if (!availableAt || !isValid(availableAt)) {
    return <Tag type="neutral">{t("reservationUnitCard:noTimes")}</Tag>;
  }
  let dayText = formatDate(availableAt);
  if (isToday(availableAt)) {
    dayText = t("common:today");
  } else if (isTomorrow(availableAt)) {
    dayText = t("common:tomorrow");
  }
  const timeText = formatTime(new Date(availableAt));
  const ariaLabel = t("reservationUnitCard:firstAvailableTime");
  return (
    <Tag ariaLabel={ariaLabel} type="success">
      {`${dayText} ${timeText}`}
    </Tag>
  );
}

function useConstructLink(reservationUnit: Pick<SingleSearchCardFragment, "pk">): string {
  const params = useSearchParams();
  const date = params.get("startDate");
  const time = params.get("timeBegin");
  const duration = params.get("duration");

  if (!isBrowser) {
    return "";
  }
  if (reservationUnit.pk == null) {
    return "";
  }

  const linkURL = new URL(getReservationUnitPath(reservationUnit.pk), document.baseURI);
  if (duration != null) linkURL.searchParams.set("duration", duration);
  if (date != null) linkURL.searchParams.set("date", date);
  if (time != null) linkURL.searchParams.set("time", time);

  return linkURL.toString();
}

type SingleSearchCardProps = Readonly<{
  reservationUnit: SingleSearchCardFragment;
}>;

export function SingleSearchCard({ reservationUnit }: SingleSearchCardProps): React.ReactElement {
  const { t, i18n } = useTranslation();
  const lang = getLocalizationLang(i18n.language);
  const name = getTranslation(reservationUnit, "name", lang);

  const link = useConstructLink(reservationUnit);
  const unitName = getTranslation(reservationUnit.unit, "name", lang);

  const unitPrice = getPriceSummaryString(t, reservationUnit.priceSummary, lang);

  const reservationUnitTypeName =
    reservationUnit.reservationUnitType != null
      ? getTranslation(reservationUnit.reservationUnitType, "name", lang)
      : undefined;

  const image = getMainImage(reservationUnit);
  const imageSrc = getImageSource(image, "small");

  const tagList = [
    <StatusTag
      key={`status-tag-${reservationUnit.pk}`}
      isClosed={reservationUnit.isClosed}
      firstReservableDatetime={reservationUnit.firstReservableDatetime}
    />,
  ];

  const infoList = [];
  if (reservationUnitTypeName) {
    infoList.push({
      key: "reservationUnitType",
      icon: <IconHome size={IconSize.Small} />,
      value: reservationUnitTypeName,
    });
  }
  if (unitPrice) {
    infoList.push({
      key: "price",
      icon: <IconEuroSign aria-label={t("prices:reservationUnitPriceLabel")} aria-hidden="false" />,
      value: unitPrice,
    });
  }
  if (reservationUnit.maxPersons) {
    infoList.push({
      key: "maxPersons",
      icon: (
        <IconGroup
          aria-hidden="false"
          aria-label={t("reservationUnitCard:maxPersons", {
            maxPersons: reservationUnit.maxPersons,
          })}
          size={IconSize.Small}
        />
      ),
      value: t("reservationUnitCard:maxPersons", {
        count: reservationUnit.maxPersons,
      }),
    });
  }
  if (reservationUnit.effectiveAccessType) {
    infoList.push({
      key: "accessType",
      icon: <IconLock aria-hidden="false" aria-label={t("reservationUnit:accessType")} size={IconSize.Small} />,
      value: t(`reservationUnit:accessTypes.${reservationUnit.effectiveAccessType}`),
    });
  }

  const buttonList = [
    <ButtonLikeLink href={link} key={link} width="full">
      {t("common:show")}
      <IconArrowRight />
    </ButtonLikeLink>,
  ];

  return (
    <Card
      heading={name ?? ""}
      headingLevel={2}
      text={unitName ?? ""}
      link={link}
      imageSrc={imageSrc}
      tags={tagList}
      infos={infoList}
      buttons={buttonList}
    />
  );
}

// The search query has the variable `$reservableDateStart`. It is set only when the customer picks a date.
export const SINGLE_SEARCH_CARD_FRAGMENT = gql`
  fragment SingleSearchCard on ReservationUnitNode {
    ...RecurringCard
    priceSummary(onDate: $reservableDateStart) {
      isFree
      lowestAmount
      priceUnit
      canApplyForDiscount
      materialPriceDescriptionFi
      materialPriceDescriptionEn
      materialPriceDescriptionSv
    }
    reservationBeginsAt
    reservationEndsAt
    isClosed
    firstReservableDatetime
    currentAccessType
    accessTypes(isActiveOrFuture: true, orderBy: [beginDateAsc]) {
      id
      accessType
    }
  }
`;
