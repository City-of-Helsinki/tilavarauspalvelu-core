import React, { useEffect, useState } from "react";
import { gql } from "@apollo/client";
import { useTranslation } from "next-i18next/pages";
import { useRouter } from "next/router";
import styled from "styled-components";
import { NotificationWrapper } from "ui/src/components/NotificationWrapper";
import { isNotFoundError } from "ui/src/modules/apollo/helpers";
import type { ExpectedErrorContext } from "ui/src/modules/apollo/helpers";
import { parseValidDateObject } from "ui/src/modules/date-utils";
import { ReservationStateChoice, useReservationStateLazyQuery } from "@gql/gql-types";
import type { DraftExpiryNotificationFragment } from "@gql/gql-types";
import { getReservationPath, getReservationUnitPath } from "@/modules/urls";

// The browser slows down timers in a background tab. The visibility handler corrects the time when the user comes back.
const TICK_INTERVAL_MS = 10_000;

const BodyText = styled.p`
  margin: 0;
`;

type DraftExpiryNotificationProps = Readonly<{
  reservation: DraftExpiryNotificationFragment;
}>;

/// Shows how many minutes are left before the backend removes the draft reservation.
/// When the user comes back to the tab, it checks that the draft still exists and leaves the page if it does not.
export function DraftExpiryNotification({ reservation }: DraftExpiryNotificationProps): React.ReactElement | null {
  const { t } = useTranslation();
  const now = useCurrentTime();
  useLeavePageWhenDraftIsGone(reservation);

  const expiresAt = parseValidDateObject(reservation.draftExpiresAt);
  // The time is unknown in server-side rendering. Render nothing there, so the client does not get a hydration mismatch.
  if (expiresAt == null || now == null) {
    return null;
  }

  const remainingMinutes = Math.max(Math.ceil((expiresAt.getTime() - now) / 60_000), 0);
  const isExpired = remainingMinutes === 0;

  return (
    <NotificationWrapper
      type={isExpired ? "error" : "alert"}
      centered
      label={t("notification:draftExpiry.title")}
      data-testid="draft-expiry-notification"
    >
      <BodyText>
        {isExpired
          ? t("notification:draftExpiry.expired")
          : t("notification:draftExpiry.body", { count: remainingMinutes })}
      </BodyText>
    </NotificationWrapper>
  );
}

function useCurrentTime(): number | null {
  const [now, setNow] = useState<number | null>(null);

  useEffect(() => {
    const updateNow = () => setNow(Date.now());
    updateNow();
    const interval = setInterval(updateNow, TICK_INTERVAL_MS);
    document.addEventListener("visibilitychange", updateNow);
    return () => {
      clearInterval(interval);
      document.removeEventListener("visibilitychange", updateNow);
    };
  }, []);

  return now;
}

function useLeavePageWhenDraftIsGone(reservation: DraftExpiryNotificationFragment): void {
  const router = useRouter();
  const [fetchReservationState] = useReservationStateLazyQuery({ fetchPolicy: "no-cache" });

  const { id, pk } = reservation;
  const reservationUnitPk = reservation.reservationUnit.pk;

  useEffect(() => {
    const handleVisibilityChange = async () => {
      if (document.visibilityState !== "visible") {
        return;
      }
      const context: ExpectedErrorContext = { expectedErrorCodeList: ["NOT_FOUND"] };
      const { data, error } = await fetchReservationState({ variables: { id }, context });
      const isDraftGone = isNotFoundError(error) || (error == null && data != null && data.reservation == null);
      if (isDraftGone) {
        // The same redirect as in getServerSideProps of the page. The reservation unit page shows an error toast for it.
        const params = new URLSearchParams();
        params.set("invalidReservation", String(pk));
        await router.replace(getReservationUnitPath(reservationUnitPk, params));
        return;
      }
      const state = data?.reservation?.state;
      if (state == null || pk == null) {
        return;
      }
      // The user finished the booking in another tab, or the confirm in this tab is still navigating.
      // Use the same URLs as ReservationStep1, so that a race with its navigation does not drop the notice.
      switch (state) {
        case ReservationStateChoice.Created:
          return;
        // The confirm in this tab goes to the checkout. A reload reaches the reservation page through getServerSideProps.
        case ReservationStateChoice.WaitingForPayment:
          return;
        case ReservationStateChoice.Confirmed:
          await router.replace(getReservationPath(pk, undefined, "confirmed"));
          return;
        case ReservationStateChoice.RequiresHandling:
          await router.replace(getReservationPath(pk, undefined, "requires_handling"));
          return;
        case ReservationStateChoice.Cancelled:
        case ReservationStateChoice.Denied:
          await router.replace(getReservationPath(pk));
          return;
      }
    };
    document.addEventListener("visibilitychange", handleVisibilityChange);
    return () => document.removeEventListener("visibilitychange", handleVisibilityChange);
  }, [fetchReservationState, id, pk, reservationUnitPk, router]);
}

export const DRAFT_EXPIRY_NOTIFICATION_FRAGMENT = gql`
  fragment DraftExpiryNotification on ReservationNode {
    id
    pk
    draftExpiresAt
    reservationUnit {
      id
      pk
    }
  }
`;
