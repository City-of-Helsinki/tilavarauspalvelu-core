import React from "react";
import { gql } from "@apollo/client";
import { useTranslation } from "next-i18next/pages";
import styled from "styled-components";
import { formatDurationRange, formatDateTime, parseValidDateObject } from "ui/src/modules/date-utils";
import { getLocalizationLang } from "ui/src/modules/helpers";
import { H4, Strong } from "ui/src/styled";
import type { ReservationInfoSectionFragment } from "@gql/gql-types";
import { formatNDays } from "@/modules/reservationUnit";

const Subheading = styled(H4).attrs({ as: "h2", $hasNoMargin: true })`
  border-bottom: 1px solid var(--color-black-50);
  padding-bottom: var(--spacing-s);
  margin-bottom: var(--spacing-s);
`;

export const RESERVATION_INFO_CONTAINER_FRAGMENT = gql`
  fragment ReservationInfoSection on ReservationUnitNode {
    id
    reservationBeginsAt
    reservationEndsAt
    reservationsMaxDaysBefore
    reservationsMinDaysBefore
    minReservationDuration
    maxReservationDuration
    maxReservationsPerUser
  }
`;

type NodeT = ReservationInfoSectionFragment;
type ReservationInfoSectionProps = Readonly<{
  reservationUnit: NodeT;
  isReservationUnitReservable: boolean;
}>;

type RervationStatus = "willOpen" | "isOpen" | "hasClosed";
function getStatus(reservationUnit: Pick<NodeT, "reservationBeginsAt" | "reservationEndsAt">): RervationStatus | null {
  const now = new Date();
  const { reservationBeginsAt, reservationEndsAt } = reservationUnit;

  if (reservationEndsAt && new Date(reservationEndsAt) < now) {
    return "hasClosed";
  }

  if (reservationBeginsAt && new Date(reservationBeginsAt) > now) {
    return "willOpen";
  }

  if (reservationEndsAt) {
    return "isOpen";
  }

  return null;
}

export function ReservationInfoSection({
  reservationUnit,
  isReservationUnitReservable,
}: ReservationInfoSectionProps): React.ReactElement | null {
  const { t } = useTranslation();

  if (!isReservationUnitReservable) {
    return null;
  }

  const isReservable =
    reservationUnit.reservationsMaxDaysBefore != null || reservationUnit.reservationsMinDaysBefore != null;

  return (
    <div data-testid="reservation-unit__reservation-info">
      <Subheading>{t("reservationCalendar:reservationInfo")}</Subheading>
      {isReservable && (
        <ReservationMinMaxDaysBefore
          reservationsMaxDaysBefore={reservationUnit.reservationsMaxDaysBefore}
          reservationsMinDaysBefore={reservationUnit.reservationsMinDaysBefore}
        />
      )}
      <ReservationStatus reservationUnit={reservationUnit} />
      <ReservationDuration
        minReservationDuration={reservationUnit.minReservationDuration}
        maxReservationDuration={reservationUnit.maxReservationDuration}
      />
      <ReservationMaxReservationsPerUser maxReservationsPerUser={reservationUnit.maxReservationsPerUser} />
    </div>
  );
}

function ReservationMinMaxDaysBefore(
  props: Readonly<Pick<NodeT, "reservationsMaxDaysBefore" | "reservationsMinDaysBefore">>
) {
  const { t } = useTranslation();
  const maxDaysBefore = props.reservationsMaxDaysBefore ?? 0;
  const minDaysBefore = props.reservationsMinDaysBefore ?? 0;

  return (
    <p>
      {t("reservationUnit:reservationInfoSection.dayLimitPrefix")}{" "}
      {maxDaysBefore > 0 && (
        <Strong>
          {t("reservationUnit:reservationInfoSection.dayLimitMax", {
            days: formatNDays(t, maxDaysBefore),
          })}
        </Strong>
      )}
      {maxDaysBefore > 0 && minDaysBefore > 0 && ` ${t("common:and")} `}
      {minDaysBefore > 0 && (
        <Strong>
          {t("reservationUnit:reservationInfoSection.dayLimitMin", {
            days: minDaysBefore,
          })}
        </Strong>
      )}
      {"."}
    </p>
  );
}

function ReservationDuration({
  minReservationDuration,
  maxReservationDuration,
}: Readonly<Pick<NodeT, "minReservationDuration" | "maxReservationDuration">>): React.ReactElement | null {
  const { t } = useTranslation();

  if (minReservationDuration == null || maxReservationDuration == null) {
    return null;
  }

  const minDuration = minReservationDuration;
  const maxDuration = maxReservationDuration;
  return (
    <p>
      {t("reservationUnit:reservationInfoSection.duration")}{" "}
      <Strong>
        {formatDurationRange({ t, minDuration: { seconds: minDuration }, maxDuration: { seconds: maxDuration } })}
      </Strong>
      {"."}
    </p>
  );
}

function ReservationMaxReservationsPerUser({
  maxReservationsPerUser,
}: Readonly<Pick<NodeT, "maxReservationsPerUser">>): React.ReactElement | null {
  const { t } = useTranslation();
  if (maxReservationsPerUser == null) {
    return null;
  }
  return (
    <p>
      {t("reservationUnit:reservationInfoSection.maxReservationsPerUserPrefix")}{" "}
      <Strong>
        {t("reservationUnit:reservationInfoSection.maxReservationsPerUser", {
          count: maxReservationsPerUser,
        })}
      </Strong>
      {"."}
    </p>
  );
}
function ReservationStatus({
  reservationUnit,
}: Readonly<{
  reservationUnit: Pick<NodeT, "reservationEndsAt" | "reservationBeginsAt">;
}>): React.ReactElement | null {
  const { t, i18n } = useTranslation();
  const locale = getLocalizationLang(i18n.language);
  const reservationStatus = getStatus(reservationUnit);
  if (reservationStatus === "willOpen") {
    const dateTime = formatDateTime(parseValidDateObject(reservationUnit.reservationBeginsAt ?? ""), {
      locale,
      includeWeekday: false,
    });
    return (
      <p>
        <Strong>{t("reservationUnit:reservationInfoSection.willOpen", { dateTime })}</Strong>
      </p>
    );
  }

  if (reservationStatus === "isOpen") {
    const dateTime = formatDateTime(parseValidDateObject(reservationUnit.reservationEndsAt ?? ""), {
      locale,
      includeWeekday: false,
    });
    return (
      <p>
        <Strong>{t("reservationUnit:reservationInfoSection.isOpen", { dateTime })}</Strong>
      </p>
    );
  }

  if (reservationStatus === "hasClosed") {
    const dateTime = formatDateTime(parseValidDateObject(reservationUnit.reservationEndsAt ?? ""), {
      locale,
      includeWeekday: false,
    });
    return (
      <p>
        <Strong>{t("reservationUnit:reservationInfoSection.hasClosed", { dateTime })}</Strong>
      </p>
    );
  }
  return null;
}
