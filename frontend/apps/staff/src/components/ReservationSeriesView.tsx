import React from "react";
import { useTranslation } from "next-i18next/pages";
import { formatTime } from "ui/src/modules/date-utils";
import { CenterSpinner } from "ui/src/styled";
import { ReservationStateChoice, UserPermissionChoice } from "@gql/gql-types";
import type { ReservationToCopyFragment } from "@gql/gql-types";
import { DenyDialog } from "@/components/DenyDialog";
import { EditTimeModal } from "@/components/EditTimeModal";
import { ReservationListButton } from "@/components/ReservationListButton";
import { ReservationList } from "@/components/ReservationsList";
import type { NewReservationListItem } from "@/components/ReservationsList";
import { useModal } from "@/context/ModalContext";
import { useReservationSeries, useSession } from "@/hooks";
import { hasPermission } from "@/modules/permissionHelper";
import { isPossibleToDeny, isPossibleToEdit } from "@/modules/reservationModificationRules";

type ReservationSeriesViewProps = {
  reservationSeriesPk: number;
  onSelect?: (selected: number) => void;
  onChange?: () => Promise<unknown>;
  onReservationUpdated?: () => Promise<unknown>;
  // optional reservation to copy when creating a new reservation (e.g. one reservation from that series)
  // contains a lot more information than the ReservationSeriesQuery
  reservationToCopy?: ReservationToCopyFragment;
};

export function ReservationSeriesView({
  reservationSeriesPk,
  onSelect,
  onChange,
  onReservationUpdated,
  reservationToCopy,
}: Readonly<ReservationSeriesViewProps>) {
  const { t } = useTranslation();
  const { setModalContent } = useModal();
  const { user } = useSession();
  const { reservations, loading, refetch, reservationSeries } = useReservationSeries(reservationSeriesPk);

  if (loading) {
    return <CenterSpinner />;
  }

  const handleChangeSuccess: () => Promise<void> = async () => {
    setModalContent(null);
    await refetch();
    void onChange?.();
  };

  const handleChange = (res: (typeof reservations)[0]) => {
    setModalContent(
      <EditTimeModal reservation={res} onAccept={handleChangeSuccess} onClose={() => setModalContent(null)} />
    );
  };

  const handleCloseRemoveDialog = () => {
    setModalContent(null);
  };

  const handleRemove = (res: (typeof reservations)[0]) => {
    setModalContent(
      <DenyDialog
        reservation={res}
        onReject={async () => {
          await refetch();
          await onReservationUpdated?.();
          handleCloseRemoveDialog();
        }}
        onClose={handleCloseRemoveDialog}
      />
    );
  };

  const { rejectedOccurrences } = reservationSeries ?? {};
  const rejected: NewReservationListItem[] =
    rejectedOccurrences?.map((x) => {
      const startDate = new Date(x.beginDatetime);
      const endDate = new Date(x.endDatetime);
      return {
        date: startDate,
        startTime: formatTime(startDate),
        endTime: formatTime(endDate),
        isRemoved: true,
        reason: x.rejectionReason,
        buttons: [],
      };
    }) ?? [];

  const unitPk = reservationToCopy?.reservationUnit?.unit?.pk;
  const hasManageAccess = hasPermission(user, UserPermissionChoice.CanManageReservations, unitPk);
  const forDisplay: NewReservationListItem[] = reservations.map((x) => {
    const buttons = [];
    const startDate = new Date(x.beginsAt);
    const endDate = new Date(x.endsAt);

    if (hasManageAccess && onChange && isPossibleToEdit(x.state, endDate)) {
      buttons.push(<ReservationListButton key="change" callback={() => handleChange(x)} type="change" t={t} />);
    }

    const { pk } = x;
    if (onSelect && x.state === ReservationStateChoice.Confirmed && pk != null) {
      buttons.push(<ReservationListButton key="show" callback={() => onSelect(pk)} type="show" t={t} />);
    }
    if (hasManageAccess && isPossibleToDeny(x.state, endDate)) {
      buttons.push(<ReservationListButton key="deny" callback={() => handleRemove(x)} type="deny" t={t} />);
    }

    return {
      date: startDate,
      startTime: formatTime(startDate),
      endTime: formatTime(endDate),
      isRemoved: x.state === ReservationStateChoice.Denied,
      isCancelled: x.state === ReservationStateChoice.Cancelled,
      buttons,
    };
  });

  const items = [...forDisplay, ...rejected].sort((a, b) => a.date.getTime() - b.date.getTime());

  return (
    <ReservationList
      header={t("reservation:SeriesView.Heading")}
      items={items}
      reservationToCopy={reservationToCopy}
      refetch={handleChangeSuccess}
    />
  );
}
