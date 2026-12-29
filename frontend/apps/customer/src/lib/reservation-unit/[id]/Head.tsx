import React from "react";
import { gql } from "@apollo/client";
import { IconClock, IconGroup, IconEuroSign, IconHome, IconSize, IconLock, Tooltip } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import styled from "styled-components";
import type { TFunction } from "next-i18next/pages";
import { Popover } from "ui/src/components/Popover";
import { Sanitize } from "ui/src/components/Sanitize";
import { breakpoints } from "ui/src/modules/const";
import { formatDateRange, formatDateTime, formatDuration, formatDate } from "ui/src/modules/date-utils";
import { capitalize, filterNonNullable, getLocalizationLang, getTranslation } from "ui/src/modules/helpers";
import type { LocalizationLanguages } from "ui/src/modules/urlBuilder";
import { Flex, H1, H3 } from "ui/src/styled";
import { ReservationKind } from "@gql/gql-types";
import type { ReservationUnitHeadFragment } from "@gql/gql-types";
import { IconWithText } from "@/components/IconWithText";
import { getMaterialPriceDescription, getPriceSummaryAmountString, getPriceSummaryString } from "@/modules/price";
import { getReservationUnitAccessPeriods } from "@/modules/reservationUnit";
import { Images } from "./Images";

type HeadProps = Readonly<{
  reservationUnit: ReservationUnitHeadFragment;
  isReservationUnitReservable?: boolean;
  subventionSuffix?: React.ReactElement;
}>;

const NotificationWrapper = styled.div`
  background-color: var(--color-engel-light);
  font-size: var(--fontsize-body-l);
  padding: var(--spacing-s);
  display: inline-block;
`;

type NonReservableNotificationProps = Readonly<{
  reservationUnit: Pick<ReservationUnitHeadFragment, "reservationKind" | "reservationBeginsAt">;
}>;

function formatErrorMessages(
  t: TFunction,
  locale: LocalizationLanguages,
  reservationUnit: NonReservableNotificationProps["reservationUnit"]
): string {
  let returnText = t("reservationUnit:notifications.notReservable");
  if (reservationUnit.reservationKind === ReservationKind.Season) {
    returnText = t("reservationUnit:notifications.onlyRecurring");
  } else if (reservationUnit.reservationBeginsAt != null) {
    const begin = new Date(reservationUnit.reservationBeginsAt);
    if (begin > new Date()) {
      const futureOpeningText = t("reservationUnit:notifications.futureOpening", {
        date: formatDateTime(begin, { t, locale }),
      });
      returnText = futureOpeningText;
    }
  }
  return returnText;
}

function NonReservableNotification({ reservationUnit }: NonReservableNotificationProps) {
  const { t, i18n } = useTranslation();
  const lang = getLocalizationLang(i18n.language);
  const returnText = formatErrorMessages(t, lang, reservationUnit);

  return (
    <NotificationWrapper data-testid="reservation-unit--notification__reservation-start">
      {returnText}
    </NotificationWrapper>
  );
}

const Wrapper = styled.div`
  grid-column: 1 / -1;
  grid-row: 1;

  display: grid;
  gap: var(--spacing-m);
  grid-template-columns: 1fr;
  @media (min-width: ${breakpoints.l}) {
    grid-template-columns: 1fr 1fr;
  }
`;

export function Head({
  reservationUnit,
  isReservationUnitReservable,
  subventionSuffix,
}: HeadProps): React.ReactElement {
  const { i18n } = useTranslation();
  const lang = getLocalizationLang(i18n.language);
  const reservationUnitName = getTranslation(reservationUnit, "name", lang);
  const unitName = getTranslation(reservationUnit.unit, "name", lang);

  return (
    <Wrapper>
      <Flex>
        <H1 $hasNoMargin>{reservationUnitName}</H1>
        <H3 as="h2" $hasNoMargin>
          {unitName}
        </H3>
        <IconList reservationUnit={reservationUnit} subventionSuffix={subventionSuffix} />
        {!isReservationUnitReservable && <NonReservableNotification reservationUnit={reservationUnit} />}
      </Flex>
      <Images images={reservationUnit.images} contextName={reservationUnitName} />
    </Wrapper>
  );
}

