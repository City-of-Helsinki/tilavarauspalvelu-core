import React from "react";
import { ToastContainer as TC, toast as toastFn } from "react-toastify";
import type { Id, ToastOptions } from "react-toastify";
import "react-toastify/dist/ReactToastify.css";
import { IconCheckCircleFill, IconErrorFill, IconInfoCircleFill, Notification } from "hds-react";
import styled from "styled-components";

type ToastNotificationProps<T = unknown> = Readonly<{
  text: string;
  type?: "success" | "error" | "alert" | "info";
  label?: string;
  ariaLabel?: string;
  duration?: number;
  dataTestId?: string;
  options?: ToastOptions<T>;
  icon?: React.ReactElement;
}>;

const Container = styled(TC)`
  [class^="Toastify__toast"] {
    position: relative;
    padding: 0;
  }

  --toastify-toast-bd-radius: 0;
  --toastify-toast-width: max(30%, 320px);
  --toastify-toast-min-height: 48px;

  /* The progress bar and the icons use these colors. */
  --toastify-color-progress-info: var(--color-info);
  --toastify-color-progress-success: var(--color-success);
  --toastify-color-progress-warning: var(--color-gold);
  --toastify-color-progress-error: var(--color-brick);

  [class*="Toastify__toast--info"] {
    color: var(--toastify-color-progress-info);
  }
  [class*="Toastify__toast--success"] {
    color: var(--toastify-color-progress-success);
  }
  [class*="Toastify__toast--warning"] {
    color: var(--toastify-color-progress-warning);
  }
  [class*="Toastify__toast--error"] {
    color: var(--toastify-color-progress-error);
  }

  [class^="Toastify__toast-icon"] {
    position: absolute;
    width: var(--spacing-m);
    height: var(--spacing-m);
    top: calc(50% + 4px);
    left: var(--spacing-s);
    transform: translateY(-50%);
    z-index: 1;
    display: block;
  }
  [class^="Toastify__close-button"] {
    position: absolute;
    top: var(--spacing-s);
    right: var(--spacing-s);
    width: var(--spacing-m);
    height: var(--spacing-m);
    background: black;
    mask-image: url("data:image/svg+xml;charset=utf-8,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Cpath fill='currentColor' fill-rule='evenodd' d='M18 7.5 13.5 12l4.5 4.5-1.5 1.5-4.5-4.5L7.5 18 6 16.5l4.5-4.5L6 7.5 7.5 6l4.5 4.5L16.5 6 18 7.5z' clip-rule='evenodd'/%3E%3C/svg%3E");
  }
  [class^="Toastify__progress-bar--wrp"] {
    top: 0;
    bottom: auto;
    height: 8px;
  }
  [class^="Toastify__progress-bar--bg"] {
    background: transparent;
  }
  [class^="Toastify__progress-bar "] {
    opacity: 1;
  }
`;

const HDSNotification = styled(Notification)`
  && {
    /* The progress bar replaces the border. */
    border-width: 0;
  }
  [class^="Notification-module_content"] {
    padding: var(--spacing-2-xs) var(--spacing-l) 0;
    white-space: pre-line;
  }
  .progress-bar {
    position: absolute;
    top: 0;
    left: 0;
    width: 100%;
    height: 8px;
    background-color: var(--notification-border-color);
  }
`;

// The app must render <ToastContainer /> for the toast to show.
export function toast({
  label,
  text,
  type = "info",
  duration = 5,
  dataTestId,
  ariaLabel = label,
  options = {},
}: ToastNotificationProps): Id {
  const toastOptions: ToastOptions = { ...options };
  if (duration) {
    toastOptions.autoClose = duration * 1000;
  }
  toastOptions.type = type === "alert" ? "warning" : type;
  switch (type) {
    case "error":
      toastOptions.icon = <IconErrorFill />;
      break;
    case "success":
      toastOptions.icon = <IconCheckCircleFill />;
      break;
    case "alert":
    case "info":
      toastOptions.icon = <IconInfoCircleFill />;
  }
  return toastFn(
    <ToastNotification
      text={text}
      type={type ?? "info"}
      label={label}
      ariaLabel={ariaLabel}
      duration={duration * 1000}
      dataTestId={dataTestId}
    />,
    toastOptions
  );
}

function ToastNotification({
  type,
  text,
  label,
  duration,
  ariaLabel,
  dataTestId,
}: ToastNotificationProps): React.ReactElement {
  return (
    <HDSNotification
      type={type}
      label={label}
      notificationAriaLabel={ariaLabel ?? label ?? text}
      role={type === "error" || type === "alert" ? "alert" : "output"}
      data-testid={dataTestId}
    >
      {
        // toastify shows no progress bar without autoClose, but the HDS design has one.
        !duration && <div className="progress-bar" />
      }
      {text}
    </HDSNotification>
  );
}

function ToastContainer(): React.ReactElement {
  return (
    <Container
      position="top-right"
      autoClose={false}
      hideProgressBar={false}
      newestOnTop={false}
      closeOnClick={false}
      pauseOnHover
      pauseOnFocusLoss
      draggable
      draggablePercent={60}
      aria-live="polite"
    />
  );
}

const errorToast = (props: Omit<ToastNotificationProps, "type">) => {
  return toast({ ...props, type: "error" });
};

const successToast = (props: Omit<ToastNotificationProps, "type">) => {
  return toast({ ...props, type: "success" });
};

const warningToast = (props: Omit<ToastNotificationProps, "type">) => {
  return toast({ ...props, type: "alert" });
};

export { type Id, type ToastNotificationProps, ToastContainer, errorToast, successToast, warningToast };
