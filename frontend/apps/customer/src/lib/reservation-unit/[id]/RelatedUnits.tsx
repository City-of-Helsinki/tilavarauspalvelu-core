import React from "react";
import { useMedia } from "react-use";
import { gql } from "@apollo/client";
import { IconArrowRight, IconEuroSign, IconGroup, IconHome } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import { Card } from "ui/src/components";
import { ButtonLikeLink } from "ui/src/components/ButtonLikeLink";
import { breakpoints } from "ui/src/modules/const";
import {
  filterNonNullable,
  getImageSource,
  getLocalizationLang,
  getMainImage,
  getTranslation,
} from "ui/src/modules/helpers";
import { H3 } from "ui/src/styled";
import { useRelatedReservationUnitsQuery } from "@gql/gql-types";
import type { Maybe, RelatedUnitCardFieldsFragment } from "@gql/gql-types";
import { Carousel } from "@/components/Carousel";
import { getPriceSummaryString } from "@/modules/price";
import { getReservationUnitPath } from "@/modules/urls";

type RelatedUnitsProps = Readonly<{
  thisReservationUnitPk: Maybe<number>;
  unitPk: Maybe<number>;
  className?: string;
  style?: React.CSSProperties;
}>;

/// The content is below the fold, so the component fetches its own data.
export function RelatedUnits({
  thisReservationUnitPk,
  unitPk,
  style,
  className,
}: RelatedUnitsProps): React.ReactElement | null {
  const { t } = useTranslation();
  const isMobile = useMedia(`(max-width: ${breakpoints.m})`, false);
  const isWideMobile = useMedia(`(max-width: ${breakpoints.l})`, false);

  const { data } = useRelatedReservationUnitsQuery({
    variables: {
      unit: [unitPk],
    },
    skip: unitPk === 0,
  });
  const relatedReservationUnitList: RelatedUnitCardFieldsFragment[] = filterNonNullable(
    data?.reservationUnits?.edges?.map((n) => n?.node)
  ).filter((n) => n?.pk !== thisReservationUnitPk);

  if (relatedReservationUnitList.length === 0) {
    return null;
  }

  return (
    <div style={style} className={className}>
      <H3 as="h2" id="related-reservation-units">
        {t("reservationUnit:relatedReservationUnits")}
      </H3>
      <Carousel
        slidesToShow={isMobile ? 1 : isWideMobile ? 2 : 3}
        slidesToScroll={isMobile ? 1 : isWideMobile ? 2 : 3}
        shouldWrapAround={false}
        shouldHideCenterControls
        cellSpacing={24}
        frameAriaLabel={t("reservationUnit:relatedReservationUnits")}
      >
        {relatedReservationUnitList.map((ru) => (
          <RelatedUnitCard key={ru.pk} reservationUnit={ru} />
        ))}
      </Carousel>
    </div>
  );
}

function RelatedUnitCard({
  reservationUnit,
}: Readonly<{ reservationUnit: RelatedUnitCardFieldsFragment }>): React.ReactElement {
  const { t, i18n } = useTranslation();
  const lang = getLocalizationLang(i18n.language);

  const name = getTranslation(reservationUnit, "name", lang);
  const unitName = getTranslation(reservationUnit.unit, "name", lang);
  const unitPrice = getPriceSummaryString(t, reservationUnit.priceSummary, lang);
  const reservationUnitTypeName =
    reservationUnit.reservationUnitType != null
      ? getTranslation(reservationUnit.reservationUnitType, "name", lang)
      : undefined;
  const image = getMainImage(reservationUnit);
  const imageSrc = getImageSource(image, "medium");

  const infoList = [];
  if (reservationUnitTypeName) {
    infoList.push({
      key: "reservationUnitType",
      icon: <IconHome />,
      value: reservationUnitTypeName,
    });
  }
  if (reservationUnit.maxPersons) {
    infoList.push({
      key: "maxPersons",
      icon: <IconGroup />,
      value: t("reservationUnitCard:maxPersons", {
        count: reservationUnit.maxPersons,
      }),
    });
  }
  if (unitPrice) {
    infoList.push({
      key: "price",
      icon: <IconEuroSign aria-label={t("prices:reservationUnitPriceLabel")} aria-hidden="false" />,
      value: unitPrice,
    });
  }
  const buttonList = [
    <ButtonLikeLink href={getReservationUnitPath(reservationUnit.pk)} key={reservationUnit.pk ?? 0}>
      {t("common:show")}
      <IconArrowRight />
    </ButtonLikeLink>,
  ];

  return (
    <Card
      variant="vertical"
      key={reservationUnit.pk}
      heading={name ?? ""}
      text={unitName}
      infos={infoList}
      buttons={buttonList}
      imageSrc={imageSrc}
    />
  );
}

export const RELATED_UNIT_CARD_FRAGMENT = gql`
  fragment RelatedUnitCardFields on ReservationUnitNode {
    ...OrderedReservationUnitCard
    reservationUnitType {
      id
      pk
      nameFi
      nameEn
      nameSv
    }
    maxPersons
    ...PriceSummaryFields
  }
`;
