import React, { useState } from "react";
import { gql } from "@apollo/client";
import { Button, ButtonSize, ButtonVariant, IconArrowRight, IconCross, IconPen, LoadingSpinner } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import styled from "styled-components";
import type { TFunction } from "next-i18next/pages";
import { getLocalizationLang, getTranslation } from "@ui/modules/helpers";
import { Card } from "ui/src/components";
import { ButtonLikeLink } from "ui/src/components/ButtonLikeLink";
import { ConfirmationDialog } from "ui/src/components/ConfirmationDialog";
import { ApplicationStatusLabel } from "ui/src/components/statuses";
import { useDisplayError } from "ui/src/hooks";
import { breakpoints } from "ui/src/modules/const";
import { formatDateTime, parseValidDateObject } from "ui/src/modules/date-utils";
import { ApplicationStatusChoice, useCancelApplicationMutation } from "@gql/gql-types";
import type { ApplicationCardFragment, ApplicationNameFragment, Maybe } from "@gql/gql-types";
import { getApplicationPath } from "@/modules/urls";

const StyledButton = styled(Button)`
  @media (max-width: ${breakpoints.s}) {
    width: 100%;
  }
`;

function formatApplicant(
  t: TFunction,
  application: Pick<ApplicationNameFragment, "organisationName" | "applicantType" | "contactPersonFirstName">
): string {
  const type = formatApplicantType(t, application);
  if (application.organisationName) {
    return `${type}: ${application.organisationName}`;
  }

  return type;
}

function formatApplicantType(t: TFunction, application: Pick<ApplicationNameFragment, "applicantType">): string {
  const { applicantType } = application;
  if (!applicantType) {
    return "";
  }
  return t(`reservationApplication:reserveeTypes.labels.${applicantType}`);
}

function isEditable(status: Maybe<ApplicationStatusChoice> | undefined): boolean {
  if (status === ApplicationStatusChoice.Draft) {
    return true;
  }
  return status === ApplicationStatusChoice.Received;
}

type ApplicationCardProps = Readonly<{
  application: ApplicationCardFragment;
  onCancelled: () => Promise<void>;
}>;

export function ApplicationCard({ application, onCancelled }: ApplicationCardProps): React.ReactElement {
  const { t, i18n } = useTranslation();
  const lang = getLocalizationLang(i18n.language);

  const [isWaitingForDelete, setIsWaitingForDelete] = useState(false);
  const displayError = useDisplayError();

  const [mutation, { loading: isLoading }] = useCancelApplicationMutation({
    variables: {
      input: {
        pk: application.pk ?? 0,
      },
    },
  });

  const cancel = async () => {
    try {
      await mutation();
      setIsWaitingForDelete(false);
      await onCancelled();
    } catch (err) {
      displayError(err);
    }
  };

  const editable = isEditable(application.status);

  const tagList = [<ApplicationStatusLabel status={application.status} user="customer" key="status" />];

  const buttonList = [
    <StyledButton
      onClick={() => setIsWaitingForDelete(true)}
      size={ButtonSize.Small}
      variant={isLoading ? ButtonVariant.Clear : ButtonVariant.Secondary}
      iconEnd={isLoading ? <LoadingSpinner small /> : <IconCross />}
      disabled={!editable || isLoading}
      key="cancel"
    >
      {t("common:cancel")}
    </StyledButton>,
    <ButtonLikeLink
      disabled={!editable || application.pk == null || isLoading}
      href={editable ? getApplicationPath(application.pk, "page1") : ""}
      key="edit"
      width="full"
    >
      {t("common:actions.edit")}
      <IconPen />
    </ButtonLikeLink>,
    <ButtonLikeLink
      href={getApplicationPath(application.pk, "view")}
      disabled={application.pk == null}
      key="view"
      width="full"
    >
      {t("applicationCard:view")}
      <IconArrowRight />
    </ButtonLikeLink>,
  ];

  return (
    <Card
      heading={getTranslation(application.applicationRound, "name", lang)}
      headingLevel={3}
      text={formatApplicant(t, application)}
      tags={tagList}
      buttons={buttonList}
    >
      <br />
      {t("applicationCard:saved")} {formatDateTime(parseValidDateObject(application.updatedAt), { t, locale: lang })}
      {isWaitingForDelete && (
        <ConfirmationDialog
          isOpen
          id="application-card-modal"
          heading={t("applicationCard:cancelHeading")}
          content={t("applicationCard:cancelContent")}
          onAccept={cancel}
          onCancel={() => setIsWaitingForDelete(false)}
          cancelLabel={t("common:close")}
          acceptLabel={t("common:ok")}
          variant="danger"
        />
      )}
    </Card>
  );
}

export const APPLICATION_CARD_FRAGMENT = gql`
  fragment ApplicationCard on ApplicationNode {
    id
    pk
    ...ApplicationName
    status
    updatedAt
    applicationRound {
      id
      nameFi
      nameEn
      nameSv
    }
  }
`;

export const CANCEL_APPLICATION_MUTATION = gql`
  mutation CancelApplication($input: ApplicationCancelMutationInput!) {
    cancelApplication(input: $input) {
      pk
    }
  }
`;
