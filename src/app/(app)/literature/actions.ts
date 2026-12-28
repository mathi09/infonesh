"use server";

import { requireUser } from "@/lib/auth";
import { db } from "@/lib/db";
import { revalidatePath } from "next/cache";
import { z } from "zod";

const itemSchema = z.object({
  projectId: z.string().optional(),
  articleTitle: z.string().trim().min(1).max(400),
  authors: z.string().trim().max(300).optional(),
  year: z.coerce.number().int().optional(),
  journal: z.string().trim().max(300).optional(),
  doi: z.string().trim().max(200).optional(),
  objective: z.string().trim().max(500).optional(),
  theory: z.string().trim().max(300).optional(),
  variables: z.string().trim().max(500).optional(),
  method: z.string().trim().max(200).optional(),
  sample: z.string().trim().max(200).optional(),
  country: z.string().trim().max(120).optional(),
  findings: z.string().trim().max(1000).optional(),
  limitations: z.string().trim().max(1000).optional(),
  gaps: z.string().trim().max(1000).optional(),
});

export async function addLiteratureItem(formData: FormData) {
  const user = await requireUser();
  const raw = Object.fromEntries(formData.entries());
  const parsed = itemSchema.safeParse({ ...raw, projectId: raw.projectId || undefined });
  if (!parsed.success) return;

  await db.literatureItem.create({ data: { ...parsed.data, userId: user.id } });
  revalidatePath("/literature");
}

export async function deleteLiteratureItem(formData: FormData) {
  const user = await requireUser();
  const id = String(formData.get("id"));
  await db.literatureItem.deleteMany({ where: { id, userId: user.id } });
  revalidatePath("/literature");
}
