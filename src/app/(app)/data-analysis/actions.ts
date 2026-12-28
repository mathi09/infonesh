"use server";

import { requireUser } from "@/lib/auth";
import { db } from "@/lib/db";
import { revalidatePath } from "next/cache";
import { z } from "zod";

async function assertOwnership(projectId: string, userId: string) {
  const project = await db.researchProject.findFirst({
    where: { id: projectId, OR: [{ leaderId: userId }, { members: { some: { userId } } }] },
  });
  if (!project) throw new Error("Not authorized.");
  return project;
}

const trackerSchema = z.object({
  projectId: z.string(),
  population: z.string().trim().max(200).optional(),
  targetSample: z.coerce.number().int().nonnegative(),
  invitationsSent: z.coerce.number().int().nonnegative(),
  responses: z.coerce.number().int().nonnegative(),
  validResponses: z.coerce.number().int().nonnegative(),
  rejectedResponses: z.coerce.number().int().nonnegative(),
});

export async function updateDataCollection(formData: FormData) {
  const user = await requireUser();
  const parsed = trackerSchema.safeParse(Object.fromEntries(formData.entries()));
  if (!parsed.success) return;
  await assertOwnership(parsed.data.projectId, user.id);

  const { projectId, ...data } = parsed.data;
  await db.dataCollectionTracker.upsert({
    where: { projectId },
    update: data,
    create: { projectId, ...data },
  });
  revalidatePath("/data-analysis");
}

const questionnaireSchema = z.object({
  projectId: z.string(),
  construct: z.string().trim().min(1).max(120),
  definition: z.string().trim().max(500).optional(),
  item: z.string().trim().min(1).max(500),
  source: z.string().trim().max(200).optional(),
  scale: z.string().trim().max(60),
});

export async function addQuestionnaireItem(formData: FormData) {
  const user = await requireUser();
  const parsed = questionnaireSchema.safeParse(Object.fromEntries(formData.entries()));
  if (!parsed.success) return;
  await assertOwnership(parsed.data.projectId, user.id);

  await db.questionnaireItem.create({ data: parsed.data });
  revalidatePath("/data-analysis");
}

const ethicsSchema = z.object({
  projectId: z.string(),
  approvalNumber: z.string().trim().max(120).optional(),
  approvalDate: z.string().optional(),
  expiryDate: z.string().optional(),
  notes: z.string().trim().max(1000).optional(),
  consentFormOnFile: z.string().optional(),
  participantInfoSheetOnFile: z.string().optional(),
});

export async function updateEthics(formData: FormData) {
  const user = await requireUser();
  const parsed = ethicsSchema.safeParse(Object.fromEntries(formData.entries()));
  if (!parsed.success) return;
  await assertOwnership(parsed.data.projectId, user.id);

  const { projectId, approvalDate, expiryDate, consentFormOnFile, participantInfoSheetOnFile, ...rest } = parsed.data;
  const data = {
    ...rest,
    approvalDate: approvalDate ? new Date(approvalDate) : null,
    expiryDate: expiryDate ? new Date(expiryDate) : null,
    consentFormOnFile: consentFormOnFile === "on",
    participantInfoSheetOnFile: participantInfoSheetOnFile === "on",
  };

  await db.ethicsApproval.upsert({
    where: { projectId },
    update: data,
    create: { projectId, ...data },
  });
  revalidatePath("/data-analysis");
}

const RESULT_INTERPRETATIONS: Record<string, string> = {
  Descriptive: "Descriptive statistics summarise the sample (means, frequencies, SD) — they describe, they do not test relationships.",
  Reliability: "Cronbach's Alpha / Composite Reliability ≥ .70 suggests acceptable internal consistency of the construct's items.",
  Regression: "A significant beta coefficient indicates a statistically detected relationship — direction and theory must justify practical meaning.",
  ANOVA: "A significant F-statistic indicates at least one group mean differs — post-hoc tests are needed to identify which.",
  Mediation: "A significant indirect effect (bootstrapped CI excluding zero) supports mediation — report both direct and indirect effects.",
  Moderation: "A significant interaction term indicates the relationship strength changes across levels of the moderator.",
  CFA: "Acceptable fit indices (e.g. CFI > .90, RMSEA < .08) support the measurement model — always report multiple fit indices.",
  SEM: "Structural path significance tests your hypothesised relationships — report both measurement and structural model fit.",
  "PLS-SEM": "Bootstrapped path coefficients and their significance test structural hypotheses; also report R², Q² and f².",
  Thematic: "Themes represent patterns of shared meaning across your dataset — report the coding process and illustrative quotes.",
};

const analysisSchema = z.object({
  projectId: z.string(),
  analysisType: z.string().trim().min(1),
  resultSummary: z.string().trim().min(1).max(3000),
});

export async function addAnalysisRecord(formData: FormData) {
  const user = await requireUser();
  const parsed = analysisSchema.safeParse(Object.fromEntries(formData.entries()));
  if (!parsed.success) return;
  await assertOwnership(parsed.data.projectId, user.id);

  const interpretationNote = RESULT_INTERPRETATIONS[parsed.data.analysisType] ?? null;

  await db.analysisRecord.create({
    data: { ...parsed.data, userId: user.id, interpretationNote },
  });
  revalidatePath("/data-analysis");
}
