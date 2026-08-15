"use server";

import { requireUser } from "@/lib/auth";
import { db } from "@/lib/db";
import { revalidatePath } from "next/cache";
import { z } from "zod";

const schema = z.object({
  title: z.string().trim().min(1).max(200),
  type: z.string().trim().min(1).max(60),
  eventDate: z.string().min(1),
  notes: z.string().trim().max(1000).optional(),
});

export async function addEvent(formData: FormData) {
  const user = await requireUser();
  const parsed = schema.safeParse(Object.fromEntries(formData.entries()));
  if (!parsed.success) return;

  await db.calendarEvent.create({
    data: { userId: user.id, title: parsed.data.title, type: parsed.data.type, eventDate: new Date(parsed.data.eventDate), notes: parsed.data.notes },
  });
  revalidatePath("/calendar");
}

export async function deleteEvent(formData: FormData) {
  const user = await requireUser();
  const id = String(formData.get("id"));
  await db.calendarEvent.deleteMany({ where: { id, userId: user.id } });
  revalidatePath("/calendar");
}
