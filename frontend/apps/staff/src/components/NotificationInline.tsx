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
const ErrorIcon = <IconErrorFill size={IconSize.Small} color="#B01038" />;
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

/// Inline replacement for HDS Notification component.
/// Without this the inline icon is not aligned properly.
/// Doesn't include the title (label) prop of HDS Notification.
export function NotificationInline({ children, type }: NotificationInlineProps): React.ReactElement {
  return (
    <StyledNotification type={type}>
      {getIcon(type)}
      {children}
    </StyledNotification>
  );
}
