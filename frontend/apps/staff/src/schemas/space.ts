import { z } from "zod";

export const SpaceUpdateSchema = z.object({
  nameFi: z.string().max(80).min(1, { error: "Required" }),
  nameSv: z.string().max(80),
  nameEn: z.string().max(80),
  surfaceArea: z
    .number()
    .int({ error: "integer" })
    .min(1, { error: "Number must be greater than or equal to 1" })
    .nullish(),
  maxPersons: z
    .number()
    .int({ error: "integer" })
    .min(1, { error: "Number must be greater than or equal to 1" })
    .nullish(),
  unit: z.number(),
  // Optional, because the create mutation cannot have it. The update mutation requires it.
  pk: z.number().optional(),
  parent: z.number().nullable(),
  code: z.string().nullish(),
});

export type SpaceUpdateForm = z.infer<typeof SpaceUpdateSchema>;
