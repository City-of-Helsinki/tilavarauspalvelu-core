import { ApolloError, gql } from "@apollo/client";
import { useTranslation } from "next-i18next/pages";
import { successToast } from "ui/src/components/toast";
import { useDisplayError } from "ui/src/hooks";
import { ReserveeType, useUpdateReservationSeriesMutation, useUpdateStaffReservationMutation } from "@gql/gql-types";
import type {
  Maybe,
  ReservationSeriesUpdateMutationInput,
  UpdateStaffReservationMutationVariables,
  UseStaffReservationFragment,
} from "@gql/gql-types";

type InputT = UpdateStaffReservationMutationVariables["input"];
type MemoT = UpdateStaffReservationMutationVariables["workingMemo"];
type ExtraParamsT = { seriesName?: string };

export type MutationInputParams = Omit<InputT, "pk"> & Omit<MemoT, "pk"> & ExtraParamsT;

type UseStaffReservationMutationProps = Readonly<{
  reservation: UseStaffReservationFragment;
  onSuccess: () => void;
}>;

/// Changes a single reservation, or the whole series when the reservation is in a series.
export function useStaffReservationMutation({ reservation, onSuccess }: UseStaffReservationMutationProps) {
  const { t } = useTranslation();
  const displayError = useDisplayError();
  const [mutation] = useUpdateStaffReservationMutation();
  const [recurringMutation] = useUpdateReservationSeriesMutation();

  const handleSuccess = ({ isRecurring }: Readonly<{ isRecurring: boolean }>) => {
    const translationKey = `reservation:EditPage.${isRecurring ? "saveSuccessRecurring" : "saveSuccess"}`;
    successToast({ text: t(translationKey) });
    onSuccess();
  };

  const editStaffReservation = async (vals: MutationInputParams) => {
    const { seriesName, workingMemo, ...rest } = vals;

    try {
      if (reservation.reservationSeries?.pk != null) {
        const { type, ...details } = rest;
        const reserveeType = convertReserveeType(rest.reserveeType);
        const reservationDetails = {
          ...details,
          reserveeType,
        };

        const input: ReservationSeriesUpdateMutationInput = {
          name: seriesName,
          pk: reservation.reservationSeries.pk,
          description: workingMemo,
          ageGroup: rest.ageGroup,
          reservationDetails,
        };
        const result = await recurringMutation({
          variables: {
            input,
          },
        });

        if (result.errors != null && result.errors.length > 0) {
          throw new ApolloError({ graphQLErrors: result.errors });
        }
        handleSuccess({ isRecurring: true });
      } else {
        if (!reservation.pk) {
          throw new Error("No reservation pk");
        }
        const variables = {
          input: {
            ...rest,
            pk: reservation.pk,
          },
          workingMemo: {
            pk: reservation.pk,
            workingMemo,
          },
        };
        await mutation({ variables });
        handleSuccess({ isRecurring: false });
      }
    } catch (err) {
      displayError(err);
    }
  };

  return editStaffReservation;
}

function convertReserveeType(type?: Maybe<ReserveeType>): ReserveeType | undefined {
  if (type == null) {
    return undefined;
  }
  switch (type) {
    case ReserveeType.Company:
      return ReserveeType.Company;
    case ReserveeType.Individual:
      return ReserveeType.Individual;
    case ReserveeType.Nonprofit:
      return ReserveeType.Nonprofit;
  }
}

export const USE_STAFF_RESERVATION_FRAGMENT = gql`
  fragment UseStaffReservation on ReservationNode {
    id
    pk
    reservationSeries {
      id
      pk
    }
  }
`;

export const UPDATE_STAFF_RESERVATION_MUTATION = gql`
  mutation UpdateStaffReservation(
    $input: ReservationStaffModifyMutationInput!
    $workingMemo: ReservationWorkingMemoMutationInput!
  ) {
    staffReservationModify(input: $input) {
      pk
    }
    updateReservationWorkingMemo(input: $workingMemo) {
      workingMemo
    }
  }
`;

export const UPDATE_STAFF_RECURRING_RESERVATION_MUTATION = gql`
  mutation UpdateReservationSeries($input: ReservationSeriesUpdateMutationInput!) {
    updateReservationSeries(input: $input) {
      pk
    }
  }
`;
