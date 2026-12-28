import React from "react";
import {
  Button,
  ButtonPresetTheme,
  ButtonSize,
  ButtonVariant,
  IconArrowUndo,
  IconClock,
  IconCross,
  IconPen,
} from "hds-react";
import type { TFunction } from "i18next";

type ReservationListButtonType = "remove" | "deny" | "restore" | "change" | "show";

/// NOTE don't use hooks here; buttons are dynamically added to arrays (so the amount of hooks can change)
export function ReservationListButton({
  type,
  callback,
  t,
}: Readonly<{
  type: ReservationListButtonType;
  callback: () => void;
  // Pass the TFunc because the amount of buttons change and hooks break
  t: TFunction;
}>) {
  return (
    <Button
      key={type}
      variant={ButtonVariant.Supplementary}
      onClick={callback}
      size={ButtonSize.Small}
      theme={ButtonPresetTheme.Black}
      iconStart={getIcon(type)}
    >
      {getLabel(type, t)}
    </Button>
  );
}

function getIcon(type: ReservationListButtonType): React.ReactElement {
  switch (type) {
    case "show":
      return <IconClock />;
    case "deny":
    case "remove":
      return <IconCross />;
    case "restore":
      return <IconArrowUndo />;
    case "change":
      return <IconPen />;
  }
}

function getLabel(type: ReservationListButtonType, t: TFunction): string {
  switch (type) {
    case "show":
      return t("reservation:SeriesView.showInCalendar");
    case "deny":
      return t("common:deny");
    case "remove":
      return t("common:remove");
    case "restore":
      return t("common:restore");
    case "change":
      return t("reservation:SeriesView.changeTime");
  }
}
