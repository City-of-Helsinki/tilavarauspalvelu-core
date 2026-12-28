import React, { useState } from "react";
import type { UseFormReturn } from "react-hook-form";
import { gql } from "@apollo/client";
import { Button, ButtonVariant, IconArrowLeft, IconCross, LoadingSpinner } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import ErrorComponent from "next/error";
import { useRouter } from "next/router";
import styled from "styled-components";
import { ButtonLikeLink } from "@ui/components/ButtonLikeLink";
import { errorToast } from "@ui/components/toast";
import { useDisplayError } from "@ui/hooks";
import { getValidationErrors } from "@ui/modules/apollo/helpers";
import { breakpoints } from "@ui/modules/const";
import type { OptionsRecord } from "@ui/types";
import { useAdjustReservationTimeMutation } from "@gql/gql-types";
import type { EditPageReservationFragment } from "@gql/gql-types";
import { AcceptTerms } from "@/components/AcceptTerms";
import { ReservationInfoCard, SummaryGeneralFields, SummaryReserveeFields } from "@/components/reservation";
import { useReservationPrice } from "@/hooks";
import { convertReservationFormToApi } from "@/modules/reservation";
import type { PendingReservationFormType } from "@/modules/schemas/reservationUnit";
import { getReservationPath } from "@/modules/urls";

type EditStep1Props = Readonly<{
  reservation: EditPageReservationFragment;
  options: OptionsRecord;
  onBack: () => void;
  form: UseFormReturn<PendingReservationFormType>;
}>;

const Actions = styled.div`
  display: flex;
  flex-flow: row wrap;
  gap: var(--spacing-m);

  & > * {
    flex-grow: 1;
  }

  & > :last-child {
    width: 100%;
    order: 1;
  }

  & > :not(:last-child) {
    order: 2;
  }

  @media (min-width: ${breakpoints.s}) {
    & > * {
      flex-grow: unset;
      order: unset;
    }

    & > :not(:last-child) {
      order: unset;
    }

    & > :last-child {
      margin-left: auto;
      width: auto;
      order: unset;
    }
  }
`;

const StyledReservationInfoCard = styled(ReservationInfoCard)`
  grid-row: 2;
  @media (min-width: ${breakpoints.m}) {
    grid-row: 1 / span 2;
  }
`;

const StyledForm = styled.form`
  display: flex;
  flex-direction: column;
  gap: var(--spacing-m);
  @media (min-width: ${breakpoints.m}) {
    grid-row: 2 / -1;
    grid-column: 1 / span 1;
  }
`;

export function EditStep1({ reservation, options, onBack, form }: EditStep1Props): React.ReactElement {
  const { t } = useTranslation();

  const reservationUnit = reservation.reservationUnit;

  const [isTermsAccepted, setIsTermsAccepted] = useState({
    space: false,
    service: false,
  });

  const handleTermsAcceptedChange = (key: "service" | "space", val: boolean) => {
    setIsTermsAccepted({ ...isTermsAccepted, [key]: val });
  };

  const {
    handleSubmit,
    watch,
    formState: { isSubmitting },
  } = form;
  const router = useRouter();
  const displayError = useDisplayError();

  const [mutation, { loading }] = useAdjustReservationTimeMutation();

  const isLoading = loading || isSubmitting;

  const onSubmit = async (formValues: PendingReservationFormType) => {
    if (!termsAccepted) {
      errorToast({
        text: t("reservationCalendar:errors.termsNotAccepted"),
      });
      return;
    }
    const times = convertReservationFormToApi(formValues);
    if (reservation.pk == null || times == null) {
      return;
    }
    try {
      const input = { pk: reservation.pk, ...times };
      await mutation({
        variables: {
          input,
        },
      });
      await router.push(`${getReservationPath(reservation.pk)}?timeUpdated=true`);
    } catch (err) {
      displayError(err);
      // Another reservation took the time. Go back to the calendar, so the user can choose another time.
      const isOverlap = getValidationErrors(err).some((e) => e.validation_code === "OVERLAPPING_RESERVATIONS");
      if (isOverlap) {
        onBack();
      }
    }
  };

  const termsAccepted = isTermsAccepted.space && isTermsAccepted.service;

  // We need to modify reservation because we want to show the new time
  const apiValues = convertReservationFormToApi(watch());
  // NOTE enforce no unknown keys to avoid mistakes in the key names
  const modifiedReservation: typeof reservation = {
    ...reservation,
    beginsAt: apiValues?.beginsAt ?? reservation.beginsAt,
    endsAt: apiValues?.endsAt ?? reservation.endsAt,
  };
  const { reservationPrice } = useReservationPrice(reservationUnit?.pk, {
    start: new Date(modifiedReservation.beginsAt),
    end: new Date(modifiedReservation.endsAt),
  });

  if (reservationUnit == null) {
    return <ErrorComponent statusCode={404} />;
  }

  return (
    <>
      <StyledReservationInfoCard reservation={modifiedReservation} reservationPrice={reservationPrice} bgColor="gold" />
      <StyledForm onSubmit={handleSubmit(onSubmit)}>
        <SummaryGeneralFields reservation={reservation} options={options} />
        <SummaryReserveeFields reservation={reservation} options={options} />
        <AcceptTerms
          reservationUnit={reservationUnit}
          isTermsAccepted={isTermsAccepted}
          setIsTermsAccepted={handleTermsAcceptedChange}
        />
        <Actions>
          <Button
            variant={ButtonVariant.Secondary}
            iconStart={<IconArrowLeft />}
            onClick={onBack}
            data-testid="reservation-edit__button--back"
          >
            {t("common:prev")}
          </Button>
          <ButtonLikeLink
            href={getReservationPath(reservation.pk)}
            size="large"
            data-testid="reservation-edit__button--cancel"
          >
            <IconCross />
            {t("common:stop")}
          </ButtonLikeLink>
          <Button
            type="submit"
            variant={isLoading ? ButtonVariant.Clear : ButtonVariant.Primary}
            iconStart={isLoading ? <LoadingSpinner small /> : undefined}
            disabled={!termsAccepted || isLoading}
            data-testid="reservation__button--continue"
          >
            {t("reservation:saveNewTime")}
          </Button>
        </Actions>
      </StyledForm>
    </>
  );
}

export const ADJUST_RESERVATION_TIME = gql`
  mutation AdjustReservationTime($input: ReservationAdjustTimeMutationInput!) {
    adjustReservationTime(input: $input) {
      pk
      state
      beginsAt
      endsAt
    }
  }
`;
