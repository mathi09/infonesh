import { db } from "@/lib/db";
import { tokenize, jaccard } from "./text";

export interface AsjcSuggestion {
  code: number;
  description: string;
  supergroup: string | null;
  score: number;
}

export async function suggestAsjcCodes(text: string, limit = 8): Promise<AsjcSuggestion[]> {
  const queryTokens = new Set(tokenize(text));
  if (queryTokens.size === 0) return [];

  const categories = await db.asjcCategory.findMany();

  const scored = categories
    .map((c) => {
      const descTokens = new Set(tokenize(c.description));
      const score = jaccard(queryTokens, descTokens);
      return { code: c.code, description: c.description, supergroup: c.supergroup, score };
    })
    .filter((c) => c.score > 0)
    .sort((a, b) => b.score - a.score);

  return scored.slice(0, limit);
}
