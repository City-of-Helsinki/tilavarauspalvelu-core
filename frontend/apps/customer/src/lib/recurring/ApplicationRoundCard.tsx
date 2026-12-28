import React from "react";
import { gql } from "@apollo/client";
import { isValid } from "date-fns";
import { IconArrowRight, IconLinkExternal } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import type { TFunction } from "next-i18next/pages";
import { getLocalizationLang, getTranslation } from "@ui/modules/helpers";
import { Card } from "ui/src/components";
import { ButtonLikeLink } from "ui/src/components/ButtonLikeLink";
import { formatDateTime, formatDate, parseApiDate } from "ui/src/modules/date-utils";
import type { LocalizationLanguages } from "ui/src/modules/urlBuilder";
import { ApplicationRoundStatusChoice } from "@gql/gql-types";
import type { ApplicationRoundCardFragment } from "@gql/gql-types";
import { getApplicationRoundPath } from "@/modules/urls";

type ApplicationRoundCardProps = Readonly<{
  applicationRound: ApplicationRoundCardFragment;
}>;

function translateRoundDate(
  t: TFunction,
  locale: LocalizationLanguages,
  round: Pick<ApplicationRoundCardFragment, "applicationPeriodBeginsAt" | "applicationPeriodEndsAt" | "status">
) {
  const begin = new Date(round.applicationPeriodBeginsAt);
  const end = new Date(round.applicationPeriodEndsAt);
  if (!isValid(begin) || !isValid(end)) {
    return "";
  }

  switch (round.status) {
    case ApplicationRoundStatusChoice.Upcoming:
      return t("applicationRound:card.pending", {
        opening: formatDateTime(begin, { t, locale }),
      });
    case ApplicationRoundStatusChoice.Open:
      return t("applicationRound:card.open", { until: formatDateTime(end, { t, locale }) });
    case ApplicationRoundStatusChoice.Handled:
    case ApplicationRoundStatusChoice.InAllocation:
    case ApplicationRoundStatusChoice.ResultsSent:
      return t("applicationRound:card.past", {
        closing: formatDateTime(end, { t, locale }),
      });
  }
}

export function ApplicationRoundCard({ applicationRound }: ApplicationRoundCardProps): React.ReactElement {
  const { t, i18n } = useTranslation();
  const lang = getLocalizationLang(i18n.language);

  const name = getTranslation(applicationRound, "name", lang);
  const timeString = translateRoundDate(t, lang, applicationRound);
  const begin = parseApiDate(applicationRound.reservationPeriodBeginDate);
  const end = parseApiDate(applicationRound.reservationPeriodEndDate);
  const reservationPeriodBeginDate = formatDate(begin);
  const reservationPeriodEndDate = formatDate(end);

  const reservationPeriod = t(`applicationRound:card.reservationPeriod`, {
    reservationPeriodBeginDate,
    reservationPeriodEndDate,
  });

  const buttonList = [
    <ButtonLikeLink
      href={getApplicationRoundPath(applicationRound.pk, "criteria")}
      target="_blank"
      key="criteria"
      width="full"
    >
      {t("applicationRound:card.criteria")}
      <IconLinkExternal />
    </ButtonLikeLink>,
  ];

  if (applicationRound.status === ApplicationRoundStatusChoice.Open) {
    buttonList.push(
      <ButtonLikeLink key="button" href={getApplicationRoundPath(applicationRound.pk)} width="full">
        {t("applicationRound:startNewApplication")}
        <IconArrowRight />
      </ButtonLikeLink>
    );
  }

  return (
    <Card heading={name} text={timeString} buttons={buttonList}>
      {reservationPeriod}
    </Card>
  );
}

export const APPLICATION_ROUND_CARD_FRAGMENT = gql`
  fragment ApplicationRoundCard on ApplicationRoundNode {
    id
    pk
    nameFi
    nameEn
    nameSv
    reservationPeriodBeginDate
    reservationPeriodEndDate
    applicationPeriodBeginsAt
    applicationPeriodEndsAt
    status
  }
`;
