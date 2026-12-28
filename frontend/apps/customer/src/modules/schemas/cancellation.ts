import { z } from "zod";
import { ReservationCancelReasonChoice } from "@gql/gql-types";

export const CancelFormSchema = z.object({
  reason: z.enum(ReservationCancelReasonChoice, { error: "forms:Required" }),
});

export type CancelFormValues = z.infer<typeof CancelFormSchema>;
