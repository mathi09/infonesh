"use server";

import { requireUser } from "@/lib/auth";
import { db } from "@/lib/db";
import { revalidatePath } from "next/cache";
import { z } from "zod";

const addSchema = z.object({
  journalId: z.string().min(1),
  category: z.string().trim().max(80).optional(),
  notes: z.string().trim().max(2000).optional(),
});

export async function addToWatchlist(formData: FormData) {
  const user = await requireUser();
  const parsed = addSchema.safeParse({
    journalId: formData.get("journalId"),
    category: formData.get("category") || undefined,
    notes: formData.get("notes") || undefined,
  });
  if (!parsed.success) return;

  await db.journalWatchlist.upsert({
    where: { userId_journalId: { userId: user.id, journalId: parsed.data.journalId } },
    update: { category: parsed.data.category, notes: parsed.data.notes },
    create: {
      userId: user.id,
      journalId: parsed.data.journalId,
      category: parsed.data.category,
      notes: parsed.data.notes,
    },
  });

  revalidatePath("/journals/watchlist");
  revalidatePath("/journals");
}

export async function removeFromWatchlist(formData: FormData) {
  const user = await requireUser();
  const journalId = String(formData.get("journalId") ?? "");
  if (!journalId) return;

  await db.journalWatchlist.deleteMany({ where: { userId: user.id, journalId } });
  revalidatePath("/journals/watchlist");
  revalidatePath("/journals");
}
