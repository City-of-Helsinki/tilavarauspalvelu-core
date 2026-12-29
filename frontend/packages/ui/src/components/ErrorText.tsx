import React from "react";
import { Notification, NotificationSize } from "hds-react";
import styled from "styled-components";

const StyledNotification = styled(Notification)`
  [class*="notification_hds-notification__body__"] {
    font-size: var(--fontsize-body-m);
  }
`;

type ErrorTextProps = Readonly<{
  children: React.ReactNode;
  size?: NotificationSize;
  hasNoTitle?: boolean;
  title?: string;
  className?: string;
  style?: React.CSSProperties;
  id?: string;
  [key: `data-${string}`]: string;
  [key: `aria-${string}`]: string;
}>;

/// An HDS Notification that looks like an input error. The HDS default needs a label to show the icon,
/// shows the label as a large title above size small, and has a font size that does not match the input error text.
export function ErrorText({ children, size, hasNoTitle, title, ...rest }: ErrorTextProps) {
  const label = hasNoTitle ? undefined : (title ?? children);
  return (
    <StyledNotification {...rest} size={size ?? NotificationSize.Small} type="error" label={label}>
      {children}
    </StyledNotification>
  );
}
