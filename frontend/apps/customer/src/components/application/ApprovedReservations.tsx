import React, { useState } from "react";
import { useMedia } from "react-use";
import { gql } from "@apollo/client";
import { isBefore } from "date-fns";
import {
  Button,
  ButtonSize,
  ButtonVariant,
  Dialog,
  IconCalendarRecurring,
  IconClock,
  IconCross,
  IconInfoCircle,
  IconLinkExternal,
  IconLocation,
  IconLock,
  IconPen,
  Table,
  Tooltip,
} from "hds-react";
import { useTranslation } from "next-i18next/pages";
import { useSearchParams } from "next/navigation";
import { useRouter } from "next/router";
import styled from "styled-components";
import type { TFunction } from "i18next";
import { IconButton } from "ui/src/components";
import { ButtonLikeLink } from "ui/src/components/ButtonLikeLink";
import { PopupMenu } from "ui/src/components/PopupMenu";
import { Sanitize } from "ui/src/components/Sanitize";
import { StatusLabel } from "ui/src/components/StatusLabel";
import type { StatusLabelType } from "ui/src/components/StatusLabel";
import { breakpoints } from "ui/src/modules/const";
import type { DayT } from "ui/src/modules/const";
import { convertWeekday } from "ui/src/modules/conversion";
import {
  applicationReservationDateTime,
  formatApiDate,
  formatDate,
  formatDateRange,
  parseApiDate,
  setSundayFirst,
} from "ui/src/modules/date-utils";
import {
  filterNonNullable,
  formatApiTimeInterval,
  getLocalizationLang,
  getTranslation,
  sort,
  toNumber,
} from "ui/src/modules/helpers";
import type { LocalizationLanguages } from "ui/src/modules/urlBuilder";
import {
  ButtonContainer,
  CenterSpinner,
  Flex,
  fontBold,
  fontMedium,
  fontRegular,
  H5,
  LinkLikeButton,
} from "ui/src/styled";
import {
  AccessType,
  AccessTypeWithMultivalued,
  ReservationStateChoice,
  useApplicationReservationsQuery,
} from "@gql/gql-types";
import type {
  ApplicationNode,
  ApplicationSectionReservationFragment,
  ApplicationRoundNode,
  ApplicationSectionReservationUnitFragment,
  Maybe,
  PindoraReservationFragment,
  PindoraSectionFragment,
  ReservationUnitAccessTypeNode,
} from "@gql/gql-types";
import { AccordionWithIcons } from "@/components/AccordionWithIcons";
import { getReservationCancellableReason } from "@/modules/reservation";
import type { ReservationCancellableReason } from "@/modules/reservation";
import { getReservationUnitAccessPeriods } from "@/modules/reservationUnit";
import { getApplicationReservationPath, getApplicationSectionPath, getReservationUnitPath } from "@/modules/urls";

const N_RESERVATIONS_TO_SHOW = 20;

type ApplicationT = Pick<ApplicationNode, "id" | "pk">;
type ApplicationRoundT = Pick<ApplicationRoundNode, "reservationPeriodBeginDate" | "reservationPeriodEndDate">;
type ApprovedReservationsProps = Readonly<{
  application: ApplicationT;
  applicationRound: ApplicationRoundT;
}>;

const H3 = styled(H5).attrs({
  as: "h3",
  $hasNoMargin: true,
})`
  ${fontMedium}
`;

export const BREAKPOINT = breakpoints.m;

// A table scrolls horizontally only inside a wrapper, and the HDS Table can not be styled. So the styles are on this div.
// hide-on-desktop hides only the element. $mobileHiddenColumnList hides whole cells,
// because on mobile an empty cell adds an extra gap to the card.
const TableWrapper = styled.div<{ $mobileHiddenColumnList: ReadonlyArray<number> }>`
  /* Mobile uses cards, so no horizontal scroll */
  @media (min-width: ${BREAKPOINT}) {
    /* This requires buttons, or other elements with padding, on every row */
    & tbody > tr > td {
      padding-top: 0;
      padding-bottom: 0;
    }

    & > div {
      overflow-x: auto;

      > table {
        width: max-content;
        min-width: 100%;
      }
    }

    .hide-on-desktop {
      display: none;
    }
  }

  @media (max-width: ${BREAKPOINT}) {
    && table {
      /* border can't be in tr because it can't be styled */
      --border-width: 1px;
      --border-color: var(--color-black-90);
      border-bottom: var(--border-width) solid var(--border-color);

      /* No heading, cards have their own headings */

      & thead {
        display: none;
      }

      /* absolute positioning of status tags */

      & tr {
        position: relative;
      }

      & td {
        padding: calc(var(--spacing-2-xs) / 2) var(--spacing-s);
        border: var(--border-width) solid var(--border-color);
        border-bottom: none;
        border-top: none;

        &:first-child {
          border-top: var(--border-width) solid var(--border-color);
        }

        & [class*="IconButton__"] > span {
          padding: 0;
        }
      }

      /* card padding has to be implemented with tds because we can't style tr */

      & td:first-of-type {
        padding-top: var(--spacing-s);
        font-size: var(--fontsize-heading-xs);
        ${fontMedium}
      }

      /* last-of-type is not enough because we are hiding some rows on mobile */

      & td:last-of-type,
      & td > *.last-on-mobile {
        padding-bottom: var(--spacing-s);
      }

      /* stylelint-disable no-descending-specificity */

      & > thead > tr > th,
      & > tbody > tr > td {
        display: flex;

        &:empty {
          display: none;
        }
      }

      ${({ $mobileHiddenColumnList }) =>
        $mobileHiddenColumnList
          .map((column) => `& > tbody > tr > td:nth-child(${column}) { display: none; }`)
          .join("\n")}

      /* stylelint-enable no-descending-specificity */
    }
  }
`;

