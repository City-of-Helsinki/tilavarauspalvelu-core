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

/// Builds an application round with every field that a page or a component reads.
/// A method exists only for a change that touches more than one field, or a change that must keep fields in step.
/// Use `with` for a change to one field.
export class ApplicationRoundBuilder {
  private round: ApplicationRoundNode;

  constructor({ pk = 1, now = startOfToday() }: { pk?: number; now?: Date } = {}) {
    this.round = {
      id: createNodeId("ApplicationRoundNode", pk),
      pk,
      ...generateNameFragment(`ApplicationRound ${pk}`),
      notesWhenApplyingFi: null,
      notesWhenApplyingEn: null,
      notesWhenApplyingSv: null,
      reservationPeriodBeginDate: "",
      reservationPeriodEndDate: "",
      publicDisplayBeginsAt: "",
      publicDisplayEndsAt: "",
      applicationPeriodBeginsAt: "",
      applicationPeriodEndsAt: "",
      status: ApplicationRoundStatusChoice.Open,
      applicationForm: ApplicationFormType.DefaultForm,
      reservationUnits: Array.from({ length: 10 }, (_, i) => createMockReservationUnit({ pk: i + 1 })),
      reservationUnitCount: 10,
      applicationsCount: 0,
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
    };
    this.withApplicationPeriod({ beginsAt: now, endsAt: addYears(now, 1) });
    this.withNotesWhenApplying("Notes when applying");
  }

  /// Sets the application period and the public display period to the same dates.
  /// The reservation period starts one month after the application period starts, and lasts one year.
  withApplicationPeriod({ beginsAt, endsAt }: { beginsAt: Date; endsAt: Date }): this {
    const reservationPeriodBeginDate = addMonths(beginsAt, 1);
    return this.with({
      applicationPeriodBeginsAt: beginsAt.toISOString(),
      applicationPeriodEndsAt: endsAt.toISOString(),
      publicDisplayBeginsAt: beginsAt.toISOString(),
      publicDisplayEndsAt: endsAt.toISOString(),
      reservationPeriodBeginDate: reservationPeriodBeginDate.toISOString(),
      reservationPeriodEndDate: addYears(reservationPeriodBeginDate, 1).toISOString(),
    });
  }

  /// Sets the notes in all three languages. Null removes them.
  withNotesWhenApplying(notes: string | null): this {
    return this.with({
      notesWhenApplyingFi: notes == null ? null : `${notes} FI`,
      notesWhenApplyingEn: notes == null ? null : `${notes} EN`,
      notesWhenApplyingSv: notes == null ? null : `${notes} SV`,
    });
  }

  with(overrides: Partial<ApplicationRoundNode>): this {
    this.round = { ...this.round, ...overrides };
    return this;
  }

  build(): ApplicationRoundNode {
    return this.round;
  }
}
