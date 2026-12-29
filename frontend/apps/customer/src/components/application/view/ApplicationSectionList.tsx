import React from "react";
import { Tooltip } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import { ApplicationSectionStatusLabel } from "ui/src/components/statuses";
import { WEEKDAYS } from "ui/src/modules/const";
import { formatDurationRange, formatDate, parseApiDate, setSundayFirst } from "ui/src/modules/date-utils";
import { filterNonNullable, formatDayTimes, getLocalizationLang, getTranslation } from "ui/src/modules/helpers";
import { NoWrap } from "ui/src/styled";
import { Priority, ApplicationSectionStatusChoice } from "@gql/gql-types";
import type { AgeGroupNode, Maybe, ApplicationViewFragment, SuitableTimeFragment } from "@gql/gql-types";
import type { SuitableTimeRangeFormValues } from "@/modules/schemas/application";
import {
  ApplicationInfoContainer,
  ApplicationSection,
  ApplicationSectionHeader,
  InfoItemContainer,
  InfoItem,
  ScheduleDay,
  RegularText,
} from "@/styled/application";

function ageGroupToString(ageGroup: Maybe<AgeGroupNode> | undefined): string {
  if (!ageGroup) {
    return "";
  }
  return `${ageGroup.minimum} - ${ageGroup.maximum}`;
}

function InfoListItem({ label, value }: Readonly<{ label: string; value: string | React.ReactElement }>) {
  return (
    <li>
      <h4>{`${label}: `}</h4>
      {value}
    </li>
  );
}

type ApplicationT = Pick<ApplicationViewFragment, "applicationSections">;
type SingleApplicationSectionT = NonNullable<NonNullable<ApplicationT["applicationSections"]>[number]>;

