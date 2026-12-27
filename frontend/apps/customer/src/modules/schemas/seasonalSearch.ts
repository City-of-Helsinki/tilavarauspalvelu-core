import { z } from "zod";

export const SeasonalSearchFormSchema = z.object({
  personsAllowed: z
    .number()
    .int({ error: "forms:integerNumPersons" })
    .min(1, { error: "forms:minNumPersons" })
    .nullable(),
  units: z.array(z.number()),
  reservationUnitTypes: z.array(z.number()),
  intendedUses: z.array(z.number()),
  textSearch: z.string(),
  accessTypes: z.array(z.string()),
});

export type SeasonalSearchFormValues = z.infer<typeof SeasonalSearchFormSchema>;
