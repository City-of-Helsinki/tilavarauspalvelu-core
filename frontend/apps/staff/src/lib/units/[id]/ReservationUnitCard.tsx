import React from "react";
import { gql } from "@apollo/client";
import { IconArrowRight, IconLayers, IconHome, IconGroup, IconPen, IconCheck } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import { ButtonLikeLink } from "ui/src/components/ButtonLikeLink";
import { Card } from "ui/src/components/Card";
import { StatusLabel } from "ui/src/components/StatusLabel";
import { getImageSource, getMainImage } from "ui/src/modules/helpers";
import type { ReservationUnitCardFragment } from "@gql/gql-types";
import { getReservationUnitUrl } from "@/modules/urls";

type ReservationUnitCardProps = Readonly<{
  reservationUnit: ReservationUnitCardFragment;
  unitPk: number;
}>;

export function ReservationUnitCard({ reservationUnit, unitPk }: ReservationUnitCardProps): React.ReactElement {
  const { t } = useTranslation();

  const image = getMainImage(reservationUnit);
  const hasPurposes = (reservationUnit.intendedUses.length ?? 0) > 0;
  const link = getReservationUnitUrl(unitPk, reservationUnit.pk);
  const imageSrc = getImageSource(image, "medium");

  const infoList = [];
  if (hasPurposes) {
    infoList.push({
      key: "purposes",
      icon: <IconLayers />,
      value: t("reservationUnitCard:purpose", {
        count: reservationUnit.intendedUses?.length,
      }),
    });
  }
  if (reservationUnit.reservationUnitType) {
    infoList.push({
      key: "reservationUnitType",
      icon: <IconHome />,
      value: reservationUnit.reservationUnitType.nameFi ?? "",
    });
  }
  if (reservationUnit.maxPersons) {
    infoList.push({
      key: "maxPersons",
      icon: <IconGroup />,
      value: `${t("reservationUnit:headings.maxPersons")} ${reservationUnit.maxPersons}`,
    });
  }

  const tagList = [];
  if (reservationUnit.isDraft) {
    tagList.push(
      <StatusLabel type="draft" icon={<IconPen />} key="draft">
        {t("reservationUnitCard:stateDraft")}
      </StatusLabel>
    );
  } else {
    tagList.push(
      <StatusLabel type="success" icon={<IconCheck />} key="success">
        {t("reservationUnitCard:statePublished")}
      </StatusLabel>
    );
  }

  const buttonList = [
    <ButtonLikeLink href={link} key="seeMore">
      {t("common:view")}
      <IconArrowRight />
    </ButtonLikeLink>,
  ];

  return (
    <Card
      heading={reservationUnit.nameFi ?? ""}
      text={t(
        (reservationUnit?.resources?.length || 0) > 1
          ? "reservationUnitCard:spaceAndResource"
          : "reservationUnitCard:spaceOnly"
      )}
      link={link}
      imageSrc={imageSrc}
      infos={infoList}
      tags={tagList}
      buttons={buttonList}
    />
  );
}

export const RESERVATION_UNIT_CARD_FRAGMENT = gql`
  fragment ReservationUnitCard on ReservationUnitNode {
    id
    pk
    nameFi
    maxPersons
    isDraft
    reservationUnitType {
      id
      nameFi
    }
    images {
      ...Image
    }
    intendedUses {
      id
    }
    resources {
      id
    }
  }
`;