const MarginHeader = styled(H3)`
  margin-top: var(--spacing-m);
  margin-bottom: var(--spacing-2-xs);
  @media (min-width: ${breakpoints.m}) {
    margin-top: var(--spacing-l);
    margin-bottom: var(--spacing-s);
  }
`;

// The positions of the columns, counted from 1 as in nth-child.
function getColumnPositionList(columnList: ReadonlyArray<{ key: string }>, keyList: ReadonlyArray<string>): number[] {
  return columnList.flatMap((col, index) => (keyList.includes(col.key) ? [index + 1] : []));
}

function getApplicationSectionReservationUnits(applicationSection: ApplicationSectionT) {
  return filterNonNullable(
    applicationSection.reservationUnitOptions
      .map((x) => x.allocatedTimeSlots)
      .flatMap((x) => x.map((y) => y.reservationSeries?.reservationUnit))
  );
}

function formatApplicationSectionName(applicationSection: ApplicationSectionT, lang: LocalizationLanguages): string {
  const reservationUnitList = getApplicationSectionReservationUnits(applicationSection);
  const firstReservationUnit = reservationUnitList[0];
  if (firstReservationUnit == null) {
    return "-";
  }
  const { unit } = firstReservationUnit;
  const reservationUnitName = getTranslation(firstReservationUnit, "name", lang);
  const unitName = unit != null ? getTranslation(unit, "name", lang) : "";
  return `${reservationUnitName}, ${unitName}`;
}

function getApplicationSectionReservationUnitCount(applicationSection: ApplicationSectionReservationFragment): number {
  return getApplicationSectionReservationUnits(applicationSection).length;
}

function formatNumberOfReservations(t: TFunction, applicationSection: ApplicationSectionReservationFragment): string {
  const reservationList = applicationSection.reservationUnitOptions.flatMap((ruo) =>
    ruo.allocatedTimeSlots.flatMap((ats) => ats.reservationSeries?.reservations ?? [])
  );
  const count = reservationList.length;
  return `${count} ${t("application:view.reservationsTab.reservationCountPostfix")}`;
}

// dayOfTheWeek is stale after the whole series moves, but the series weekdays are updated.
// A series made for an application has only one weekday.
function getSeriesWeekday(
  ats: ApplicationSectionReservationFragment["reservationUnitOptions"][0]["allocatedTimeSlots"][0]
): DayT {
  const { reservationSeries: series, dayOfTheWeek } = ats;
  const weekday = series?.weekdays[0] ?? dayOfTheWeek;
  return convertWeekday(weekday);
}

function formatReservationTimes(t: TFunction, applicationSection: ApplicationSectionReservationFragment): string {
  const atsList = filterNonNullable(
    applicationSection.reservationUnitOptions.flatMap((ruo) => ruo.allocatedTimeSlots.map((a) => a))
  );
  type TimeLabel = {
    day: number;
    label: string;
  };
  const timeList: TimeLabel[] = [];
  for (const ats of atsList) {
    const { reservationSeries: series } = ats;
    if (series == null) {
      continue;
    }
    const day = getSeriesWeekday(ats);
    const time = formatApiTimeInterval(series);
    const dayString = t(`common:weekDay.${setSundayFirst(day)}`);
    timeList.push({ day, label: `${dayString} ${time}` });
  }

  timeList.sort((a, b) => a.day - b.day);
  return timeList.map((x) => x.label).join(" / ") || "-";
}

function accessCodeSafe(pindoraInfo: PindoraSectionFragment | null, t: TFunction) {
  if (!pindoraInfo?.accessCode) {
    return t("reservation:contactSupport");
  }
  return pindoraInfo.accessCode;
}

