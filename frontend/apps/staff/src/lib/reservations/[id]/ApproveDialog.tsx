import React, { useState } from "react";
import { gql } from "@apollo/client";
import { Button, ButtonVariant, Checkbox, Dialog, Notification, TextArea } from "hds-react";
import { trim } from "lodash-es";
import { useTranslation } from "next-i18next/pages";
import styled from "styled-components";
import { DecimalInput } from "ui/src/components/form";
import { successToast } from "ui/src/components/toast";
import { useDisplayError } from "ui/src/hooks";
import { hasAtMostDecimals, toNumber } from "ui/src/modules/helpers";
import { Flex } from "ui/src/styled";
import { useApproveReservationMutation } from "@gql/gql-types";
import type { ApprovalDialogFieldsFragment, ReservationApproveMutationInput } from "@gql/gql-types";
import { useModal } from "@/context/ModalContext";
import { getReservationPriceDetails } from "@/modules/reservation";

const Label = styled.p`
  color: var(--color-black-70);
`;

const Content = styled.p`
  font-size: var(--fontsize-body-l);
`;

const ActionButtons = styled(Dialog.ActionButtons)`
  justify-content: end;
`;

type ApproveDialogProps = Readonly<{
  reservation: ApprovalDialogFieldsFragment;
  onClose: () => void;
  onAccept: () => void;
  isFree?: boolean;
  focusAfterCloseRef?: React.RefObject<HTMLElement>;
}>;

const DialogContent = ({ reservation, onClose, onAccept }: ApproveDialogProps) => {
  const { t } = useTranslation();

  const [mutation] = useApproveReservationMutation();
  const displayError = useDisplayError();

  const approveReservation = async (input: ReservationApproveMutationInput) => {
    try {
      await mutation({ variables: { input } });
      successToast({ text: t("reservation:ApproveDialog.approved") });
      onAccept();
    } catch (err) {
      displayError(err);
    }
  };

  const priceLine = getOnlyPriceLine(reservation);
  const initialPrice = priceLine != null ? (priceLine.overrideAmount ?? priceLine.amount) : reservation.totalPrice;
  // null when the field is empty. An empty field makes the reservation free.
  const [price, setPrice] = useState<number | null>(toNumber(initialPrice) ?? 0);
  const [handlingDetails, setHandlingDetails] = useState<string>(reservation.handlingDetails ?? "");
  // The backend saves the price with 2 decimals
  const isPriceValid = price == null || hasAtMostDecimals(price, 2);
  const priceDetails = getReservationPriceDetails(reservation, t);

  const handleApprove: () => Promise<void> = async () => {
    if (reservation.pk == null) {
      throw new Error("Reservation pk is missing");
    }
    await approveReservation({
      pk: reservation.pk,
      handlingDetails,
      priceLines: getPriceLinesInput(reservation, price ?? 0),
    });
  };

  return (
    <>
      <Dialog.Content>
        <Flex>
          {reservation.applyingForFreeOfCharge && (
            <>
              <div>
                <Label>{t("reservation:ApproveDialog.subventionReason")}</Label>
                <Content>{trim(reservation.freeOfChargeReason ?? "") || "-"}</Content>
              </div>
              <Notification label={t("reservation:ApproveDialog.originalPrice", { price: priceDetails.price })}>
                {priceDetails.calculation}
              </Notification>
              <Checkbox
                label={t("reservation:ApproveDialog.clearPrice")}
                id="clearPrice"
                checked={price == null || price === 0}
                onClick={() => {
                  if (price != null && price !== 0) {
                    setPrice(0);
                  }
                }}
              />
              {priceLine != null && (
                <div style={{ width: "14em" }}>
                  <DecimalInput
                    id="approvalPrice"
                    value={price}
                    onChange={setPrice}
                    min={0}
                    label={t("reservation:ApproveDialog.price")}
                    helperText={t("reservation:ApproveDialog.emptyPriceIsFree")}
                    errorText={isPriceValid ? undefined : t("reservation:ApproveDialog.tooManyDecimals")}
                  />
                </div>
              )}
            </>
          )}
          <TextArea
            value={handlingDetails}
            onChange={(e) => setHandlingDetails(e.target.value)}
            label={t("reservation:handlingDetails")}
            id="handlingDetails"
            helperText={t("reservation:workingMemoHelperText")}
          />
        </Flex>
      </Dialog.Content>
      <ActionButtons>
        <Button disabled={!isPriceValid} onClick={handleApprove} data-testid="approval-dialog__accept-button">
          {t("reservation:ApproveDialog.accept")}
        </Button>
        <Button variant={ButtonVariant.Secondary} onClick={onClose} data-testid="approval-dialog__cancel-button">
          {t("common:cancel")}
        </Button>
      </ActionButtons>
    </>
  );
};

type PriceLine = NonNullable<ApprovalDialogFieldsFragment["priceLines"]>[number];

function getOnlyPriceLine(reservation: ApprovalDialogFieldsFragment): PriceLine | null {
  const priceLineList = reservation.priceLines ?? [];
  return priceLineList.length === 1 ? (priceLineList[0] ?? null) : null;
}

/// The handler can only change the price when the reservation applies for a free of charge reservation.
/// In other cases, keep the current overrides of the price lines.
/// The dialog has one price input. With one price line, the price is the final amount of the line.
/// With many lines, the handler can only make every line free, until the dialog has an input for each line.
function getPriceLinesInput(
  reservation: ApprovalDialogFieldsFragment,
  price: number
): ReservationApproveMutationInput["priceLines"] {
  const priceLineList = reservation.priceLines ?? [];
  return priceLineList.flatMap((line) => {
    if (line.pk == null) {
      return [];
    }
    if (!reservation.applyingForFreeOfCharge) {
      return [{ pk: line.pk, overrideAmount: line.overrideAmount ?? null }];
    }
    if (priceLineList.length === 1) {
      return [{ pk: line.pk, overrideAmount: price.toString() }];
    }
    return [{ pk: line.pk, overrideAmount: price === 0 ? "0" : (line.overrideAmount ?? null) }];
  });
}

export function ApproveDialog({
  reservation,
  isFree,
  onClose,
  onAccept,
  focusAfterCloseRef,
}: ApproveDialogProps): React.ReactElement {
  const { isOpen } = useModal();
  const { t } = useTranslation();

  return (
    <Dialog
      variant="primary"
      id="info-dialog"
      aria-labelledby="modal-header"
      isOpen={isOpen}
      focusAfterCloseRef={focusAfterCloseRef}
    >
      <Flex>
        <Dialog.Header
          id="modal-header"
          title={isFree ? t("reservation:ApproveDialog.titleWithoutSubvention") : t("reservation:ApproveDialog.title")}
        />
        <DialogContent reservation={reservation} onAccept={onAccept} onClose={onClose} />
      </Flex>
    </Dialog>
  );
}

export const APPROVAL_DIALOG_FRAGMENT = gql`
  fragment ApprovalDialogFields on ReservationNode {
    pk
    totalPrice
    handlingDetails
    applyingForFreeOfCharge
    freeOfChargeReason
    priceLines {
      id
      pk
      amount
      overrideAmount
    }
    ...ReservationPriceDetailsFields
  }
`;

export const APPROVE_RESERVATION_MUTATION = gql`
  mutation ApproveReservation($input: ReservationApproveMutationInput!) {
    approveReservation(input: $input) {
      pk
      state
    }
  }
`;
