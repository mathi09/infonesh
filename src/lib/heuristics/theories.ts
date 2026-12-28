import { db } from "@/lib/db";
import { tokenize, jaccard } from "./text";

export async function suggestTheories(text: string, limit = 5) {
  const queryTokens = new Set(tokenize(text));
  if (queryTokens.size === 0) return [];

  const theories = await db.theory.findMany();
  const scored = theories
    .map((t) => {
      const fieldText = [t.explanation, t.constructs, t.contexts, t.applications, t.field].filter(Boolean).join(" ");
      const score = jaccard(queryTokens, new Set(tokenize(fieldText)));
      return { theory: t, score };
    })
    .filter((s) => s.score > 0)
    .sort((a, b) => b.score - a.score);

  return scored.slice(0, limit);
}
