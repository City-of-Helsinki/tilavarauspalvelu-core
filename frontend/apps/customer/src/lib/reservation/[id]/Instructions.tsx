import { gql } from "@apollo/client";
import { useTranslation } from "next-i18next/pages";
import { getLocalizationLang, getTranslation } from "@ui/modules/helpers";
import { Sanitize } from "ui/src/components/Sanitize";
import { H4 } from "ui/src/styled";
import { ReservationStateChoice } from "@gql/gql-types";
import type { InstructionsFragment, Maybe } from "@gql/gql-types";

type InstructionsProps = Readonly<{
  reservation: InstructionsFragment;
}>;
export function Instructions({ reservation }: InstructionsProps): React.ReactElement | null {
  const { t, i18n } = useTranslation();

  const lang = getLocalizationLang(i18n.language);
  const instructionsKey = getReservationUnitInstructionsKey(reservation.state);

  const instructionsText =
    instructionsKey != null ? getTranslation(reservation.reservationUnit, instructionsKey, lang) : null;
  const showInstructions = instructionsKey != null && instructionsText != null && instructionsText !== "";

  if (!showInstructions) {
    return null;
  }

  return (
    <div>
      <H4 as="h2">{t("reservation:reservationInfo")}</H4>
      <Sanitize html={instructionsText} />
    </div>
  );
}

type InstructionsKey =
  | "reservationPendingInstructions"
  | "reservationCancelledInstructions"
  | "reservationConfirmedInstructions";

export function getReservationUnitInstructionsKey(
  state: Maybe<ReservationStateChoice> | undefined
): InstructionsKey | null {
  switch (state) {
    case ReservationStateChoice.Created:
    case ReservationStateChoice.RequiresHandling:
      return "reservationPendingInstructions";
    case ReservationStateChoice.Cancelled:
      return "reservationCancelledInstructions";
    case ReservationStateChoice.Confirmed:
      return "reservationConfirmedInstructions";
    case ReservationStateChoice.Denied:
    case ReservationStateChoice.WaitingForPayment:
    case null:
    case undefined:
      return null;
  }
}

export const INSTRUCTIONS_FRAGMENT = gql`
  fragment Instructions on ReservationNode {
    id
    state
    reservationUnit {
      id
      reservationPendingInstructionsFi
      reservationPendingInstructionsEn
      reservationPendingInstructionsSv
      reservationConfirmedInstructionsFi
      reservationConfirmedInstructionsEn
      reservationConfirmedInstructionsSv
      reservationCancelledInstructionsFi
      reservationCancelledInstructionsEn
      reservationCancelledInstructionsSv
    }
  }
`;
