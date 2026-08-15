"use server";

import { requireUser } from "@/lib/auth";
import { db } from "@/lib/db";
import { revalidatePath } from "next/cache";
import { answerMentorQuestion } from "@/lib/heuristics/mentor";

export async function askMentor(formData: FormData) {
  const user = await requireUser();
  const question = String(formData.get("question") ?? "").trim();
  if (!question) return;

  const answer = await answerMentorQuestion(user.id, question);
  await db.aiInteraction.create({ data: { userId: user.id, module: "ResearchMentor", input: question, output: answer } });
  revalidatePath("/mentor");
}