export function ApprovedReservations({ application, applicationRound }: ApprovedReservationsProps) {
  const { t, i18n } = useTranslation();
  const searchParams = useSearchParams();
  const { data, loading } = useApplicationReservationsQuery({
    variables: {
      id: application.id,
      beginDate: formatApiDate(new Date()) ?? "",
    },
  });
  const { application: applicationWithReservations } = data || {};

  const sectionList = filterNonNullable(
    applicationWithReservations?.applicationSections?.filter((aes) => {
      const slotList = aes.reservationUnitOptions.flatMap((x) => x.allocatedTimeSlots);
      return slotList.length > 0;
    })
  );

  const lang = getLocalizationLang(i18n.language);
  const selectedSection = toNumber(searchParams.get("section"));
  const hasOnlyOneSection = sectionList.length === 1;

  return (
    <Flex>
      {loading && <CenterSpinner />}
      {sectionList.map((aes) => (
        <AccordionWithIcons
          heading={aes.name}
          isInitiallyOpen={hasOnlyOneSection || selectedSection === aes.pk}
          shouldScrollIntoView={selectedSection === aes.pk}
          headingLevel={2}
          icons={[
            {
              icon: <IconCalendarRecurring />,
              text: formatNumberOfReservations(t, aes),
            },
            {
              icon: <IconClock />,
              text: formatReservationTimes(t, aes),
            },
            {
              icon: <IconLocation />,
              text: formatApplicationSectionName(aes, lang),
              textPostfix:
                getApplicationSectionReservationUnitCount(aes) > 1
                  ? `+ ${getApplicationSectionReservationUnitCount(aes) - 1} ${t("application:view:reservationsTab.others")}`
                  : undefined,
            },
          ]}
          key={aes.pk}
        >
          <ApplicationSection
            applicationSection={aes}
            key={aes.pk}
            application={application}
            applicationRound={applicationRound}
          />
        </AccordionWithIcons>
      ))}
    </Flex>
  );
}

type ApplicationSectionT = ApplicationSectionReservationFragment;

const OnlyForMobile = styled.span`
  display: inline;
  @media (min-width: ${BREAKPOINT}) {
    display: none;
  }
`;

const IconTextWrapper = styled.span`
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: var(--spacing-3-xs);

  /* mobile uses icons instead of header text */

  > svg {
    display: inline;
  }

  @media (min-width: ${BREAKPOINT}) {
    > svg {
      display: none;
    }
  }
`;

type ReservationSeriesTableElem = {
  reservationUnit: ApplicationSectionReservationUnitFragment;
  dateOfWeek: string;
  time: string;
  accessType: AccessTypeWithMultivalued | null;
  usedAccessTypes: Readonly<AccessType[]> | null;
  pindoraInfo: PindoraSectionFragment | null;
};

/// Without min-height the table rows are too small on desktop. On mobile the row is a card, and the minimum target size is too much.
const StyledLinkLikeButton = styled(LinkLikeButton)`
  @media (min-width: ${BREAKPOINT}) {
    min-height: var(--tilavaraus-min-target-size);
  }
`;

const TooltipIconWrapper = styled.span`
  display: inline-flex;
  align-items: center;
  gap: var(--spacing-3-xs);

  > div {
    justify-self: center;
  }
`;