function SingleApplicationSection({
  aes,
  primaryTimes: primaryTimeList,
  secondaryTimes: secondaryTimeList,
}: Readonly<{
  aes: SingleApplicationSectionT;
  primaryTimes: Array<Omit<SuitableTimeRangeFormValues, "pk">>;
  secondaryTimes: Array<Omit<SuitableTimeRangeFormValues, "pk">>;
}>) {
  const { t, i18n } = useTranslation();
  const lang = getLocalizationLang(i18n.language);
  const reservationUnitList = filterNonNullable(aes.reservationUnitOptions).map(({ reservationUnit }) => {
    const name = getTranslation(reservationUnit, "name", lang).trim();
    const unitName = getTranslation(reservationUnit.unit, "name", lang).trim();
    return {
      pk: reservationUnit.pk ?? 0,
      name: `${name}, ${unitName}`,
    };
  });
  const shouldShowStatusLabel =
    aes.status === ApplicationSectionStatusChoice.Rejected || aes.status === ApplicationSectionStatusChoice.Handled;

  // The sports data exists only on the sports form. Empty optional fields are not shown.
  const sport = aes.sport != null ? getTranslation(aes.sport, "name", lang) : aes.sportOther;
  const participantGender = aes.participantGender != null ? getTranslation(aes.participantGender, "name", lang) : "";

  const reservationsBegin = formatDate(parseApiDate(aes.reservationsBeginDate));
  const reservationsEnd = formatDate(parseApiDate(aes.reservationsEndDate));
  const duration = formatDurationRange({
    t,
    minDuration: { seconds: aes.reservationMinDuration },
    maxDuration: { seconds: aes.reservationMaxDuration },
  });
  const infoList = [
    {
      key: "numPersons",
      label: t("application:preview.applicationEvent.numPersons"),
      value: <NoWrap>{`${aes.numPersons} ${t("common:peopleSuffixShort")}`}</NoWrap>,
    },
    {
      key: "ageGroup",
      label: t("application:preview.applicationEvent.ageGroup"),
      value: <NoWrap>{`${ageGroupToString(aes.ageGroup)} ${t("common:yearSuffixShort")}`}</NoWrap>,
    },
    {
      key: "duration",
      label: t("application:preview.applicationEvent.duration"),
      value: <NoWrap>{duration}</NoWrap>,
    },
    {
      key: "eventsPerWeek",
      label: t("application:preview.applicationEvent.eventsPerWeek"),
      value: <NoWrap>{`${aes.appliedReservationsPerWeek} ${t("common:amountSuffixShort")}`}</NoWrap>,
    },
    {
      key: "period",
      label: t("application:preview.applicationEvent.period"),
      value: <NoWrap>{`${reservationsBegin} - ${reservationsEnd}`}</NoWrap>,
    },
    {
      key: "purpose",
      label: t("application:preview.applicationEvent.purpose"),
      value: aes.purpose != null ? <span>{getTranslation(aes.purpose, "name", lang)}</span> : null,
    },
    {
      key: "priceOption",
      label: t("application:preview.applicationEvent.priceOption"),
      value: aes.priceOption != null ? <span>{getTranslation(aes.priceOption, "name", lang)}</span> : null,
    },
    {
      key: "participantGender",
      label: t("application:preview.applicationEvent.participantGender"),
      value: participantGender !== "" ? <span>{participantGender}</span> : null,
    },
    {
      key: "sport",
      label: t("application:preview.applicationEvent.sport"),
      value: sport !== "" ? <span>{sport}</span> : null,
    },
    {
      key: "leagueLevel",
      label: t("application:preview.applicationEvent.leagueLevel"),
      value: aes.leagueLevel !== "" ? <span>{aes.leagueLevel}</span> : null,
    },
    {
      key: "multipleReservationsPerDayWish",
      label: t("application:preview.applicationEvent.multipleReservationsPerDayWish"),
      value: aes.multipleReservationsPerDayWish !== "" ? <span>{aes.multipleReservationsPerDayWish}</span> : null,
    },
  ];

  return (
    <ApplicationSection>
      <ApplicationSectionHeader>
        {aes.name}
        {shouldShowStatusLabel && (
          <ApplicationSectionStatusLabel testId="application-section__status" user="customer" status={aes.status} />
        )}
      </ApplicationSectionHeader>
      <ApplicationInfoContainer>
        <InfoItemContainer>
          <InfoItem>
            <h3 className="info-label">{t("application:preview.applicationEvent.applicationInfo")}</h3>
            <ul>
              {infoList.map(({ key, label, value }) =>
                value != null ? <InfoListItem key={key} label={label} value={value} /> : null
              )}
            </ul>
          </InfoItem>
        </InfoItemContainer>
        <InfoItemContainer>
          <InfoItem>
            <h3 className="info-label">{t("application:preview.applicationEvent.appliedSpaces")}</h3>
            <ol>
              {reservationUnitList.map(({ pk, name }) => (
                <li key={pk}>
                  <RegularText>{name}</RegularText>
                </li>
              ))}
            </ol>
          </InfoItem>
        </InfoItemContainer>
        <InfoItemContainer>
          <InfoItem data-testid={`time-selector__preview-${aes.pk}`}>
            <h3 className="info-label">
              <span>{t("application:preview.applicationEvent.schedules")}</span>
              <Tooltip placement="top">{t("application:preview.applicationEvent.scheduleTooltip")}</Tooltip>
            </h3>
            <div>
              <Weekdays primary={primaryTimeList} secondary={secondaryTimeList} />
            </div>
          </InfoItem>
        </InfoItemContainer>
      </ApplicationInfoContainer>
    </ApplicationSection>
  );
}

const filterPrimary = (n: { priority: Priority }) => n.priority === Priority.Primary;
const filterSecondary = (n: { priority: Priority }) => n.priority === Priority.Secondary;

export function ApplicationSectionList({ application }: Readonly<{ application: ApplicationT }>): React.ReactElement {
  const sectionList = filterNonNullable(application.applicationSections);
  return (
    <>
      {sectionList.map((aes) => (
        <SingleApplicationSection
          key={aes.pk}
          aes={aes}
          primaryTimes={aes.suitableTimeRanges.filter(filterPrimary)}
          secondaryTimes={aes.suitableTimeRanges.filter(filterSecondary)}
        />
      ))}
    </>
  );
}

type SchedulesT = Omit<SuitableTimeFragment, "pk" | "id" | "priority">;
function Weekdays({ primary, secondary }: Readonly<{ primary: SchedulesT[]; secondary: SchedulesT[] }>) {
  const { t } = useTranslation();

  return (
    <>
      {WEEKDAYS.map((day) => (
        <ScheduleDay key={day}>
          <span>{t(`common:weekDay.${setSundayFirst(day)}`)}</span>
          <span>{formatDayTimes(primary, day) || "-"}</span>
          <span>{formatDayTimes(secondary, day) ? `(${formatDayTimes(secondary, day)})` : "-"}</span>
        </ScheduleDay>
      ))}
    </>
  );
}
