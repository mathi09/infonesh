"use server";

import { requireUser } from "@/lib/auth";
import { db } from "@/lib/db";
import { revalidatePath } from "next/cache";
import { z } from "zod";

const schema = z.object({
  recipientEmail: z.string().trim().toLowerCase().email(),
  topic: z.string().trim().max(200).optional(),
  message: z.string().trim().max(1000).optional(),
});

export async function sendCollaborationRequest(formData: FormData) {
  const user = await requireUser();
  const parsed = schema.safeParse(Object.fromEntries(formData.entries()));
  if (!parsed.success) return;

  const recipient = await db.user.findUnique({ where: { email: parsed.data.recipientEmail } });
  if (!recipient || recipient.id === user.id) return;

  await db.collaboration.create({
    data: { requesterId: user.id, recipientId: recipient.id, topic: parsed.data.topic, message: parsed.data.message },
  });
  await db.notification.create({
    data: {
      userId: recipient.id,
      title: "New collaboration request",
      message: `${user.profile?.fullName ?? user.email} invited you to collaborate${parsed.data.topic ? ` on ${parsed.data.topic}` : ""}.`,
      type: "INFO",
    },
  });
  revalidatePath("/collaboration");
}

export async function respondToCollaboration(formData: FormData) {
  const user = await requireUser();
  const id = String(formData.get("id"));
  const status = String(formData.get("status"));
  if (!["ACCEPTED", "DECLINED"].includes(status)) return;

  const collab = await db.collaboration.findFirst({ where: { id, recipientId: user.id } });
  if (!collab) return;

  await db.collaboration.update({ where: { id }, data: { status } });
  revalidatePath("/collaboration");
}
