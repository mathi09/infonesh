"use server";

import { requireUser } from "@/lib/auth";
import { db } from "@/lib/db";
import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { z } from "zod";
import { PROJECT_STATUSES } from "@/lib/constants";

const createSchema = z.object({
  title: z.string().trim().min(3).max(200),
  description: z.string().trim().max(3000).optional(),
  discipline: z.string().trim().max(120).optional(),
  keywords: z.string().trim().max(500).optional(),
  funding: z.string().trim().max(200).optional(),
  budget: z.coerce.number().nonnegative().optional(),
});

export async function createProject(formData: FormData) {
  const user = await requireUser();
  const parsed = createSchema.safeParse(Object.fromEntries(formData.entries()));
  if (!parsed.success) return;

  const project = await db.researchProject.create({
    data: { ...parsed.data, leaderId: user.id },
  });

  revalidatePath("/projects");
  redirect(`/projects/${project.id}`);
}

async function assertOwnership(projectId: string, userId: string) {
  const project = await db.researchProject.findFirst({
    where: { id: projectId, OR: [{ leaderId: userId }, { members: { some: { userId } } }] },
  });
  if (!project) throw new Error("Not authorized to modify this project.");
  return project;
}

export async function updateProjectStatus(formData: FormData) {
  const user = await requireUser();
  const projectId = String(formData.get("projectId"));
  const status = String(formData.get("status"));
  if (!PROJECT_STATUSES.includes(status as (typeof PROJECT_STATUSES)[number])) return;
  await assertOwnership(projectId, user.id);

  await db.researchProject.update({ where: { id: projectId }, data: { status } });
  revalidatePath(`/projects/${projectId}`);
  revalidatePath("/projects");
}

export async function updateCompletion(formData: FormData) {
  const user = await requireUser();
  const projectId = String(formData.get("projectId"));
  const completion = Math.max(0, Math.min(100, parseInt(String(formData.get("completion")), 10) || 0));
  await assertOwnership(projectId, user.id);

  await db.researchProject.update({ where: { id: projectId }, data: { completion } });
  revalidatePath(`/projects/${projectId}`);
}

const milestoneSchema = z.object({
  projectId: z.string(),
  title: z.string().trim().min(2).max(200),
  dueDate: z.string().optional(),
});

export async function addMilestone(formData: FormData) {
  const user = await requireUser();
  const parsed = milestoneSchema.safeParse(Object.fromEntries(formData.entries()));
  if (!parsed.success) return;
  await assertOwnership(parsed.data.projectId, user.id);

  await db.milestone.create({
    data: {
      projectId: parsed.data.projectId,
      title: parsed.data.title,
      dueDate: parsed.data.dueDate ? new Date(parsed.data.dueDate) : null,
    },
  });
  revalidatePath(`/projects/${parsed.data.projectId}`);
}

export async function toggleMilestone(formData: FormData) {
  const user = await requireUser();
  const milestoneId = String(formData.get("milestoneId"));
  const projectId = String(formData.get("projectId"));
  await assertOwnership(projectId, user.id);

  const milestone = await db.milestone.findUnique({ where: { id: milestoneId } });
  if (!milestone) return;

  await db.milestone.update({
    where: { id: milestoneId },
    data: { completed: !milestone.completed, completedAt: !milestone.completed ? new Date() : null },
  });
  revalidatePath(`/projects/${projectId}`);
}

export async function addMemberByEmail(formData: FormData) {
  const user = await requireUser();
  const projectId = String(formData.get("projectId"));
  const email = String(formData.get("email")).trim().toLowerCase();
  const role = String(formData.get("role") || "Co-Researcher");
  await assertOwnership(projectId, user.id);

  const member = await db.user.findUnique({ where: { email } });
  if (!member) return;

  await db.projectMember.upsert({
    where: { projectId_userId: { projectId, userId: member.id } },
    update: { role },
    create: { projectId, userId: member.id, role },
  });
  revalidatePath(`/projects/${projectId}`);
}