const IconListWrapper = styled.div`
  & > div:empty {
    display: none;
  }
  width: 100%;

  font-size: var(--fontsize-body-s);
  display: grid;
  gap: var(--spacing-m) var(--spacing-s);
  grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
`;

const TooltipWrapper = styled.div`
  display: flex;
  width: 100%;
  gap: var(--spacing-xs);
  font-size: var(--fontsize-body-s);
  ul {
    margin: 0;
    padding: 0;
    list-style-type: none;
  }
  li {
    display: flex;
    gap: var(--spacing-2-xs);
    justify-content: space-between;
  }
`;

const MaterialPriceButton = styled.button`
  display: inline;
  background-color: unset;
  border: unset;
  padding: unset;
  font: inherit;
  color: var(--color-black);
  text-decoration: underline;
  cursor: pointer;
`;

// Same look as the HDS tooltip. The reset undoes the browser styles of an open dialog, because Popover places it.
const MaterialPricePanel = styled.dialog`
  position: static;
  inset: auto;
  margin: 0;
  color: inherit;
  max-width: var(--tilavaraus-tooltip-max-width);
  padding: var(--spacing-s);
  border: 1px solid var(--color-coat-of-arms);
  background-color: var(--color-coat-of-arms-light);
  font-size: var(--fontsize-body-s);
  line-height: var(--lineheight-xl);
`;

type UnitPriceProps = Readonly<{
  priceSummary: NonNullable<ReservationUnitHeadFragment["priceSummary"]>;
  subventionSuffix: React.ReactElement | null;
}>;

/// The price of the reservation unit. The word for the material price opens its description.
function UnitPrice({ priceSummary, subventionSuffix }: UnitPriceProps): React.ReactElement {
  const { t, i18n } = useTranslation();
  const lang = getLocalizationLang(i18n.language);
  const materialPriceDescription = getMaterialPriceDescription(priceSummary, lang);
  const materialPricePanelId = React.useId();

  if (materialPriceDescription === "") {
    return (
      <>
        {getPriceSummaryString(t, priceSummary, lang)}
        {subventionSuffix != null && <>: {subventionSuffix}</>}
      </>
    );
  }

  const amountString = getPriceSummaryAmountString(t, priceSummary, lang);
  const materialPriceText = amountString == null ? capitalize(t("prices:materialPrice")) : t("prices:materialPrice");
  return (
    <>
      {amountString != null && `${amountString} + `}
      <Popover
        renderTrigger={(triggerProps, isOpen) => (
          <MaterialPriceButton
            {...triggerProps}
            type="button"
            aria-haspopup="dialog"
            aria-controls={isOpen ? materialPricePanelId : undefined}
          >
            {materialPriceText}
          </MaterialPriceButton>
        )}
      >
        <MaterialPricePanel open id={materialPricePanelId} aria-label={capitalize(t("prices:materialPrice"))}>
          <Sanitize html={materialPriceDescription} />
        </MaterialPricePanel>
      </Popover>
      {/* A colon after the material price link reads wrong. Show the discount link on its own line. */}
      {subventionSuffix != null && (
        <>
          <br />
          {subventionSuffix}
        </>
      )}
    </>
  );
}

function AccessTypeTooltip({
  accessTypes: accessTypeList,
}: Readonly<Pick<ReservationUnitHeadFragment, "accessTypes">>): React.ReactElement {
  const { t } = useTranslation();

  const accessTypeDurationList = getReservationUnitAccessPeriods(accessTypeList);
  return (
    <Tooltip>
      <ul>
        {accessTypeDurationList.map((accessTypeDuration) => (
          <li key={formatDate(accessTypeDuration.beginDate)}>
            <span>
              {t(`reservationUnit:accessTypes.${accessTypeDuration.accessType}`)}
              {": "}
            </span>
            <span>
              {accessTypeDuration.endDate != null
                ? formatDateRange(accessTypeDuration.beginDate, accessTypeDuration.endDate, { includeWeekday: false })
                : t("common:dateGte", { value: formatDate(accessTypeDuration.beginDate) })}
            </span>
          </li>
        ))}
      </ul>
    </Tooltip>
  );
}

