import { z } from "zod";

export const ResourceUpdateSchema = z.object({
  nameFi: z.string().max(80).min(1, { error: "Required" }),
  nameSv: z.string().max(80).nullish(),
  nameEn: z.string().max(80).nullish(),
  // Optional, because the create mutation cannot have it. The update mutation requires it.
  pk: z.number().min(1).optional(),
  space: z.number({ error: "Required" }).min(1, { error: "Required" }),
});

export type ResourceUpdateForm = z.infer<typeof ResourceUpdateSchema>;
