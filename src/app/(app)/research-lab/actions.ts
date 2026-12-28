"use server";

import { requireUser } from "@/lib/auth";
import { db } from "@/lib/db";
import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { z } from "zod";
import { generateIdeas, type IdeaLabInput } from "@/lib/heuristics/ideaLab";
import type { Construct } from "./framework-builder/FrameworkEditor";

export async function saveIdeaLabResult(input: IdeaLabInput) {
  const user = await requireUser();
  const ideas = generateIdeas(input);
  await db.aiIdea.create({
    data: {
      userId: user.id,
      discipline: input.discipline,
      topic: input.topic,
      country: input.country,
      population: input.population,
      method: input.method,
      sdg: input.sdg,
      generated: JSON.stringify(ideas),
    },
  });
  await db.aiInteraction.create({
    data: { userId: user.id, module: "IdeaLab", input: JSON.stringify(input), output: JSON.stringify(ideas.map((i) => i.title)) },
  });
}

const problemSchema = z.object({
  projectId: z.string().min(1),
  idealSituation: z.string().trim().max(1000).optional(),
  currentSituation: z.string().trim().max(1000).optional(),
  evidence: z.string().trim().max(1000).optional(),
  knowledgeGap: z.string().trim().max(1000).optional(),
  consequence: z.string().trim().max(1000).optional(),
  researchResponse: z.string().trim().max(1000).optional(),
});

export async function saveProblemStatement(formData: FormData) {
  const user = await requireUser();
  const parsed = problemSchema.safeParse(Object.fromEntries(formData.entries()));
  if (!parsed.success) return;

  const project = await db.researchProject.findFirst({
    where: { id: parsed.data.projectId, OR: [{ leaderId: user.id }, { members: { some: { userId: user.id } } }] },
  });
  if (!project) return;

  const { idealSituation, currentSituation, evidence, knowledgeGap, consequence, researchResponse } = parsed.data;
  const generatedStatement = [
    idealSituation ? `Ideally, ${idealSituation}` : "",
    currentSituation ? `However, in practice, ${currentSituation}` : "",
    evidence ? `This is evidenced by ${evidence}` : "",
    knowledgeGap ? `Existing literature has yet to fully explain ${knowledgeGap}` : "",
    consequence ? `Left unaddressed, this matters because ${consequence}` : "",
    researchResponse ? `This study responds to this gap by ${researchResponse}` : "",
  ]
    .filter(Boolean)
    .join(" ");

  const existing = await db.problemStatement.findFirst({ where: { projectId: parsed.data.projectId } });
  if (existing) {
    await db.problemStatement.update({
      where: { id: existing.id },
      data: { ...parsed.data, generatedStatement },
    });
  } else {
    await db.problemStatement.create({ data: { ...parsed.data, generatedStatement } });
  }
  revalidatePath("/research-lab/problem-builder");
}

const gapSchema = z.object({
  projectId: z.string().min(1),
  sourceText: z.string().trim().min(5).max(20000),
});

function classifyGapTypes(limitation: string, context: string, method: string, findings: string): string[] {
  const text = `${limitation} ${context} ${method} ${findings}`.toLowerCase();
  const gaps: string[] = [];
  if (/sample|population|respondent/.test(text)) gaps.push("Population Gap");
  if (/country|region|nation|geograph/.test(text)) gaps.push("Geographical Gap");
  if (/context|industry|sector/.test(text)) gaps.push("Contextual Gap");
  if (/method|qualitative|quantitative|longitudinal|cross-sectional/.test(text)) gaps.push("Methodological Gap");
  if (/theory|model|framework/.test(text)) gaps.push("Theoretical Gap");
  if (/mixed finding|inconsistent|contradict|conflicting/.test(text)) gaps.push("Contradictory Findings");
  if (/year|period|era|pre-pandemic|post-pandemic/.test(text)) gaps.push("Temporal Gap");
  if (/variable|construct|mediat|moderat/.test(text)) gaps.push("Variable Gap");
  if (gaps.length === 0) gaps.push("Empirical Gap");
  return Array.from(new Set(gaps));
}

