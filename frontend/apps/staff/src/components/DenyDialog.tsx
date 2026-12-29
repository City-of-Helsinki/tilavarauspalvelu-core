import React, { useState } from "react";
import { ApolloError, gql } from "@apollo/client";
import { isBefore } from "date-fns";
import { Button, ButtonVariant, Dialog, RadioButton, Select, SelectionGroup, TextArea } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import styled from "styled-components";
import { successToast } from "ui/src/components/toast";
import { useDisplayError } from "ui/src/hooks";
import { convertOptionToHDS, toNumber } from "ui/src/modules/helpers";
import { CenterSpinner, Flex } from "ui/src/styled";
import {
  useDenyReservationMutation,
  useRefundReservationMutation,
  useDenyReservationSeriesMutation,
  OrderStatus,
} from "@gql/gql-types";
import type {
  ReservationDenyMutationInput,
  ReservationRefundMutationInput,
  ReservationSeriesDenyMutationInput,
  DenyDialogFieldsFragment,
} from "@gql/gql-types";
import { useModal } from "@/context/ModalContext";
import { useDenyReasonOptions } from "@/hooks";

const ActionButtons = styled(Dialog.ActionButtons)`
  justify-content: end;
`;

type ReturnAllowedState =
  // The user chooses one of these.
  | "refund"
  | "no-refund"
  | "not-decided"
  // The order cannot be refunded, for example because it is not paid.
  | "not-allowed"
  // There is nothing to refund.
  | "free"
  | "already-refunded";

function isPriceReturnable(x: {
  price: number;
  orderStatus: OrderStatus | null;
  orderUuid: string | null;
  refundUuid: string | null;
  beginsAt: string;
}): boolean {
  return (
    x.price > 0 &&
    (x.orderStatus === OrderStatus.Paid ||
      (x.orderStatus === OrderStatus.PaidByInvoice && isBefore(new Date(), new Date(x.beginsAt)))) &&
    x.orderUuid != null &&
    x.refundUuid == null
  );
}

function convertToReturnState(
  reservation: Pick<DenyDialogFieldsFragment, "totalPrice" | "paymentOrder" | "beginsAt">
): ReturnAllowedState {
  const { totalPrice, paymentOrder, beginsAt } = reservation;

  const paid = {
    price: toNumber(totalPrice) ?? 0,
    orderStatus: paymentOrder?.status ?? null,
    orderUuid: paymentOrder?.orderUuid ?? null,
    refundUuid: paymentOrder?.refundUuid ?? null,
    beginsAt,
  };

  if (paid.refundUuid != null) {
    return "already-refunded";
  }
  if (paid.price === 0) {
    return "free";
  }

  if (isPriceReturnable(paid)) {
    return "not-decided";
  }

  return "not-allowed";
}

const ReturnMoney = ({
  state,
  onChange,
  price,
}: Readonly<{
  state: ReturnAllowedState;
  onChange: (value: ReturnAllowedState) => void;
  price: number;
}>) => {
  const { t } = useTranslation();

  switch (state) {
    case "free":
      return null;
    case "not-allowed":
      return <div>{t("reservation:DenyDialog.refund.notAllowed")}</div>;
    case "already-refunded":
      return <div>{t("reservation:DenyDialog.refund.alreadyRefunded")}</div>;
    case "refund":
    case "no-refund":
    case "not-decided":
      return (
        <SelectionGroup required direction="horizontal" label={t("reservation:DenyDialog.refund.radioLabel")}>
          <RadioButton
            id="return-money"
            name="return-money"
            label={t("reservation:DenyDialog.refund.returnChoice", { price })}
            checked={state === "refund"}
            onChange={() => onChange("refund")}
          />
          <RadioButton
            id="no-return-money"
            checked={state === "no-refund"}
            label={t("reservation:DenyDialog.refund.noReturnChoice")}
            onChange={() => onChange("no-refund")}
          />
        </SelectionGroup>
      );
  }
};

type DenyVariables = {
  handlingDetails: string;
  denyReasonPk: number | null;
};

