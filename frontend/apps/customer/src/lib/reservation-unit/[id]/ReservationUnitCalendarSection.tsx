import React from "react";
import type { UseFormReturn } from "react-hook-form";
import { gql } from "@apollo/client";
import { Notification } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import { getLocalizationLang, getTranslation } from "ui/src/modules/helpers";
import { Flex, H4 } from "ui/src/styled";
import type {
  ReservationQuotaReachedFragment,
  ReservationUnitCalendarSectionFragment,
  ReservationUnitNode,
} from "@gql/gql-types";
import { ReservationTimePicker } from "@/components/reservation";
import type { ReservationTimePickerProps } from "@/components/reservation/ReservationTimePicker";
import { useReservableTimes } from "@/hooks";
import type { PendingReservationFormType } from "@/modules/schemas/reservationUnit";

export function ReservationUnitCalendarSection({
  reservationUnit,
  reservationForm,
  isQuotaReached,
  refreshedQuotaReservationUnit,
  ...rest
}: Readonly<
  {
    reservationUnit: ReservationUnitCalendarSectionFragment;
    reservationForm: UseFormReturn<PendingReservationFormType>;
    isQuotaReached: boolean;
    refreshedQuotaReservationUnit: ReservationQuotaReachedFragment;
  } & Pick<
    ReservationTimePickerProps,
    "startingTimeOptions" | "blockingReservations" | "loginAndSubmitButton" | "submitReservation"
  >
>): React.ReactElement {
  const { t, i18n } = useTranslation();
  const lang = getLocalizationLang(i18n.language);
  const reservableTimeMap = useReservableTimes(reservationUnit);

  return (
    <Flex $gap="m" data-testid="reservation-unit__calendar--wrapper">
      <H4 as="h2" $marginBottom="none">
        {t("reservation:reservationCalendar", {
          title: getTranslation(reservationUnit, "name", lang),
        })}
      </H4>
      <ReservationQuotaReached reservationUnit={refreshedQuotaReservationUnit} />
      <ReservationTimePicker
        reservationUnit={reservationUnit}
        reservationForm={reservationForm}
        reservableTimes={reservableTimeMap}
        isReservationQuotaReached={isQuotaReached}
        {...rest}
      />
    </Flex>
  );
}

export const RESERVATION_UNIT_CALENDAR_SECTION_FRAGMENT = gql`
  fragment ReservationUnitCalendarSection on ReservationUnitNode {
    id
    nameFi
    nameEn
    nameSv
    ...ReservationTimePickerFields
  }
`;

export const RESERVATION_QUOTA_REACHED_FRAGMENT = gql`
  fragment ReservationQuotaReached on ReservationUnitNode {
    id
    maxReservationsPerUser
    numActiveUserReservations
  }
`;

export const RESERVATION_QUOTA_REACHED_QUERY = gql`
  query ReservationQuotaReached($id: ID!) {
    reservationUnit(id: $id) {
      ...ReservationQuotaReached
    }
  }
`;

function ReservationQuotaReached({
  reservationUnit,
}: Readonly<{ reservationUnit: ReservationQuotaReachedFragment }>): React.ReactElement | null {
  const { t } = useTranslation();

  const quotaReached = isReservationQuotaReached(reservationUnit);
  const { maxReservationsPerUser, numActiveUserReservations } = reservationUnit;
  const shouldHide = maxReservationsPerUser == null || numActiveUserReservations === 0;
  if (shouldHide) {
    return null;
  }

  const key = quotaReached ? "full" : "some";
  const label = t(`reservationCalendar:reservationQuota.${key}.title`);
  const text = t(`reservationCalendar:reservationQuota.${key}.text`, {
    count: numActiveUserReservations,
    total: maxReservationsPerUser,
  });

  return (
    <Notification type={quotaReached ? "alert" : "info"} label={label}>
      <span data-testid="reservation-unit--notification__reservation-quota">{text}</span>
    </Notification>
  );
}

export function isReservationQuotaReached(
  reservationUnit: Pick<ReservationUnitNode, "maxReservationsPerUser" | "numActiveUserReservations">
): boolean {
  return (
    reservationUnit.maxReservationsPerUser != null &&
    reservationUnit.numActiveUserReservations >= reservationUnit.maxReservationsPerUser
  );
}