function ReservationSeriesTable({
  reservationUnits: reservationUnitList,
  applicationRound,
}: Readonly<{
  reservationUnits: ReservationSeriesTableElem[];
  applicationRound: ApplicationRoundT;
}>) {
  const { t, i18n } = useTranslation();
  type ModalT = ReservationSeriesTableElem["reservationUnit"];
  const [modal, setModal] = useState<ModalT | null>(null);

  const lang = getLocalizationLang(i18n.language);

  const isMobile = useMedia(`(max-width: ${BREAKPOINT})`, false);

  const columnList = [
    {
      key: "reservationUnit",
      headerName: t("application:view.reservationsTab.reservationUnit"),
      isSortable: false,
      transform: (elem: ReservationSeriesTableElem) =>
        createReservationUnitLink({
          reservationUnit: elem.reservationUnit,
          lang,
        }),
    },
    {
      key: "dateOfWeek",
      headerName: t("common:day"),
      isSortable: false,
      transform: ({ dateOfWeek }: ReservationSeriesTableElem) => <IconTextWrapper>{dateOfWeek}</IconTextWrapper>,
    },
    {
      key: "time",
      headerName: t("common:timeLabel"),
      isSortable: false,
      transform: ({ dateOfWeek, time }: ReservationSeriesTableElem) => (
        <IconTextWrapper aria-label={t("common:timeLabel")}>
          <IconClock />
          <OnlyForMobile>{dateOfWeek}</OnlyForMobile>
          {time}
        </IconTextWrapper>
      ),
    },
    {
      key: "accessTypes",
      headerName: t("reservationUnit:accessType"),
      isSortable: false,
      transform: (elem: ReservationSeriesTableElem) => (
        <TooltipIconWrapper>
          {getReservationSeriesAccessText(elem, t)}
          {elem.accessType === AccessTypeWithMultivalued.Multivalued && (
            <Tooltip>{t("application:view.accessTypeWarning")}</Tooltip>
          )}
        </TooltipIconWrapper>
      ),
    },
    {
      key: "helpLink",
      headerName: t("application:view.helpModal.title"),
      transform: ({ reservationUnit }: ReservationSeriesTableElem) => (
        <StyledLinkLikeButton onClick={() => setModal(reservationUnit)}>
          <IconInfoCircle />
          {isMobile ? t("application:view.helpLinkLong") : t("application:view.helpLink")}
        </StyledLinkLikeButton>
      ),
      isSortable: false,
    },
  ];

  const translate = (elem: ModalT | null, field: "name" | "reservationConfirmedInstructions") => {
    if (elem == null) {
      return "";
    }
    return getTranslation(elem, field, lang);
  };

  return (
    <>
      <TableWrapper $mobileHiddenColumnList={getColumnPositionList(columnList, ["dateOfWeek"])}>
        <Table variant="light" indexKey="pk" rows={reservationUnitList} cols={columnList} />
      </TableWrapper>
      <Dialog
        id="reservation-unit-modal-help"
        isOpen={modal != null}
        title={t("application:view.helpModal.title")}
        aria-labelledby="reservation-unit-modal-help-header"
        closeButtonLabelText={t("common:close")}
        close={() => {
          setModal(null);
        }}
      >
        <Dialog.Header
          id="reservation-unit-modal-help-header"
          title={translate(modal, "name")}
          iconStart={<IconInfoCircle />}
        />
        <Dialog.Content id="dialog-content">
          <Sanitize html={translate(modal, "reservationConfirmedInstructions")} />
          {modal?.accessTypes.some((aT: { accessType: AccessType }) => aT.accessType !== AccessType.Unrestricted) && (
            <ReservationUnitAccessTypeList
              accessTypes={modal.accessTypes}
              reservationUnits={reservationUnitList}
              pk={modal?.pk}
              roundReservationBegin={parseApiDate(applicationRound.reservationPeriodBeginDate) ?? new Date()}
              roundReservationEnd={parseApiDate(applicationRound.reservationPeriodEndDate) ?? new Date()}
            />
          )}
        </Dialog.Content>
        <Dialog.ActionButtons>
          <Button onClick={() => setModal(null)}>{t("common:close")}</Button>
        </Dialog.ActionButtons>
      </Dialog>
    </>
  );
}

const ModalAccessInfo = styled.div`
  margin: var(--spacing-m) 0 0;
  padding: var(--spacing-m);
  background-color: var(--color-silver);
`;

const AccessTypeList = styled.ul`
  margin: 0;
  padding: 0;
  list-style-type: none;

  li {
    display: flex;

    span {
      width: 50%;
    }

    &:first-child {
      ${fontBold}
    }
  }
`;

function ReservationUnitAccessTypeList({
  accessTypes: accessTypeList,
  reservationUnits: reservationUnitList,
  pk,
  roundReservationBegin,
  roundReservationEnd,
}: Readonly<{
  accessTypes: Readonly<Array<Pick<ReservationUnitAccessTypeNode, "pk" | "beginDate" | "accessType">>>;
  reservationUnits: ReservationSeriesTableElem[];
  pk: number | null | undefined;
  roundReservationBegin: Date;
  roundReservationEnd: Date;
}>) {
  const { t, i18n } = useTranslation();
  const locale = getLocalizationLang(i18n.language);
  if (!accessTypeList || accessTypeList.length === 0 || !pk) {
    return null;
  }
  const reservationUnit = reservationUnitList.find((rU) => rU.reservationUnit.pk === pk);

  return (
    <ModalAccessInfo>
      <AccessTypeList>
        <li>
          <span>{`${t("reservationUnit:accessType")}:`}</span>
          <span>{`${t("common:validity")}:`}</span>
        </li>
        {getReservationUnitAccessPeriods(accessTypeList)
          .filter(
            (accessTypePeriod) =>
              (!accessTypePeriod.endDate || isBefore(roundReservationBegin, accessTypePeriod.endDate)) &&
              isBefore(accessTypePeriod.beginDate, roundReservationEnd)
          )
          .map((period) => {
            const periodBeginDate = isBefore(period.beginDate, roundReservationBegin)
              ? roundReservationBegin
              : period.beginDate;
            const periodEndDate =
              !period.endDate || isBefore(roundReservationEnd, period.endDate) ? roundReservationEnd : period.endDate;
            return (
              <li key={period.pk}>
                <span>
                  {t(`reservationUnit:accessTypes.${period.accessType}`) +
                    (period.accessType === AccessType.AccessCode && reservationUnit?.pindoraInfo?.accessCode
                      ? ` (${reservationUnit?.pindoraInfo?.accessCode})`
                      : "")}
                </span>
                <span>{formatDateRange(periodBeginDate, periodEndDate, { includeWeekday: false, locale })}</span>
              </li>
            );
          })}
      </AccessTypeList>
    </ModalAccessInfo>
  );
}

