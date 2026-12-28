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

type ReservationSeriesViewProps = Readonly<{
  reservationSeriesPk: number;
  onSelect?: (selected: number) => void;
  onChange?: () => Promise<unknown>;
  onReservationUpdated?: () => Promise<unknown>;
  // A reservation to copy for a new reservation, for example one from this series.
  // It has much more data than the ReservationSeriesQuery.
  reservationToCopy?: ReservationToCopyFragment;
}>;

export function ReservationSeriesView({
  reservationSeriesPk,
  onSelect,
  onChange,
  onReservationUpdated,
  reservationToCopy,
}: ReservationSeriesViewProps) {
  const { t } = useTranslation();
  const { setModalContent } = useModal();
  const { user } = useSession();
  const {
    reservations: reservationList,
    loading,
    refetch,
    reservationSeries,
  } = useReservationSeries(reservationSeriesPk);

  if (loading) {
    return <CenterSpinner />;
  }

  const handleChangeSuccess: () => Promise<void> = async () => {
    setModalContent(null);
    await refetch();
    void onChange?.();
  };

  const handleChange = (res: (typeof reservationList)[0]) => {
    setModalContent(
      <EditTimeModal reservation={res} onAccept={handleChangeSuccess} onClose={() => setModalContent(null)} />
    );
  };

  const handleCloseRemoveDialog = () => {
    setModalContent(null);
  };

  const handleRemove = (res: (typeof reservationList)[0]) => {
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

  const { rejectedOccurrences: rejectedOccurrenceList } = reservationSeries ?? {};
  const rejected: NewReservationListItem[] =
    rejectedOccurrenceList?.map((x) => {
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
  const forDisplay: NewReservationListItem[] = reservationList.map((x) => {
    const buttonList = [];
    const startDate = new Date(x.beginsAt);
    const endDate = new Date(x.endsAt);

    if (hasManageAccess && onChange && isPossibleToEdit(x.state, endDate)) {
      buttonList.push(<ReservationListButton key="change" callback={() => handleChange(x)} type="change" t={t} />);
    }

    const { pk } = x;
    if (onSelect && x.state === ReservationStateChoice.Confirmed && pk != null) {
      buttonList.push(<ReservationListButton key="show" callback={() => onSelect(pk)} type="show" t={t} />);
    }
    if (hasManageAccess && isPossibleToDeny(x.state, endDate)) {
      buttonList.push(<ReservationListButton key="deny" callback={() => handleRemove(x)} type="deny" t={t} />);
    }

    return {
      date: startDate,
      startTime: formatTime(startDate),
      endTime: formatTime(endDate),
      isRemoved: x.state === ReservationStateChoice.Denied,
      isCancelled: x.state === ReservationStateChoice.Cancelled,
      buttons: buttonList,
    };
  });

  const itemList = [...forDisplay, ...rejected].sort((a, b) => a.date.getTime() - b.date.getTime());

  return (
    <ReservationList
      header={t("reservation:SeriesView.Heading")}
      items={itemList}
      reservationToCopy={reservationToCopy}
      refetch={handleChangeSuccess}
    />
  );
}
