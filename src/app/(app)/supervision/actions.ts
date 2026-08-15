"use server";

import { requireUser } from "@/lib/auth";
import { db } from "@/lib/db";
import { revalidatePath } from "next/cache";
import { z } from "zod";
import { SUPERVISION_STAGES } from "@/lib/constants";

const addSchema = z.object({
  studentEmail: z.string().trim().toLowerCase().email(),
  programme: z.string().trim().max(20).optional(),
  thesisTitle: z.string().trim().max(300).optional(),
});

export async function addSupervisee(formData: FormData) {
  const user = await requireUser();
  const parsed = addSchema.safeParse(Object.fromEntries(formData.entries()));
  if (!parsed.success) return;

  const student = await db.user.findUnique({ where: { email: parsed.data.studentEmail } });
  if (!student) return;

  await db.supervision.upsert({
    where: { supervisorId_studentId: { supervisorId: user.id, studentId: student.id } },
    update: { programme: parsed.data.programme, thesisTitle: parsed.data.thesisTitle },
    create: {
      supervisorId: user.id,
      studentId: student.id,
      programme: parsed.data.programme,
      thesisTitle: parsed.data.thesisTitle,
    },
  });
  revalidatePath("/supervision");
}

export async function updateStage(formData: FormData) {
  const user = await requireUser();
  const id = String(formData.get("id"));
  const stage = String(formData.get("stage"));
  if (!SUPERVISION_STAGES.includes(stage as (typeof SUPERVISION_STAGES)[number])) return;

  const supervision = await db.supervision.findFirst({ where: { id, supervisorId: user.id } });
  if (!supervision) return;

  await db.supervision.update({ where: { id }, data: { stage } });
  revalidatePath(`/supervision/${id}`);
  revalidatePath("/supervision");
}

export async function addComment(formData: FormData) {
  const user = await requireUser();
  const supervisionId = String(formData.get("supervisionId"));
  const comment = String(formData.get("comment") ?? "").trim();
  if (!comment) return;

  const supervision = await db.supervision.findFirst({ where: { id: supervisionId, supervisorId: user.id } });
  if (!supervision) return;

  await db.supervisionComment.create({ data: { supervisionId, comment } });
  revalidatePath(`/supervision/${supervisionId}`);
}