function getReservationSeriesAccessText(reservationUnit: ReservationSeriesTableElem, t: TFunction) {
  const { accessType, usedAccessTypes: usedAccessTypeList, pindoraInfo } = reservationUnit;
  if (usedAccessTypeList == null || usedAccessTypeList.length === 0) {
    return "-";
  }

  switch (accessType) {
    case AccessTypeWithMultivalued.Multivalued:
      if (usedAccessTypeList.includes(AccessType.AccessCode)) {
        return `${t("reservationUnit:accessTypes." + AccessType.AccessCode)}: ${accessCodeSafe(pindoraInfo, t)}`;
      }
      return usedAccessTypeList
        .filter((aT) => aT != null && aT !== AccessType.Unrestricted)
        .map((aT) => t(`reservationUnit:accessTypes.${aT}`))
        .join(" / ");
    case AccessTypeWithMultivalued.AccessCode:
      return `${t("reservationUnit:accessTypes." + accessType)}: ${accessCodeSafe(pindoraInfo, t)}`;
    case AccessTypeWithMultivalued.OpenedByStaff:
    case AccessTypeWithMultivalued.PhysicalKey:
    case AccessTypeWithMultivalued.Unrestricted:
    case null:
      return t(`reservationUnit:accessTypes.${accessType}`);
  }
}

type ApprovedReservationStatus = "" | "rejected" | "modified" | "cancelled";
type ReservationsTableElem = {
  date: Date;
  dayOfWeek: string;
  time: string;
  reservationUnit: Omit<
    ApplicationSectionReservationUnitFragment,
    "reservationCancelledInstructionsFi" | "reservationCancelledInstructionsEn" | "reservationCancelledInstructionsSv"
  >;
  accessType?: Maybe<AccessType>;
  accessTypeChanged?: boolean;
  accessCodeTime?: string | null;
  pindoraInfo?: PindoraReservationFragment | null;
  status: ApprovedReservationStatus;
  isCancellableReason: ReservationCancellableReason;
  pk: number;
};

const ReservationUnitLink = styled(IconButton)`
  & span {
    display: inline-flex;
    flex-wrap: wrap;

    text-decoration: underline;
    ${fontRegular}
  }

  /* table hides icons by default, override this behaviour */

  &&& svg {
    display: inline;
  }
`;

function createReservationUnitLink({
  reservationUnit,
  lang,
}: {
  lang: LocalizationLanguages;
  reservationUnit: Pick<
    ApplicationSectionReservationUnitFragment,
    "nameSv" | "nameFi" | "nameEn" | "id" | "pk" | "unit"
  >;
}): React.ReactElement {
  const { pk } = reservationUnit;
  const name = getTranslation(reservationUnit, "name", lang);
  const unit = reservationUnit.unit ? `, ${getTranslation(reservationUnit.unit, "name", lang)}` : "";
  if (pk == null || pk <= 0) {
    return (
      <span>
        {name}
        {unit}
      </span>
    );
  }
  return (
    <ReservationUnitLink
      href={getReservationUnitPath(pk)}
      label={name + unit}
      shouldOpenInNewTab
      icon={<IconLinkExternal />}
    />
  );
}

const StyledStatusLabel = styled(StatusLabel)`
  @media (max-width: ${BREAKPOINT}) {
    position: absolute;
    right: var(--spacing-s);
    top: var(--spacing-s);
  }
`;

function getStatusLabelProps(status: ApprovedReservationStatus): {
  icon: React.ReactElement;
  type: StatusLabelType;
} {
  switch (status) {
    case "cancelled":
      return { icon: <IconCross />, type: "neutral" };
    case "modified":
      return { icon: <IconPen />, type: "neutral" };
    case "rejected":
    case "":
      return { icon: <IconCross />, type: "error" };
  }
}

function ApprovedReservationStatus({
  status,
}: Readonly<{ status: ApprovedReservationStatus }>): React.ReactElement | undefined {
  const { t } = useTranslation();
  if (status === "") {
    return undefined;
  }
  const labelProps = getStatusLabelProps(status);
  return (
    <StyledStatusLabel icon={labelProps.icon} type={labelProps.type}>
      {t(`application:view.reservationsTab.${status}`)}
    </StyledStatusLabel>
  );
}

