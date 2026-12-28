"use server";

import { requireUser } from "@/lib/auth";
import { db } from "@/lib/db";
import { revalidatePath } from "next/cache";
import { z } from "zod";
import { GRANT_STATUSES } from "@/lib/constants";

const schema = z.object({
  title: z.string().trim().min(2).max(300),
  fundingAgency: z.string().trim().min(1).max(200),
  category: z.string().trim().max(120).optional(),
  amountRequested: z.coerce.number().nonnegative().optional(),
  projectId: z.string().optional(),
});

export async function createGrant(formData: FormData) {
  const user = await requireUser();
  const raw = Object.fromEntries(formData.entries());
  const parsed = schema.safeParse({ ...raw, projectId: raw.projectId || undefined });
  if (!parsed.success) return;

  await db.grant.create({ data: { ...parsed.data, piId: user.id } });
  revalidatePath("/grants");
}

export async function updateGrantStatus(formData: FormData) {
  const user = await requireUser();
  const id = String(formData.get("id"));
  const status = String(formData.get("status"));
  if (!GRANT_STATUSES.includes(status as (typeof GRANT_STATUSES)[number])) return;

  const grant = await db.grant.findFirst({ where: { id, piId: user.id } });
  if (!grant) return;

  await db.grant.update({ where: { id }, data: { status } });
  revalidatePath("/grants");
}
