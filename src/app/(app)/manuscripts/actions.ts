"use server";

import { requireUser } from "@/lib/auth";
import { db } from "@/lib/db";
import { revalidatePath } from "next/cache";
import { z } from "zod";
import { MANUSCRIPT_STATUSES } from "@/lib/constants";

const createSchema = z.object({
  title: z.string().trim().min(2).max(300),
  projectId: z.string().optional(),
  abstract: z.string().trim().max(3000).optional(),
});

export async function createManuscript(formData: FormData) {
  const user = await requireUser();
  const raw = Object.fromEntries(formData.entries());
  const parsed = createSchema.safeParse({ ...raw, projectId: raw.projectId || undefined });
  if (!parsed.success) return;

  await db.manuscript.create({
    data: { ...parsed.data, correspondingAuthorId: user.id },
  });
  revalidatePath("/manuscripts");
}

export async function updateManuscriptStatus(formData: FormData) {
  const user = await requireUser();
  const id = String(formData.get("id"));
  const status = String(formData.get("status"));
  if (!MANUSCRIPT_STATUSES.includes(status as (typeof MANUSCRIPT_STATUSES)[number])) return;

  const manuscript = await db.manuscript.findFirst({ where: { id, correspondingAuthorId: user.id } });
  if (!manuscript) return;

  const data: Record<string, unknown> = { status };
  if (status === "SUBMITTED" && !manuscript.submissionDate) data.submissionDate = new Date();
  if (status === "ACCEPTED" && !manuscript.acceptanceDate) data.acceptanceDate = new Date();
  if (status === "PUBLISHED" && !manuscript.publicationDate) data.publicationDate = new Date();

  await db.manuscript.update({ where: { id }, data });
  revalidatePath("/manuscripts");
  revalidatePath(`/manuscripts/${id}`);
}

const detailSchema = z.object({
  id: z.string(),
  manuscriptRef: z.string().trim().max(80).optional(),
  doi: z.string().trim().max(120).optional(),
  revisionDeadline: z.string().optional(),
});

export async function updateManuscriptDetails(formData: FormData) {
  const user = await requireUser();
  const raw = Object.fromEntries(formData.entries());
  const parsed = detailSchema.safeParse(raw);
  if (!parsed.success) return;

  const manuscript = await db.manuscript.findFirst({ where: { id: parsed.data.id, correspondingAuthorId: user.id } });
  if (!manuscript) return;

  await db.manuscript.update({
    where: { id: parsed.data.id },
    data: {
      manuscriptRef: parsed.data.manuscriptRef,
      doi: parsed.data.doi,
      revisionDeadline: parsed.data.revisionDeadline ? new Date(parsed.data.revisionDeadline) : null,
    },
  });
  revalidatePath(`/manuscripts/${parsed.data.id}`);
}

const commentSchema = z.object({
  manuscriptId: z.string(),
  reviewerNo: z.coerce.number().int().min(1),
  comment: z.string().trim().min(1).max(2000),
});

export async function addReviewerComment(formData: FormData) {
  const user = await requireUser();
  const parsed = commentSchema.safeParse(Object.fromEntries(formData.entries()));
  if (!parsed.success) return;

  const manuscript = await db.manuscript.findFirst({ where: { id: parsed.data.manuscriptId, correspondingAuthorId: user.id } });
  if (!manuscript) return;

  await db.reviewerComment.create({ data: parsed.data });
  revalidatePath(`/manuscripts/${parsed.data.manuscriptId}`);
}

export async function respondToComment(formData: FormData) {
  const user = await requireUser();
  const commentId = String(formData.get("commentId"));
  const manuscriptId = String(formData.get("manuscriptId"));
  const authorResponse = String(formData.get("authorResponse") ?? "");
  const revisionMade = String(formData.get("revisionMade") ?? "");
  const pageNumber = String(formData.get("pageNumber") ?? "");

  const manuscript = await db.manuscript.findFirst({ where: { id: manuscriptId, correspondingAuthorId: user.id } });
  if (!manuscript) return;

  await db.reviewerComment.update({
    where: { id: commentId },
    data: { authorResponse, revisionMade, pageNumber, status: "Addressed" },
  });
  revalidatePath(`/manuscripts/${manuscriptId}`);
}