const StyledTooltip = styled(Tooltip)`
  position: absolute;
  top: 0;
  right: calc(var(--spacing-l) * -1);
`;

function ReservationsTable({
  reservations: reservationList,
  application,
}: Readonly<{
  reservations: ReservationsTableElem[];
  application: Pick<ApplicationT, "pk">;
}>) {
  const { i18n } = useTranslation();
  const { t } = useTranslation();

  const lang = getLocalizationLang(i18n.language);
  const router = useRouter();

  const handleCancel: (pk: number) => Promise<void> = async (pk) => {
    await router.push(getApplicationReservationPath(application.pk, pk));
  };

  const columnList = [
    {
      key: "date",
      headerName: t("common:dateLabel"),
      isSortable: false,
      transform: ({ pk, date, dayOfWeek, isCancellableReason }: ReservationsTableElem) => {
        const isDisabled = isCancellableReason !== "";
        const itemList = [
          {
            name: t("common:cancel"),
            onClick: () => handleCancel(pk),
            disabled: isDisabled,
          },
        ] as const;

        return (
          <Flex $direction="row" $gap="2-xs" $justifyContent="space-between" $width="full">
            <span style={{ position: "relative" }} aria-label={t("common:dateLabel")}>
              <span>{formatDate(date)}</span>
              <OnlyForMobile>
                {/* span removes whitespace */}
                <pre style={{ display: "inline" }}>{" - "}</pre>
                <span>{dayOfWeek}</span>
              </OnlyForMobile>
            </span>
            {!isDisabled && <PopupMenu items={itemList} className="popover-menu-toggle hide-on-desktop" />}
          </Flex>
        );
      },
    },
    {
      key: "dayOfWeek",
      headerName: t("common:day"),
      isSortable: false,
      transform: ({ dayOfWeek }: ReservationsTableElem) => <IconTextWrapper>{dayOfWeek}</IconTextWrapper>,
    },
    {
      key: "time",
      headerName: t("common:timeLabel"),
      isSortable: false,
      transform: ({ dayOfWeek, time, accessCodeTime }: ReservationsTableElem) => (
        <IconTextWrapper aria-label={t("common:timeLabel")}>
          <IconClock />
          <OnlyForMobile>{dayOfWeek}</OnlyForMobile>
          {time}
          {accessCodeTime && time !== accessCodeTime && (
            <StyledTooltip>{`${t("reservation:accessCodeDuration")}: ${accessCodeTime}`}</StyledTooltip>
          )}
        </IconTextWrapper>
      ),
    },
    {
      key: "reservationUnit",
      headerName: t("application:view.reservationsTab.reservationUnit"),
      isSortable: false,
      transform: (elem: ReservationsTableElem) => (
        <IconTextWrapper
          // unless there is an accessType to display this is the last item shown on mobile
          className={elem.accessType == null ? "last-on-mobile" : ""}
          aria-label={t("application:view.reservationsTab.reservationUnit")}
          style={{ maxWidth: "300px" }}
        >
          <IconLocation />
          {createReservationUnitLink({
            reservationUnit: elem.reservationUnit,
            lang,
          })}
        </IconTextWrapper>
      ),
    },
    {
      key: "accessTypes",
      headerName: reservationList.some((r) => r.accessType != null) ? t("reservationUnit:accessType") : "",
      isSortable: false,
      transform: (elem: ReservationsTableElem) => {
        if (elem.accessType == null) {
          return "";
        }
        return (
          <IconTextWrapper className="last-on-mobile">
            <IconLock />
            {t(`reservationUnit:accessTypes.${elem.accessType}`)}
            {elem.accessTypeChanged && <StyledTooltip>{t("reservation:accessTypeChanged")}</StyledTooltip>}
          </IconTextWrapper>
        );
      },
    },
    {
      key: "status",
      headerName: "",
      isSortable: false,
      transform: ({ status }: ReservationsTableElem) => <ApprovedReservationStatus status={status} />,
    },
    {
      key: "cancelButton",
      headerName: "",
      isSortable: false,
      transform: ({ pk, isCancellableReason }: ReservationsTableElem) => (
        <Button
          variant={ButtonVariant.Supplementary}
          size={ButtonSize.Small}
          iconStart={<IconCross />}
          onClick={() => handleCancel(pk)}
          disabled={isCancellableReason !== ""}
          title={
            isCancellableReason === "" ? t("common:cancel") : t(`reservation:modifyTimeReasons.${isCancellableReason}`)
          }
        >
          {t("common:cancel")}
        </Button>
      ),
    },
  ];

  // The first cell shows the day and has the mobile menu, which replaces the cancel button.
  return (
    <TableWrapper $mobileHiddenColumnList={getColumnPositionList(columnList, ["dayOfWeek", "cancelButton"])}>
      <Table variant="light" indexKey="date" rows={reservationList} cols={columnList} />
    </TableWrapper>
  );
}

