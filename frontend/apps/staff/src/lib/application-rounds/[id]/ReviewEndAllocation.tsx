import React, { useState } from "react";
import { gql } from "@apollo/client";
import { Button, ButtonVariant, LoadingSpinner, Notification } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import styled from "styled-components";
import type { ApolloQueryResult } from "@apollo/client";
import { ConfirmationDialog } from "ui/src/components/ConfirmationDialog";
import { useDisplayError } from "ui/src/hooks";
import { filterNonNullable } from "ui/src/modules/helpers";
import {
  ApplicationRoundStatusChoice,
  useEndAllocationMutation,
  ApplicationRoundReservationCreationStatusChoice,
  UserPermissionChoice,
  useSendResultsMutation,
} from "@gql/gql-types";
import type { ApplicationRoundAdminFragment, ApplicationRoundQuery } from "@gql/gql-types";
import { useCheckPermission } from "@/hooks";
import { isApplicationRoundInProgress } from "@/modules/helpers";

const StyledNotification = styled(Notification)`
  margin-right: auto;
  max-width: 852px;
`;

export function ReviewEndAllocation({
  applicationRound,
  refetch,
}: Readonly<{
  applicationRound: ApplicationRoundAdminFragment;
  refetch: () => Promise<ApolloQueryResult<ApplicationRoundQuery>>;
}>): React.ReactElement {
  const [isWaitingForHandle, setIsWaitingForHandle] = useState(false);

  const isInProgress = isApplicationRoundInProgress(applicationRound);

  const { t } = useTranslation();

  const [mutation] = useEndAllocationMutation();
  const [sendResults] = useSendResultsMutation();
  const displayError = useDisplayError();

  const handleEndAllocation = async () => {
    try {
      const result = await mutation({
        variables: { pk: applicationRound.pk ?? 0 },
      });
      if (result.data?.setApplicationRoundHandled?.pk) {
        setIsWaitingForHandle(false);
      }
    } catch (err) {
      displayError(err);
    }
    // Refetch also after an error, because another user can have ended the allocation.
    await refetch();
  };

  const handleSendResults = async () => {
    try {
      await sendResults({
        variables: { pk: applicationRound.pk ?? 0 },
      });
    } catch (err) {
      displayError(err);
    }
    await refetch();
  };

  const hasFailed =
    applicationRound.reservationCreationStatus === ApplicationRoundReservationCreationStatusChoice.Failed;

  const isHandled = applicationRound.status === ApplicationRoundStatusChoice.Handled;
  const isResultsSent = applicationRound.status === ApplicationRoundStatusChoice.ResultsSent;

  const showSendResults = isHandled && !isInProgress;
  const modalTitle = showSendResults
    ? t("applicationRound:confirmation.sendResultsTitle")
    : t("applicationRound:confirmation.endAllocationTitle");
  const modalContent = showSendResults
    ? t("applicationRound:confirmation.sendResultsMessage")
    : t("applicationRound:confirmation.endAllocationMessage");
  const modalAcceptLabel = showSendResults
    ? t("applicationRound:confirmation.sendResultsAccept")
    : t("applicationRound:confirmation.endAllocationAccept");
  const moddalCancelLabel = t("applicationRound:confirmation.endAllocationCancel");

  const infoBody = showSendResults ? t("applicationRound:info.handledBody") : t("applicationRound:info.allocatedBody");
  const infoButton = hasFailed
    ? t("applicationRound:info.failedBtn")
    : showSendResults
      ? t("applicationRound:info.sendResultsBtn")
      : t("applicationRound:info.createBtn");

  const unitList = filterNonNullable(applicationRound.reservationUnits.flatMap((ru) => ru.unit?.pk));
  const { hasPermission: canEndAllocation } = useCheckPermission({
    units: unitList,
    permission: UserPermissionChoice.CanManageApplications,
    isAllRequired: true,
  });

  return (
    <StyledNotification type={hasFailed ? "error" : "info"} label={infoBody}>
      <Button
        variant={isInProgress ? ButtonVariant.Clear : ButtonVariant.Primary}
        iconStart={isInProgress ? <LoadingSpinner small /> : undefined}
        onClick={() => setIsWaitingForHandle(true)}
        disabled={hasFailed || isResultsSent || !canEndAllocation || isInProgress}
      >
        {infoButton}
      </Button>
      {isWaitingForHandle && (
        <ConfirmationDialog
          isOpen={isWaitingForHandle}
          onAccept={showSendResults ? handleSendResults : handleEndAllocation}
          onCancel={() => setIsWaitingForHandle(false)}
          heading={modalTitle}
          content={modalContent}
          acceptLabel={modalAcceptLabel}
          cancelLabel={moddalCancelLabel}
        />
      )}
    </StyledNotification>
  );
}

export const END_ALLOCATION_MUTATION = gql`
  mutation EndAllocation($pk: Int!) {
    setApplicationRoundHandled(input: { pk: $pk }) {
      pk
    }
  }
`;

export const SEND_RESULTS_MUTATION = gql`
  mutation SendResults($pk: Int!) {
    setApplicationRoundResultsSent(input: { pk: $pk }) {
      pk
    }
  }
`;
