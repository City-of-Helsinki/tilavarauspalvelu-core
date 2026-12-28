import React from "react";
import { useTranslation } from "next-i18next/pages";
import styled from "styled-components";
import type { CanReservationBeChangedFragment } from "@gql/gql-types";
import { getWhyReservationCantBeChanged, isReservationCancellable } from "@/modules/reservation";

const Reasons = styled.p`
  &:empty {
    display: none;
  }

  color: var(--color-black-70);
`;

export function NotModifiableReason({
  reservation,
}: Readonly<{ reservation: CanReservationBeChangedFragment }>): React.ReactElement | null {
  const { t } = useTranslation();
  const modifyTimeReason = getWhyReservationCantBeChanged(reservation);
  const isCancellationAllowed = isReservationCancellable(reservation);

  if (modifyTimeReason == null) {
    return null;
  }
  return (
    <Reasons>
      {t(`reservation:modifyTimeReasons:${modifyTimeReason}`)}
      {modifyTimeReason === "RESERVATION_MODIFICATION_NOT_ALLOWED" &&
        isCancellationAllowed &&
        ` ${t("reservation:modifyTimeReasons:RESERVATION_MODIFICATION_NOT_ALLOWED_SUFFIX")}`}
    </Reasons>
  );
}
