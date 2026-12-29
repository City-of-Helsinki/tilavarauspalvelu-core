import React, { useRef } from "react";
import { gql } from "@apollo/client";
import { Button, ButtonSize, ButtonVariant } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import { ButtonLikeLink } from "ui/src/components/ButtonLikeLink";
import type { ApprovalButtonsFragment } from "@gql/gql-types";
import { DenyDialog } from "@/components/DenyDialog";
import { useModal } from "@/context/ModalContext";
import {
  isPossibleToApprove,
  isPossibleToDeny,
  isPossibleToEdit,
  isPossibleToReturn,
} from "@/modules/reservationModificationRules";
import { getReservationUrl } from "@/modules/urls";
import { ApproveDialog } from "./ApproveDialog";
import { ReturnToRequiresHandlingDialog } from "./ReturnToRequiresHandlingDialog";

export const APPROVAL_BUTTONS_FRAGMENT = gql`
  fragment ApprovalButtons on ReservationNode {
    id
    state
    endsAt
    ...DenyDialogFields
    ...ApprovalDialogFields
    reservationSeries {
      id
      pk
    }
  }
`;

type ApprovalButtonsProps = Readonly<{
  reservation: ApprovalButtonsFragment;
  isFree: boolean;
  handleClose: () => void;
  handleAccept: () => void;
  areNonEssentialButtonsDisabled?: boolean;
}>;

export function ApprovalButtons({
  isFree,
  reservation,
  handleClose,
  handleAccept,
  areNonEssentialButtonsDisabled,
}: ApprovalButtonsProps) {
  const { setModalContent } = useModal();
  const approvalButtonRef = useRef<HTMLButtonElement>(null);
  const denyButtonRef = useRef<HTMLButtonElement>(null);
  const returnToHandlingButtonRef = useRef<HTMLButtonElement>(null);

  const { t } = useTranslation();

  const { state } = reservation;

  const handleDenyClick = () => {
    setModalContent(
      <DenyDialog
        reservation={reservation}
        onReject={handleAccept}
        onClose={handleClose}
        focusAfterCloseRef={denyButtonRef as React.RefObject<HTMLElement>}
      />
    );
  };

  const handleReturnToHandlingClick = () => {
    setModalContent(
      <ReturnToRequiresHandlingDialog
        reservation={reservation}
        onAccept={handleAccept}
        onClose={handleClose}
        focusAfterCloseRef={returnToHandlingButtonRef as React.RefObject<HTMLElement>}
      />
    );
  };

  const handleApproveClick = () => {
    setModalContent(
      <ApproveDialog
        isFree={isFree}
        reservation={reservation}
        onAccept={handleAccept}
        onClose={handleClose}
        focusAfterCloseRef={approvalButtonRef as React.RefObject<HTMLElement>}
      />
    );
  };

  const endTime = new Date(reservation.endsAt);

  /* Editing a reservation of a series is not implemented */
  const isAllowedToModify = !reservation.reservationSeries && isPossibleToEdit(state, endTime);

  return (
    <>
      {endTime > new Date() && isPossibleToApprove(state, endTime) && (
        <Button
          size={ButtonSize.Small}
          variant={ButtonVariant.Secondary}
          onClick={handleApproveClick}
          data-testid="approval-buttons__approve-button"
          ref={approvalButtonRef}
        >
          {t("reservation:approve")}
        </Button>
      )}
      {isPossibleToDeny(state, endTime) && (
        <Button
          size={ButtonSize.Small}
          variant={ButtonVariant.Secondary}
          onClick={handleDenyClick}
          data-testid="approval-buttons__reject-button"
          ref={denyButtonRef}
        >
          {t("reservation:reject")}
        </Button>
      )}
      {isPossibleToReturn(state, endTime) && (
        <Button
          size={ButtonSize.Small}
          variant={ButtonVariant.Secondary}
          onClick={handleReturnToHandlingClick}
          data-testid="approval-buttons__return-to-handling-button"
          ref={returnToHandlingButtonRef}
        >
          {t("reservation:returnToHandling")}
        </Button>
      )}
      {!areNonEssentialButtonsDisabled && isAllowedToModify && (
        <ButtonLikeLink href={`${getReservationUrl(reservation.pk)}/edit`} data-testid="approval-buttons__edit-link">
          {t("reservation:ApprovalButtons.edit")}
        </ButtonLikeLink>
      )}
    </>
  );
}
