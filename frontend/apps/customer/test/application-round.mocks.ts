import { addMonths, addYears, startOfToday } from "date-fns";
import { createNodeId } from "ui/src/modules/helpers";
import {
  ApplicationFormType,
  ApplicationRoundReservationCreationStatusChoice,
  ApplicationRoundStatusChoice,
  TermsOfUseTypeChoices,
} from "@gql/gql-types";
import type { ApplicationRoundNode } from "@gql/gql-types";
import { createMockReservationUnit } from "./reservation-unit.mocks";
import { generateNameFragment, generateTextFragment } from "./test.gql.utils";

export type ApplicationRoundMockOptions = Partial<Omit<ApplicationRoundNode, "pk">> &
  Readonly<{
    pk?: number;
    /// The base date of the default application period. The default is the start of today.
    now?: Date;
    /// The application period. The default starts at `now` and lasts one year.
    applicationPeriod?: Readonly<{ beginsAt: Date; endsAt: Date }>;
    /// The notes in all three languages. Null removes them.
    notesWhenApplying?: string | null;
  }>;

/// Creates an application round with every field that a page or a component reads.
/// An option exists only for a change that touches more than one field, or a change that must keep fields in step.
/// Give the field itself for a change to one field.
export function createMockApplicationRound({
  pk = 1,
  now = startOfToday(),
  applicationPeriod = { beginsAt: now, endsAt: addYears(now, 1) },
  notesWhenApplying = "Notes when applying",
  ...overrides
}: ApplicationRoundMockOptions = {}): ApplicationRoundNode {
  return {
    id: createNodeId("ApplicationRoundNode", pk),
    pk,
    ...generateNameFragment(`ApplicationRound ${pk}`),
    ...getNotesWhenApplyingFields(notesWhenApplying),
    ...getApplicationPeriodFields(applicationPeriod),
    status: ApplicationRoundStatusChoice.Open,
    applicationForm: ApplicationFormType.DefaultForm,
    reservationUnits: Array.from({ length: 10 }, (_, i) => createMockReservationUnit({ pk: i + 1 })),
    reservationUnitCount: 10,
    applicationsCount: 0,
    confirmationDeadline: null,
    criteriaFi: null,
    criteriaEn: null,
    criteriaSv: null,
    handledAt: null,
    isSettingHandledAllowed: false,
    purposes: [1, 2, 3, 4, 5].map((purposePk) => ({
      id: createNodeId("PurposeNode", purposePk),
      pk: purposePk,
      rank: purposePk,
      ...generateNameFragment(`ReservationPurposeNode ${purposePk}`),
    })),
    reservationCreationStatus: ApplicationRoundReservationCreationStatusChoice.NotCompleted,
    sentAt: null,
    statusTimestamp: null,
    termsOfUse: {
      id: createNodeId("TermsOfUseNode", 1),
      pk: "recurring",
      termsType: TermsOfUseTypeChoices.Recurring,
      ...generateNameFragment("TermsOfUse"),
      ...generateTextFragment("Recurring Terms of Use"),
    },
    ...overrides,
  };
}

/// Sets the application period and the public display period to the same dates.
/// The reservation period starts one month after the application period starts, and lasts one year.
function getApplicationPeriodFields({
  beginsAt,
  endsAt,
}: Readonly<{ beginsAt: Date; endsAt: Date }>): Pick<
  ApplicationRoundNode,
  | "applicationPeriodBeginsAt"
  | "applicationPeriodEndsAt"
  | "publicDisplayBeginsAt"
  | "publicDisplayEndsAt"
  | "reservationPeriodBeginDate"
  | "reservationPeriodEndDate"
> {
  const reservationPeriodBeginDate = addMonths(beginsAt, 1);
  return {
    applicationPeriodBeginsAt: beginsAt.toISOString(),
    applicationPeriodEndsAt: endsAt.toISOString(),
    publicDisplayBeginsAt: beginsAt.toISOString(),
    publicDisplayEndsAt: endsAt.toISOString(),
    reservationPeriodBeginDate: reservationPeriodBeginDate.toISOString(),
    reservationPeriodEndDate: addYears(reservationPeriodBeginDate, 1).toISOString(),
  };
}

function getNotesWhenApplyingFields(
  notes: string | null
): Pick<ApplicationRoundNode, "notesWhenApplyingFi" | "notesWhenApplyingEn" | "notesWhenApplyingSv"> {
  return {
    notesWhenApplyingFi: notes == null ? null : `${notes} FI`,
    notesWhenApplyingEn: notes == null ? null : `${notes} EN`,
    notesWhenApplyingSv: notes == null ? null : `${notes} SV`,
  };
}