type DialogContentProps = Readonly<{
  initialHandlingDetails: string;
  onClose: () => void;
  onReject: (vars: DenyVariables) => void;
  disabled?: boolean;
  children?: React.ReactElement;
}>;

function DialogContent({
  initialHandlingDetails,
  onClose,
  onReject,
  disabled,
  children,
}: DialogContentProps): React.ReactElement {
  const { t } = useTranslation();

  const [handlingDetails, setHandlingDetails] = useState<string>(initialHandlingDetails);

  const [denyReasonPk, setDenyReason] = useState<number | null>(null);

  const { options, loading } = useDenyReasonOptions();

  const handleDeny = () => {
    onReject({ handlingDetails, denyReasonPk });
  };

  if (loading) {
    return (
      <Dialog.Content>
        <CenterSpinner />
      </Dialog.Content>
    );
  }

  return (
    <>
      <Dialog.Content>
        <Flex>
          <Select
            id="denyReason"
            required
            clearable={false}
            texts={{
              placeholder: t("common:select"),
              label: t("reservation:DenyDialog.denyReason"),
              assistive: t("reservation:DenyDialog.denyReasonHelper"),
            }}
            options={options.map((option) => convertOptionToHDS(option))}
            value={denyReasonPk ? denyReasonPk.toString() : undefined}
            onChange={(selected) => {
              const selectedValue = selected.find(() => true)?.value;
              setDenyReason(toNumber(selectedValue));
            }}
          />
          <TextArea
            value={handlingDetails}
            onChange={(e) => setHandlingDetails(e.target.value)}
            label={t("reservation:handlingDetails")}
            id="handlingDetails"
            helperText={t("reservation:DenyDialog.handlingDetailsHelper")}
          />
          {children}
        </Flex>
      </Dialog.Content>
      <ActionButtons>
        <Button disabled={!denyReasonPk || disabled} onClick={handleDeny} data-testid="deny-dialog__deny-button">
          {t("reservation:DenyDialog.reject")}
        </Button>
        <Button variant={ButtonVariant.Secondary} onClick={onClose} data-testid="deny-dialog__cancel-button">
          {t("common:prev")}
        </Button>
      </ActionButtons>
    </>
  );
}

function DenyDialogWrapper({
  children,
  title,
  onClose,
  focusAfterCloseRef,
}: Readonly<{
  children: React.ReactElement;
  title?: string;
  onClose: () => void;
  focusAfterCloseRef?: React.RefObject<HTMLElement>;
}>): React.ReactElement {
  const { isOpen } = useModal();
  const { t } = useTranslation();

  return (
    <Dialog
      variant="danger"
      id="deny-dialog"
      aria-labelledby="deny-dialog__header"
      aria-live="polite"
      isOpen={isOpen}
      close={onClose}
      closeButtonLabelText={t("common:close")}
      focusAfterCloseRef={focusAfterCloseRef}
    >
      <Flex>
        <Dialog.Header id="deny-dialog__header" title={title ?? t("reservation:DenyDialog.title")} />
        {children}
      </Flex>
    </Dialog>
  );
}