function getReservationStatusChoice(
  state: ReservationStateChoice | null | undefined,
  { isModified }: Readonly<{ isModified?: boolean }> = {}
): "" | "rejected" | "modified" | "cancelled" {
  switch (state) {
    case ReservationStateChoice.Denied:
      return "rejected";
    case ReservationStateChoice.Cancelled:
      return "cancelled";
    case ReservationStateChoice.Confirmed:
    case ReservationStateChoice.Created:
    case ReservationStateChoice.RequiresHandling:
    case ReservationStateChoice.WaitingForPayment:
    case null:
    case undefined:
      return isModified ? "modified" : "";
  }
}

function getAccessCodeValidThru(pindoraInfo: PindoraReservationFragment | undefined | null) {
  if (!pindoraInfo) {
    return null;
  }
  return {
    beginsAt: pindoraInfo.accessCodeBeginsAt,
    endsAt: pindoraInfo.accessCodeEndsAt,
  };
}

function sectionToreservations(t: TFunction, section: ApplicationSectionReservationFragment): ReservationsTableElem[] {
  const reservationSeries = filterNonNullable(
    section.reservationUnitOptions.flatMap((ruo) =>
      ruo.allocatedTimeSlots.map((ats) =>
        ats.reservationSeries != null
          ? {
              ...ats.reservationSeries,
              allocatedTimeSlot: {
                dayOfTheWeek: ats.dayOfTheWeek,
                beginTime: ats.beginTime,
                endTime: ats.endTime,
              },
            }
          : null
      )
    )
  );

  function getRejected(series: (typeof reservationSeries)[0]): ReservationsTableElem[] {
    return series.rejectedOccurrences.map((res) => {
      const reservation = { beginsAt: res.beginDatetime, endsAt: res.endDatetime };
      const rest = applicationReservationDateTime({ t, reservation });
      return {
        ...rest,
        reservationUnit: series.reservationUnit,
        status: "rejected",
        isCancellableReason: "ALREADY_CANCELLED",
        pk: 0,
      };
    });
  }

  function getReservations(series: (typeof reservationSeries)[0]): ReservationsTableElem[] {
    return series.reservations.map((elem, idx) => {
      const { isModified, ...rest } = applicationReservationDateTime({
        t,
        reservation: elem,
        originalTime: series.allocatedTimeSlot,
      });
      const status = getReservationStatusChoice(elem.state, { isModified });
      const accessTypeChanged = idx !== 0 && elem.accessType !== series.reservations[idx - 1]?.accessType;
      const accessCodeValidThru = getAccessCodeValidThru(elem.pindoraInfo);
      const accessCodeTime =
        accessCodeValidThru != null
          ? applicationReservationDateTime({ t, reservation: accessCodeValidThru }).time
          : null;
      const reservationTableElement: ReservationsTableElem = {
        ...rest,
        reservationUnit: series.reservationUnit,
        status,
        isCancellableReason: getReservationCancellableReason(elem),
        pk: elem.pk ?? 0,
        accessType: elem.accessType,
        accessTypeChanged,
        accessCodeTime,
      };
      return reservationTableElement;
    }) satisfies ReservationsTableElem[];
  }

  const combinedReservationList: ReservationsTableElem[] = [];
  for (const series of reservationSeries) {
    const rejected = getRejected(series);
    const expanded: ReservationsTableElem[] = getReservations(series);
    combinedReservationList.push(...expanded, ...rejected);
  }
  // Sort, because the list joins two lists
  return combinedReservationList.sort((a, b) => a.date.getTime() - b.date.getTime());
}

function sectionToReservationUnits(t: TFunction, section: ApplicationSectionT): ReservationSeriesTableElem[] {
  const reservationUnitsByDay = filterNonNullable(
    section.reservationUnitOptions
      .flatMap((ruo) => ruo.allocatedTimeSlots.map((ats) => ats))
      .map((ats) => {
        const { reservationSeries: series } = ats;
        if (series == null) {
          return null;
        }
        const { reservationUnit } = series;
        return {
          reservationUnit,
          // Monday first for sorting
          day: getSeriesWeekday(ats),
          reservationSeries: series,
          time: formatApiTimeInterval(series),
        };
      })
  );
  return sort(reservationUnitsByDay, (a, b) => a.day - b.day).map((x) => {
    const { reservationUnit, day, time, reservationSeries } = x;
    return {
      reservationUnit,
      // The translations are Sunday first
      dateOfWeek: t(`common:weekDayLong.${setSundayFirst(day)}`),
      time,
      accessType: reservationSeries.accessType,
      usedAccessTypes: filterNonNullable(reservationSeries.usedAccessTypes),
      pindoraInfo: reservationSeries.pindoraInfo,
    };
  });
}

