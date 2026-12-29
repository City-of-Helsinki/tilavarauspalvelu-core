import React from "react";
import { IconArrowBottomRight, IconCheck, IconCogwheel, IconCross, IconQuestionCircleFill } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import { ApplicationSectionStatusChoice } from "../../../gql/gql-types";
import type { UserTypeChoice } from "../../modules/urlBuilder";
import { StatusLabel } from "../StatusLabel";
import type { StatusLabelType } from "../StatusLabel";

type StatusProps = { type: StatusLabelType; icon: React.ReactElement };
function getStaffLabelProps(status: ApplicationSectionStatusChoice): StatusProps {
  switch (status) {
    case ApplicationSectionStatusChoice.Unallocated:
      return { type: "alert", icon: <IconArrowBottomRight /> };
    case ApplicationSectionStatusChoice.InAllocation:
      return { type: "info", icon: <IconCogwheel /> };
    case ApplicationSectionStatusChoice.Handled:
      return { type: "success", icon: <IconCheck /> };
    case ApplicationSectionStatusChoice.Rejected:
      return { type: "error", icon: <IconCross /> };
  }
}

function getCustomerLabelProps(status: ApplicationSectionStatusChoice): StatusProps {
  switch (status) {
    case ApplicationSectionStatusChoice.Handled:
      return { type: "success", icon: <IconCheck /> };
    case ApplicationSectionStatusChoice.Rejected:
      return { type: "error", icon: <IconCross /> };
    case ApplicationSectionStatusChoice.InAllocation:
    case ApplicationSectionStatusChoice.Unallocated:
    case undefined:
    case null:
      return { type: "info", icon: <IconQuestionCircleFill /> };
  }
}

type ApplicationSectionStatusLabelProps = Readonly<{
  status: ApplicationSectionStatusChoice;
  testId?: string;
  user: UserTypeChoice;
  isSlim?: boolean;
}>;

export function ApplicationSectionStatusLabel({
  status,
  testId,
  user,
  isSlim,
}: ApplicationSectionStatusLabelProps): React.ReactElement {
  const { t } = useTranslation();

  const { type, icon } = user === "customer" ? getCustomerLabelProps(status) : getStaffLabelProps(status);
  const label =
    user === "customer"
      ? t(`application:applicationSectionStatus.${status}`)
      : t(`translation:ApplicationSectionStatusChoice.${status}`);
  return (
    <StatusLabel type={type} icon={icon} isSlim={isSlim} data-testId={testId}>
      {label}
    </StatusLabel>
  );
}
