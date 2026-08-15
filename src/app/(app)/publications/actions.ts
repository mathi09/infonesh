"use server";

import { requireUser } from "@/lib/auth";
import { db } from "@/lib/db";
import { revalidatePath } from "next/cache";
import { z } from "zod";
import { PUBLICATION_TYPES, INDEXING_TYPES } from "@/lib/constants";

const schema = z.object({
  title: z.string().trim().min(2).max(400),
  type: z.enum(PUBLICATION_TYPES as unknown as [string, ...string[]]),
  indexing: z.enum(INDEXING_TYPES as unknown as [string, ...string[]]),
  journalName: z.string().trim().max(300).optional(),
  year: z.coerce.number().int().optional(),
  doi: z.string().trim().max(150).optional(),
  citations: z.coerce.number().int().nonnegative().optional(),
});

export async function addPublication(formData: FormData) {
  const user = await requireUser();
  const parsed = schema.safeParse(Object.fromEntries(formData.entries()));
  if (!parsed.success) return;

  await db.publication.create({
    data: {
      ...parsed.data,
      authors: { create: { userId: user.id, authorOrder: 1 } },
    },
  });
  revalidatePath("/publications");
  revalidatePath("/dashboard");
}

export async function deletePublication(formData: FormData) {
  const user = await requireUser();
  const id = String(formData.get("id"));
  const owns = await db.publicationAuthor.findFirst({ where: { publicationId: id, userId: user.id } });
  if (!owns) return;
  await db.publication.delete({ where: { id } });
  revalidatePath("/publications");
}
