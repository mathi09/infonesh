"use server";

import { requireUser } from "@/lib/auth";
import { db } from "@/lib/db";
import { revalidatePath } from "next/cache";
import { z } from "zod";
import { IP_STATUSES } from "@/lib/constants";

const impactSchema = z.object({
  type: z.string().trim().min(1).max(60),
  title: z.string().trim().min(1).max(300),
  description: z.string().trim().max(1000).optional(),
  year: z.coerce.number().int().optional(),
  projectId: z.string().optional(),
});

export async function addImpactRecord(formData: FormData) {
  const user = await requireUser();
  const raw = Object.fromEntries(formData.entries());
  const parsed = impactSchema.safeParse({ ...raw, projectId: raw.projectId || undefined });
  if (!parsed.success) return;

  await db.impactRecord.create({ data: { ...parsed.data, userId: user.id } });
  revalidatePath("/impact");
}

const sdgSchema = z.object({
  projectId: z.string().min(1),
  sdgNumber: z.coerce.number().int().min(1).max(17),
});

export async function linkSdg(formData: FormData) {
  const user = await requireUser();
  const parsed = sdgSchema.safeParse(Object.fromEntries(formData.entries()));
  if (!parsed.success) return;

  const project = await db.researchProject.findFirst({ where: { id: parsed.data.projectId, leaderId: user.id } });
  if (!project) return;

  const existing = await db.sdgLink.findFirst({ where: { projectId: parsed.data.projectId, sdgNumber: parsed.data.sdgNumber } });
  if (!existing) {
    await db.sdgLink.create({ data: parsed.data });
  }
  revalidatePath("/impact");
}

const ipSchema = z.object({
  type: z.string().trim().min(1).max(60),
  title: z.string().trim().min(1).max(300),
  status: z.enum(IP_STATUSES as unknown as [string, ...string[]]),
});

export async function addIpRecord(formData: FormData) {
  const user = await requireUser();
  const parsed = ipSchema.safeParse(Object.fromEntries(formData.entries()));
  if (!parsed.success) return;

  await db.intellectualProperty.create({ data: { ...parsed.data, userId: user.id } });
  revalidatePath("/impact");
}

const consultancySchema = z.object({
  projectTitle: z.string().trim().min(1).max(300),
  organisation: z.string().trim().min(1).max(200),
  industry: z.string().trim().max(120).optional(),
  value: z.coerce.number().nonnegative().optional(),
});

export async function addConsultancy(formData: FormData) {
  const user = await requireUser();
  const parsed = consultancySchema.safeParse(Object.fromEntries(formData.entries()));
  if (!parsed.success) return;

  await db.consultancy.create({ data: { ...parsed.data, userId: user.id } });
  revalidatePath("/impact");
}
