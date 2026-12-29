import React, { useRef } from "react";
import { Button, ButtonSize, ButtonVariant } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import { ButtonLikeLink } from "ui/src/components/ButtonLikeLink";
import type { ReservationSeriesNode } from "@gql/gql-types";
import { DenyDialogSeries } from "@/components/DenyDialog";
import { useModal } from "@/context/ModalContext";
import { useReservationSeries } from "@/hooks";
import { isPossibleToDeny } from "@/modules/reservationModificationRules";
import { getReservationUrl } from "@/modules/urls";

type ApprovalButtonsRecurringProps = Readonly<{
  reservationSeries: Pick<ReservationSeriesNode, "pk">;
  handleClose: () => void;
  handleAccept: () => void;
  areNonEssentialButtonsDisabled?: boolean;
}>;

// Parts of this are copied from ApprovalButtons.
export function ApprovalButtonsRecurring({
  reservationSeries,
  handleClose,
  handleAccept,
  areNonEssentialButtonsDisabled,
}: ApprovalButtonsRecurringProps): React.ReactElement | null {
  const { setModalContent } = useModal();
  const denyRecurringButtonRef = useRef<HTMLButtonElement>(null);
  const { t } = useTranslation();

  // check if there are any reservations that can be deleted
  const { loading, reservations: reservationList, refetch } = useReservationSeries(reservationSeries.pk ?? undefined);

  const handleReject: () => Promise<void> = async () => {
    await refetch();
    handleAccept();
  };

  const reservationsPossibleToDeny = reservationList.filter((x) => isPossibleToDeny(x.state, new Date(x.beginsAt)));

  const reservation = reservationsPossibleToDeny.find(() => true);
  const handleDenyClick = () => {
    if (reservation == null) {
      return;
    }
    setModalContent(
      <DenyDialogSeries
        initialHandlingDetails={reservation.handlingDetails ?? ""}
        reservationSeries={reservationSeries}
        onReject={handleReject}
        onClose={handleClose}
        title={t("reservation:ApprovalButtons.recurring.DenyDialog.title")}
        focusAfterCloseRef={denyRecurringButtonRef as React.RefObject<HTMLElement>}
      />
    );
  };

  if (loading || reservationsPossibleToDeny.length === 0) {
    return null;
  }

  return (
    <>
      <Button
        size={ButtonSize.Small}
        variant={ButtonVariant.Secondary}
        onClick={handleDenyClick}
        data-testid="approval-buttons-recurring__reject-button"
        ref={denyRecurringButtonRef}
      >
        {t("reservation:ApprovalButtons.recurring.rejectAllButton")}
      </Button>
      {!areNonEssentialButtonsDisabled && (
        <>
          <ButtonLikeLink
            href={`${getReservationUrl(reservation?.pk)}/edit`}
            data-testid="approval-buttons-recurring__edit-link"
          >
            {t("reservation:ApprovalButtons.edit")}
          </ButtonLikeLink>
          <ButtonLikeLink href={`${getReservationUrl(reservation?.pk)}/series`}>
            {t("reservation:ApprovalButtons.editSeriesTime")}
          </ButtonLikeLink>
        </>
      )}
    </>
  );
}