function IconList({
  reservationUnit,
  subventionSuffix,
}: Readonly<Pick<HeadProps, "reservationUnit" | "subventionSuffix">>): React.ReactElement {
  const { t, i18n } = useTranslation();
  const lang = getLocalizationLang(i18n.language);
  const minDuration = reservationUnit.minReservationDuration ?? 0;
  const maxDuration = reservationUnit.maxReservationDuration ?? 0;
  const minReservationDuration = formatDuration(t, { seconds: minDuration });
  const maxReservationDuration = formatDuration(t, { seconds: maxDuration });
  const { priceSummary } = reservationUnit;
  const hasSubventionSuffix = priceSummary?.canApplyForDiscount === true && subventionSuffix != null;

  type IconTextType = ReadonlyArray<{
    key: string;
    icon: Readonly<React.ReactElement>;
    text: Readonly<string | React.ReactElement>;
  }>;

  const iconsTextList: IconTextType = filterNonNullable([
    reservationUnit.reservationUnitType != null
      ? {
          key: "reservationUnitType",
          icon: <IconHome size={IconSize.Small} />,
          text: getTranslation(reservationUnit.reservationUnitType, "name", lang),
        }
      : null,
    reservationUnit.maxPersons != null
      ? {
          key: "maxPersons",
          icon: <IconGroup aria-label={t("reservationUnit:maxPersons")} aria-hidden="false" />,
          text: t("reservationUnitCard:personRange", {
            count: reservationUnit.maxPersons,
            value:
              reservationUnit.minPersons !== reservationUnit.maxPersons &&
              reservationUnit.minPersons != null &&
              reservationUnit.minPersons > 1
                ? `${reservationUnit.minPersons} - ${reservationUnit.maxPersons}`
                : reservationUnit.maxPersons,
          }),
        }
      : null,
    reservationUnit.minReservationDuration || reservationUnit.maxReservationDuration
      ? {
          key: "eventDuration",
          icon: <IconClock aria-label={t("reservationCalendar:eventDuration")} aria-hidden="false" />,
          text: t(`reservationCalendar:eventDurationLiteral`, {
            min: minReservationDuration,
            max: maxReservationDuration,
          }),
        }
      : null,
    priceSummary != null
      ? {
          key: "unitPrice",
          icon: <IconEuroSign aria-label={t("prices:reservationUnitPriceLabel")} aria-hidden="false" />,
          text: (
            <UnitPrice priceSummary={priceSummary} subventionSuffix={hasSubventionSuffix ? subventionSuffix : null} />
          ),
        }
      : null,
    reservationUnit.currentAccessType
      ? {
          key: "accessType",
          icon: <IconLock aria-hidden="false" aria-label={t("reservationUnit:accessType")} />,
          text: t(`reservationUnit:accessTypes.${reservationUnit.currentAccessType}`),
        }
      : null,
  ] as const);
  return (
    <IconListWrapper>
      {iconsTextList.map(({ icon, key, text }) => {
        switch (key) {
          case "accessType":
            return (
              <TooltipWrapper key={key}>
                <IconWithText icon={icon} text={text} />
                {reservationUnit.accessTypes.length > 1 && (
                  <AccessTypeTooltip accessTypes={reservationUnit.accessTypes} />
                )}
              </TooltipWrapper>
            );
          default:
            return <IconWithText key={key} icon={icon} text={text} />;
        }
      })}
    </IconListWrapper>
  );
}

export const RESERVATION_UNIT_HEAD_FRAGMENT = gql`
  fragment ReservationUnitHead on ReservationUnitNode {
    id
    reservationKind
    reservationBeginsAt
    nameFi
    nameSv
    nameEn
    unit {
      id
      nameFi
      nameSv
      nameEn
    }
    minReservationDuration
    maxReservationDuration
    maxPersons
    minPersons
    ...PriceSummaryFields
    currentAccessType
    accessTypes(isActiveOrFuture: true, orderBy: [beginDateAsc]) {
      id
      pk
      accessType
      beginDate
    }
    reservationUnitType {
      id
      pk
      nameFi
      nameEn
      nameSv
    }
    images {
      ...Image
    }
  }
`;