export function DenyDialog({
  reservation,
  onClose,
  onReject,
  title,
  focusAfterCloseRef,
}: Readonly<{
  reservation: DenyDialogFieldsFragment;
  onClose: () => void;
  onReject: () => void;
  title?: string;
  focusAfterCloseRef?: React.RefObject<HTMLElement>;
}>): React.ReactElement {
  const { t } = useTranslation();
  const [denyReservationMutation] = useDenyReservationMutation();
  const [refundReservationMutation] = useRefundReservationMutation();

  const denyReservation = (input: ReservationDenyMutationInput) => denyReservationMutation({ variables: { input } });

  const [returnState, setReturnState] = useState<ReturnAllowedState>(convertToReturnState(reservation));

  const displayError = useDisplayError();

  const refundReservation = async (input: ReservationRefundMutationInput) => {
    try {
      await refundReservationMutation({ variables: { input } });
      successToast({
        text: t("reservation:DenyDialog.refund.mutationSuccess"),
      });
    } catch (err) {
      displayError(err);
    }
  };

  const handleDeny = async (vars: DenyVariables) => {
    const shouldRefund = returnState === "refund";
    const { handlingDetails, denyReasonPk } = vars;
    try {
      if (denyReasonPk == null) {
        throw new Error("Deny PK undefined");
      }

      if (reservation.pk == null) {
        throw new Error("Reservation PK undefined");
      }

      const result = await denyReservation({
        pk: reservation.pk,
        denyReason: denyReasonPk,
        handlingDetails,
      });

      if (result.errors != null && result.errors.length > 0) {
        throw new ApolloError({
          graphQLErrors: result.errors,
        });
      }
      if (shouldRefund) {
        await refundReservation({ pk: reservation.pk });
      } else {
        successToast({
          text: t("reservation:DenyDialog.successNotify"),
        });
      }
      onReject();
    } catch (err) {
      displayError(err);
    }
  };

  return (
    <DenyDialogWrapper title={title} onClose={onClose} focusAfterCloseRef={focusAfterCloseRef}>
      <DialogContent
        initialHandlingDetails={reservation.handlingDetails ?? ""}
        onReject={handleDeny}
        onClose={onClose}
        disabled={returnState === "not-decided"}
      >
        <ReturnMoney state={returnState} onChange={setReturnState} price={toNumber(reservation.totalPrice) ?? 0} />
      </DialogContent>
    </DenyDialogWrapper>
  );
}

export function DenyDialogSeries({
  title,
  onClose,
  onReject,
  initialHandlingDetails,
  reservationSeries,
  focusAfterCloseRef,
}: Readonly<{
  title?: string;
  onClose: () => void;
  onReject: () => void;
  initialHandlingDetails: string;
  reservationSeries: { pk: number | null };
  focusAfterCloseRef?: React.RefObject<HTMLElement>;
}>): React.ReactElement {
  const { t } = useTranslation();
  const [denyMutation] = useDenyReservationSeriesMutation();
  const displayError = useDisplayError();

  const handleDeny = async (vars: DenyVariables) => {
    const { handlingDetails, denyReasonPk } = vars;
    const inputPk = reservationSeries.pk;
    try {
      if (denyReasonPk == null) {
        throw new Error("Deny PK undefined");
      }
      if (inputPk == null) {
        throw new Error("Recurring reservation PK undefined");
      }

      const input: ReservationSeriesDenyMutationInput = {
        pk: inputPk,
        denyReason: denyReasonPk,
        handlingDetails,
      };
      const result = await denyMutation({ variables: { input } });

      if (result.errors != null && result.errors.length > 0) {
        throw new ApolloError({
          graphQLErrors: result.errors,
        });
      }
      successToast({
        text: t("reservation:DenyDialog.successNotify"),
      });
      onReject();
    } catch (err) {
      displayError(err);
    }
  };

  return (
    <DenyDialogWrapper title={title} onClose={onClose} focusAfterCloseRef={focusAfterCloseRef}>
      <DialogContent initialHandlingDetails={initialHandlingDetails} onReject={handleDeny} onClose={onClose} />
    </DenyDialogWrapper>
  );
}

export const DENY_DIALOG_FRAGMENT = gql`
  fragment DenyDialogFields on ReservationNode {
    id
    pk
    beginsAt
    handlingDetails
    totalPrice
    paymentOrder {
      id
      orderUuid
      status
      refundUuid
    }
  }
`;

export const DENY_RESERVATION = gql`
  mutation DenyReservation($input: ReservationDenyMutationInput!) {
    denyReservation(input: $input) {
      pk
      state
    }
  }
`;

export const DENY_SERIES_RESERVATION = gql`
  mutation DenyReservationSeries($input: ReservationSeriesDenyMutationInput!) {
    denyReservationSeries(input: $input) {
      denied
      future
    }
  }
`;

export const REFUND_RESERVATION = gql`
  mutation RefundReservation($input: ReservationRefundMutationInput!) {
    refundReservation(input: $input) {
      pk
    }
  }
`;