export async function analyzeGaps(formData: FormData) {
  const user = await requireUser();
  const parsed = gapSchema.safeParse(Object.fromEntries(formData.entries()));
  if (!parsed.success) return;

  const project = await db.researchProject.findFirst({
    where: { id: parsed.data.projectId, OR: [{ leaderId: user.id }, { members: { some: { userId: user.id } } }] },
  });
  if (!project) return;

  const lines = parsed.data.sourceText.split("\n").map((l) => l.trim()).filter(Boolean);
  const rows = lines.map((line) => {
    const parts = line.split("|").map((p) => p.trim());
    const [study = "", context = "", theory = "", method = "", variables = "", findings = "", limitation = ""] = parts;
    const gapTypes = classifyGapTypes(limitation, context, method, findings);
    return { study, context, theory, method, variables, findings, limitation, gapTypes };
  });

  await db.gapAnalysis.create({
    data: {
      projectId: parsed.data.projectId,
      sourceText: parsed.data.sourceText,
      gapMatrix: JSON.stringify(rows),
    },
  });
  await db.aiInteraction.create({
    data: { userId: user.id, module: "GapAnalyzer", input: parsed.data.sourceText.slice(0, 2000), output: JSON.stringify(rows).slice(0, 2000) },
  });
  revalidatePath("/research-lab/gap-analyzer");
}

export interface FrameworkConnection {
  fromId: string;
  toId: string;
  type: "direct" | "mediation" | "moderation";
  moderatorOnEdge?: string; // "fromId->toId" this moderator acts on, for moderation edges
}

export async function saveFramework(formData: FormData) {
  const user = await requireUser();
  const projectId = String(formData.get("projectId") ?? "");
  const theoryBasis = String(formData.get("theoryBasis") ?? "").trim() || null;
  const constructs: Construct[] = JSON.parse(String(formData.get("constructs") ?? "[]"));

  const project = await db.researchProject.findFirst({
    where: { id: projectId, OR: [{ leaderId: user.id }, { members: { some: { userId: user.id } } }] },
  });
  if (!project) return;

  const ivs = constructs.filter((c) => c.type === "IV");
  const dvs = constructs.filter((c) => c.type === "DV");
  const mediators = constructs.filter((c) => c.type === "Mediator");
  const moderators = constructs.filter((c) => c.type === "Moderator");
  if (ivs.length === 0 || dvs.length === 0) return;
  const dv = dvs[0];

  const connections: FrameworkConnection[] = [];
  if (mediators.length === 0) {
    for (const iv of ivs) connections.push({ fromId: iv.id, toId: dv.id, type: "direct" });
  } else {
    for (const iv of ivs) {
      for (const med of mediators) connections.push({ fromId: iv.id, toId: med.id, type: "mediation" });
    }
    for (const med of mediators) connections.push({ fromId: med.id, toId: dv.id, type: "mediation" });
  }
  for (const mod of moderators) {
    const targetEdge = connections.find((c) => c.type === "direct" || (c.type === "mediation" && c.toId === dv.id));
    if (targetEdge) {
      connections.push({ fromId: mod.id, toId: dv.id, type: "moderation", moderatorOnEdge: `${targetEdge.fromId}->${targetEdge.toId}` });
    }
  }

  const byId = new Map(constructs.map((c) => [c.id, c]));
  const hypotheses: { code: string; statement: string; type: string; reasoning: string }[] = [];
  let n = 1;
  for (const c of connections) {
    if (c.type === "direct") {
      const from = byId.get(c.fromId)!;
      const to = byId.get(c.toId)!;
      hypotheses.push({
        code: `H${n++}`,
        statement: `${from.name} has a significant positive influence on ${to.name}.`,
        type: "direct",
        reasoning: theoryBasis ? `Grounded in ${theoryBasis}, ${from.name} is theorised as a direct antecedent of ${to.name}.` : `Proposed based on the conceptual link between ${from.name} and ${to.name} in this framework.`,
      });
    }
  }
  for (const med of mediators) {
    for (const iv of ivs) {
      hypotheses.push({
        code: `H${n++}`,
        statement: `${med.name} mediates the relationship between ${iv.name} and ${dv.name}.`,
        type: "mediation",
        reasoning: `${iv.name} is expected to influence ${dv.name} indirectly through ${med.name}.`,
      });
    }
  }
  for (const mod of moderators) {
    const iv = ivs[0];
    hypotheses.push({
      code: `H${n++}`,
      statement: `${mod.name} moderates the relationship between ${iv.name} and ${dv.name}.`,
      type: "moderation",
      reasoning: `The strength of the ${iv.name}-${dv.name} relationship is expected to vary depending on the level of ${mod.name}.`,
    });
  }

  const framework = await db.framework.create({
    data: {
      projectId,
      userId: user.id,
      constructs: JSON.stringify(constructs),
      connections: JSON.stringify(connections),
      theoryBasis,
      hypotheses: { create: hypotheses },
    },
  });

  revalidatePath("/research-lab/framework-builder");
  redirect(`/research-lab/framework-builder?projectId=${projectId}&frameworkId=${framework.id}`);
}
