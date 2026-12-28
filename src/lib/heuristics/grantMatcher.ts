import { db } from "@/lib/db";
import { tokenize, jaccard } from "./text";

export async function matchGrantOpportunities(profileText: string, limit = 10) {
  const queryTokens = new Set(tokenize(profileText));
  const opportunities = await db.grantOpportunity.findMany();

  const scored = opportunities.map((o) => {
    const fieldText = [o.title, o.category, o.keywords, o.description].filter(Boolean).join(" ");
    const score = jaccard(queryTokens, new Set(tokenize(fieldText)));
    return { opportunity: o, score };
  });

  return scored.sort((a, b) => b.score - a.score).slice(0, limit);
}
