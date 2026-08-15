"use server";

import { requireUser } from "@/lib/auth";
import { db } from "@/lib/db";
import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { z } from "zod";
import { analyzeParagraph } from "@/lib/heuristics/writingQuality";

const WRITING_SECTIONS = [
  "Abstract", "Introduction", "Problem Statement", "Literature Review", "Hypothesis Development",
  "Methodology", "Results", "Discussion", "Implications", "Conclusion", "Limitations", "Future Research",
];

const createSchema = z.object({
  title: z.string().trim().min(1).max(200),
  section: z.enum(WRITING_SECTIONS as [string, ...string[]]),
  projectId: z.string().optional(),
});

export async function createDocument(formData: FormData) {
  const user = await requireUser();
  const raw = Object.fromEntries(formData.entries());
  const parsed = createSchema.safeParse({ ...raw, projectId: raw.projectId || undefined });
  if (!parsed.success) return;

  const doc = await db.writingDocument.create({
    data: { userId: user.id, title: parsed.data.title, section: parsed.data.section, projectId: parsed.data.projectId },
  });
  redirect(`/writing/${doc.id}`);
}

export async function updateContent(formData: FormData) {
  const user = await requireUser();
  const id = String(formData.get("id"));
  const content = String(formData.get("content") ?? "");

  const doc = await db.writingDocument.findFirst({ where: { id, userId: user.id } });
  if (!doc) return;

  const { score } = analyzeParagraph(content);
  await db.writingDocument.update({ where: { id }, data: { content, qualityScore: score } });
  revalidatePath(`/writing/${id}`);
}

export async function updateChecklist(formData: FormData) {
  const user = await requireUser();
  const id = String(formData.get("id"));
  const doc = await db.writingDocument.findFirst({ where: { id, userId: user.id } });
  if (!doc) return;

  const keys = [
    "referencesVerified", "dataVerified", "quotationsVerified", "statisticalResultsChecked",
    "aiClaimsChecked", "journalGuidelinesReviewed", "aiDisclosureCompleted",
  ];
  const checklist: Record<string, boolean> = {};
  for (const k of keys) checklist[k] = formData.get(k) === "on";

  await db.writingDocument.update({ where: { id }, data: { integrityChecklist: JSON.stringify(checklist) } });
  revalidatePath(`/writing/${id}`);
}
