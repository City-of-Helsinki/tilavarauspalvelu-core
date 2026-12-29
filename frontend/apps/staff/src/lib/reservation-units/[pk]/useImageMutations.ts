import { gql } from "@apollo/client";
import { useTranslation } from "next-i18next/pages";
import { errorToast } from "ui/src/components/toast";
import {
  ReservationUnitImageType,
  useCreateImageMutation,
  useDeleteImageMutation,
  useUpdateImageMutation,
} from "@gql/gql-types";
import type { ImageFormType } from "@/schemas";

/// Saves the image changes of a saved reservation unit: deletes, then creates, then changes image types.
/// On a failure it stops, shows an error toast and returns false. The reservation unit itself is already saved then.
export function useImageMutations() {
  const { t } = useTranslation();
  const [createImage] = useCreateImageMutation();
  const [delImage] = useDeleteImageMutation();
  const [updateImagetype] = useUpdateImageMutation();

  const reconcileImageChanges = async (reservationUnitPk: number, imageList: ImageFormType[]): Promise<boolean> => {
    try {
      await Promise.all(
        imageList
          .filter((image) => image.deleted)
          .map((image) => delImage({ variables: { pk: image.pk?.toString() ?? "" } }))
      );

      await Promise.all(
        imageList
          .filter((image) => image.pk == null || image.pk < 0)
          .map((image) =>
            createImage({
              variables: {
                image: image.bytes,
                reservationUnit: reservationUnitPk,
                imageType: image.imageType ?? ReservationUnitImageType.Other,
              },
            })
          )
      );

      await Promise.all(
        imageList
          .filter((image) => !image.deleted)
          .filter((image) => image.pk && image.pk > 0)
          .filter((image) => image.imageType !== image.originalImageType)
          .map((image) =>
            updateImagetype({
              variables: {
                pk: image.pk ?? 0,
                imageType: image.imageType ?? ReservationUnitImageType.Other,
              },
            })
          )
      );
    } catch {
      errorToast({ text: t("reservationUnitEditor:imageSaveFailed") });
      return false;
    }
    return true;
  };

  return [reconcileImageChanges] as const;
}

export const CREATE_IMAGE = gql`
  mutation CreateImage($image: Upload!, $reservationUnit: Int!, $imageType: ReservationUnitImageType!) {
    createReservationUnitImage(input: { image: $image, reservationUnit: $reservationUnit, imageType: $imageType }) {
      pk
    }
  }
`;

export const DELETE_IMAGE = gql`
  mutation DeleteImage($pk: ID!) {
    deleteReservationUnitImage(input: { pk: $pk }) {
      deleted
    }
  }
`;

export const UPDATE_IMAGE_TYPE = gql`
  mutation UpdateImage($pk: Int!, $imageType: ReservationUnitImageType!) {
    updateReservationUnitImage(input: { pk: $pk, imageType: $imageType }) {
      pk
    }
  }
`;
