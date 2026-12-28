import React from "react";
import { IconAlertCircleFill, IconErrorFill, IconSize, Notification } from "hds-react";
import styled from "styled-components";
import type { NotificationProps } from "hds-react";

type NotificationInlineProps = Readonly<{
  children: React.ReactNode;
  type: NotificationProps["type"];
}>;

const StyledNotification = styled(Notification)`
  padding: var(--spacing-2-xs) var(--spacing-xs);
  & > div > div {
    display: flex;
    flex-direction: row;
    align-items: center;
    gap: var(--spacing-2-xs);

    & > svg {
      flex-shrink: 0;
    }
  }
`;

const WarningIcon = <IconAlertCircleFill size={IconSize.Small} color="#D18200" />;
const ErrorIcon = <IconErrorFill size={IconSize.Small} color="var(--color-error)" />;
const SuccessIcon = <IconAlertCircleFill size={IconSize.Small} color="#006442" />;
const InfoIcon = <IconAlertCircleFill size={IconSize.Small} color="#006442" />;

function getIcon(type: NotificationProps["type"]): React.ReactNode {
  switch (type) {
    case "alert":
      return WarningIcon;
    case "success":
      return SuccessIcon;
    case "info":
      return InfoIcon;
    case "error":
      return ErrorIcon;
    case undefined:
      return undefined;
  }
}

/// An inline HDS Notification with a correctly aligned icon. It has no title (label) prop.
export function NotificationInline({ children, type }: NotificationInlineProps): React.ReactElement {
  return (
    <StyledNotification type={type}>
      {getIcon(type)}
      {children}
    </StyledNotification>
  );
}
