import React from "react";
import {
  IconArrowBottomRight,
  IconArrowTopRight,
  IconCheck,
  IconCogwheel,
  IconEnvelope,
  IconPen,
  IconQuestionCircle,
} from "hds-react";
import { useTranslation } from "next-i18next/pages";
import { ApplicationStatusChoice } from "../../../gql/gql-types";
import type { Maybe } from "../../../gql/gql-types";
import type { UserTypeChoice } from "../../modules/urlBuilder";
import { StatusLabel } from "../StatusLabel";
import type { StatusLabelType } from "../StatusLabel";

function getAdminApplicationStatusLabelProps(status: ApplicationStatusChoice): {
  type: StatusLabelType;
  icon: React.ReactElement;
} {
  switch (status) {
    case ApplicationStatusChoice.Draft:
      return { type: "draft", icon: <IconArrowTopRight /> };
    case ApplicationStatusChoice.InAllocation:
      return { type: "info", icon: <IconCogwheel /> };
    case ApplicationStatusChoice.Received:
      return { type: "alert", icon: <IconArrowBottomRight /> };
    case ApplicationStatusChoice.Handled:
      return { type: "success", icon: <IconCheck /> };
    case ApplicationStatusChoice.ResultsSent:
      return { type: "success", icon: <IconEnvelope /> };
    case ApplicationStatusChoice.Expired:
    case ApplicationStatusChoice.Cancelled:
      return { type: "neutral", icon: <IconQuestionCircle /> };
  }
}

function getCustomerApplicationStatusLabelProps(status: ApplicationStatusChoice): {
  type: StatusLabelType;
  icon: React.ReactElement;
} {
  switch (status) {
    case ApplicationStatusChoice.Draft:
      return { type: "draft", icon: <IconPen /> };
    case ApplicationStatusChoice.ResultsSent:
      return { type: "success", icon: <IconCheck /> };
    case ApplicationStatusChoice.Handled:
    case ApplicationStatusChoice.InAllocation:
      return { type: "info", icon: <IconCogwheel /> };
    case ApplicationStatusChoice.Received:
      return { type: "alert", icon: <IconEnvelope /> };
    // Customers are not expected to see these two, so they get the same style as an unknown status.
    case ApplicationStatusChoice.Cancelled:
    case ApplicationStatusChoice.Expired:
      return { type: "neutral", icon: <IconQuestionCircle /> };
  }
}

type ApplicationStatusLabelProps = Readonly<{
  status: Maybe<ApplicationStatusChoice> | undefined;
  testId?: string;
  isSlim?: boolean;
  user: UserTypeChoice;
}>;
/** @param slim - Use the smaller label in a table. */
export function ApplicationStatusLabel({
  status,
  testId,
  isSlim,
  user,
}: ApplicationStatusLabelProps): React.ReactElement | null {
  const { t } = useTranslation();
  if (!status) {
    return null;
  }

  const { type, icon } =
    user === "admin" ? getAdminApplicationStatusLabelProps(status) : getCustomerApplicationStatusLabelProps(status);

  return (
    <StatusLabel type={type} icon={icon} data-testid={testId} isSlim={isSlim}>
      {t(`application:status.${status}`)}
    </StatusLabel>
  );
}