export function AllReservations({
  applicationSection,
  application,
}: Readonly<{
  applicationSection: ApplicationSectionT;
  application: Pick<ApplicationT, "pk">;
}>) {
  const { t } = useTranslation();
  const reservationList = sectionToreservations(t, applicationSection);
  return (
    <>
      <H3 $hasNoMargin>{t("application:view.reservationsTab.reservationsTitle")}</H3>
      <ReservationsTable reservations={reservationList} application={application} />
    </>
  );
}

export function ApplicationSection({
  applicationSection,
  application,
  applicationRound,
}: Readonly<{
  applicationSection: ApplicationSectionT;
  application: Pick<ApplicationT, "pk">;
  applicationRound: ApplicationRoundT;
}>) {
  const { t } = useTranslation();

  const reservationUnitList: ReservationSeriesTableElem[] = sectionToReservationUnits(t, applicationSection);
  const reservationList = sectionToreservations(t, applicationSection)
    // Slice also when the backend returns only 20 of each, so that the total stays at 20
    .slice(0, N_RESERVATIONS_TO_SHOW);
  const hasCancellableReservations = sectionToreservations(t, applicationSection).some(
    (r) => r.isCancellableReason === ""
  );
  return (
    <Flex>
      <div>
        <MarginHeader>{t("application:view.reservationsTab.reservationUnitsTitle")}</MarginHeader>
        <ReservationSeriesTable reservationUnits={reservationUnitList} applicationRound={applicationRound} />
        <MarginHeader>{t("application:view.reservationsTab.reservationsTitle")}</MarginHeader>
        <ReservationsTable reservations={reservationList} application={application} />
      </div>
      <ButtonContainer $justifyContent="center">
        <ButtonLikeLink
          href={getApplicationSectionPath(applicationSection.pk, application.pk)}
          target="_blank"
          rel="noopener noreferrer"
        >
          {t("application:view.reservationsTab.showAllReservations")}
          <IconLinkExternal />
        </ButtonLikeLink>
        <ButtonLikeLink
          href={
            hasCancellableReservations ? getApplicationSectionPath(applicationSection.pk, application.pk, "cancel") : ""
          }
          disabled={!hasCancellableReservations}
          isExternal
        >
          {t("application:view.reservationsTab.cancelApplication")}
          <IconCross />
        </ButtonLikeLink>
      </ButtonContainer>
    </Flex>
  );
}

export const APPLICATION_SECTION_RESERVATION_FRAGMENT = gql`
  fragment ApplicationSectionReservation on ApplicationSectionNode {
    id
    pk
    name
    pindoraInfo {
      ...PindoraSection
    }
    reservationUnitOptions {
      id
      allocatedTimeSlots {
        id
        dayOfTheWeek
        beginTime
        endTime
        reservationSeries {
          id
          pk
          beginTime
          endTime
          weekdays
          accessType
          usedAccessTypes
          pindoraInfo {
            ...PindoraSeries
          }
          reservationUnit {
            ...ApplicationSectionReservationUnit
            reservationConfirmedInstructionsFi
            reservationConfirmedInstructionsEn
            reservationConfirmedInstructionsSv
            unit {
              id
              nameFi
              nameEn
              nameSv
            }
          }
          rejectedOccurrences {
            id
            beginDatetime
            endDatetime
          }
          reservations(orderBy: [beginsAtAsc], beginDate: $beginDate) {
            id
            pk
            endsAt
            state
            ...CanUserCancelReservation
            accessType
            accessCodeIsActive
            pindoraInfo {
              ...PindoraReservation
            }
          }
        }
      }
    }
  }
`;

// A client side query, because the SSR query is already too complex
export const APPLICATION_RESERVATIONS_QUERY = gql`
  query ApplicationReservations($id: ID!, $beginDate: Date!) {
    application(id: $id) {
      id
      pk
      applicationSections {
        ...ApplicationSectionReservation
      }
    }
  }
`;

export const APPLICATION_SECTION_RESERVATION_UNIT_FRAGMENT = gql`
  fragment ApplicationSectionReservationUnit on ReservationUnitNode {
    nameFi
    nameSv
    nameEn
    id
    pk
    unit {
      id
      nameFi
      nameSv
      nameEn
    }
    reservationConfirmedInstructionsFi
    reservationConfirmedInstructionsSv
    reservationConfirmedInstructionsEn
    accessTypes {
      id
      pk
      accessType
      beginDate
    }
    currentAccessType
  }
`;
