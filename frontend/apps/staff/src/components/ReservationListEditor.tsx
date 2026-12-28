import { useTranslation } from "next-i18next/pages";
import { ReservationListButton } from "@/components/ReservationListButton";
import { ReservationList } from "@/components/ReservationsList";
import type { NewReservationListItem } from "@/components/ReservationsList";

type ReservationListEditorProps = Readonly<{
  items: { reservations: NewReservationListItem[]; refetch: () => void };
  removedReservations: NewReservationListItem[];
  setRemovedReservations: (items: NewReservationListItem[]) => void;
  isTall?: boolean;
}>;

export function isReservationEq(a: NewReservationListItem, b: NewReservationListItem) {
  return a.date.getTime() === b.date.getTime() && a.endTime === b.endTime && a.startTime === b.startTime;
}

/// @param items the new reservations to make, after the collision check
/// The removed reservations are in a separate array, because a change to items runs the hooks again.
export function ReservationListEditor({
  items,
  removedReservations,
  setRemovedReservations,
  isTall,
}: ReservationListEditorProps) {
  const { t } = useTranslation();

  const handleRemove = (item: NewReservationListItem) => {
    const fid = removedReservations.findIndex((x) => isReservationEq(item, x));
    if (fid === -1) {
      setRemovedReservations([...removedReservations, item]);
    }
  };

  const handleRestore = (item: NewReservationListItem) => {
    items.refetch();
    const fid = removedReservations.findIndex((x) => isReservationEq(item, x));
    if (fid !== -1) {
      setRemovedReservations([...removedReservations.slice(0, fid), ...removedReservations.slice(fid + 1)]);
    }
  };

  const itemsWithButtons = items.reservations.map((x) => {
    if (x.isOverlapping) {
      return x;
    }
    const elem = removedReservations.find((y) => isReservationEq(x, y));
    const isRemoved = elem !== undefined;

    return {
      ...x,
      isRemoved,
      buttons: [
        ReservationListButton({
          callback: isRemoved ? () => handleRestore(x) : () => handleRemove(x),
          type: isRemoved ? "restore" : "remove",
          t,
        }),
      ],
    };
  });

  return <ReservationList items={itemsWithButtons} hasPadding isTall={isTall} />;
}
