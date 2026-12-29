import React from "react";
import { gql } from "@apollo/client";
import { IconLinkExternal } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import { ButtonLikeLink } from "ui/src/components/ButtonLikeLink";
import { isBrowser } from "ui/src/modules/helpers";
import { AutoGrid } from "ui/src/styled";
import type { OpeningHoursSectionFieldsFragment } from "@gql/gql-types";
import { getOpeningHoursUrl } from "@/modules/urls";
import { EditAccordion } from "./styled";

export function OpeningHoursSection({
  reservationUnit,
  previewUrlPrefix,
}: Readonly<{
  reservationUnit: OpeningHoursSectionFieldsFragment | undefined;
  previewUrlPrefix: string;
}>) {
  const { t } = useTranslation();

  const previewUrl = `${previewUrlPrefix}/${reservationUnit?.pk}?ru=${reservationUnit?.extUuid}#calendar`;
  const previewDisabled = previewUrlPrefix === "" || !reservationUnit?.pk || !reservationUnit?.extUuid;
  const redirectOnErrorUrl = isBrowser ? window.location.href : undefined;
  const editUrl =
    getOpeningHoursUrl(reservationUnit?.pk ?? 0, redirectOnErrorUrl) !== ""
      ? getOpeningHoursUrl(reservationUnit?.pk ?? 0, redirectOnErrorUrl)
      : undefined;

  return (
    <EditAccordion heading={t("reservationUnitEditor:openingHours")}>
      {reservationUnit?.haukiUrl ? (
        <AutoGrid $isCenterAligned>
          <p style={{ gridColumn: "1 / -1" }}>{t("reservationUnitEditor:openingHoursHelperTextHasLink")}</p>
          <ButtonLikeLink
            isExternal
            disabled={!editUrl}
            href={editUrl ?? ""}
            target="_blank"
            fontSize="small"
            rel="noopener noreferrer"
          >
            {t("reservationUnitEditor:openingTimesExternalLink")}
            <IconLinkExternal style={{ marginLeft: "var(--spacing-xs)" }} />
          </ButtonLikeLink>
          <ButtonLikeLink
            isExternal
            disabled={previewDisabled}
            href={previewUrl}
            target="_blank"
            fontSize="small"
            style={{ textWrap: "wrap" }}
          >
            {t("reservationUnitEditor:previewCalendarLink")}
            <IconLinkExternal style={{ marginLeft: "var(--spacing-xs)" }} />
          </ButtonLikeLink>
        </AutoGrid>
      ) : (
        <p>{t("reservationUnitEditor:openingHoursHelperTextNoLink")}</p>
      )}
    </EditAccordion>
  );
}

export const OPENING_HOURS_SECTION_FRAGMENT = gql`
  fragment OpeningHoursSectionFields on ReservationUnitNode {
    id
    pk
    extUuid
    haukiUrl
  }
`;
