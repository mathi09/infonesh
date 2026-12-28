import { db } from "@/lib/db";
import type { Journal } from "@prisma/client";
import { tokenize, jaccard, overlapCount } from "./text";
import { suggestAsjcCodes } from "./asjc";

export interface JournalMatcherInput {
  title: string;
  abstract?: string;
  keywords?: string;
  discipline?: string;
  method?: string;
  country?: string;
  oaPreferred?: boolean;
}

export interface JournalMatch {
  journal: Journal;
  totalScore: number;
  breakdown: {
    topicSimilarity: number;
    keywordSimilarity: number;
    asjcMatch: number;
    activeStatusConfidence: number;
    oaPreference: number;
    other: number;
  };
  matchedTerms: string[];
  matchedAsjc: { code: number; description: string }[];
  why: string;
}

const CANDIDATE_POOL_LIMIT = 800;
const RESULT_LIMIT = 15;

export async function matchJournals(input: JournalMatcherInput): Promise<JournalMatch[]> {
  const combinedText = [input.title, input.abstract, input.keywords, input.discipline].filter(Boolean).join(" ");
  const queryTokens = new Set(tokenize(combinedText));
  const keywordTokens = new Set(tokenize(input.keywords ?? ""));

  const suggestedAsjc = await suggestAsjcCodes(combinedText || input.discipline || "", 10);
  const asjcCodeSet = new Set(suggestedAsjc.map((s) => s.code));
  const asjcDescByCode = new Map(suggestedAsjc.map((s) => [s.code, s.description]));

  // Build candidate pool: journals matching any suggested ASJC code, OR matching significant
  // title keywords, to keep the JS scoring pass fast on a ~50k row table.
  const significantTerms = Array.from(queryTokens).slice(0, 6);

  const orFilters: Array<Record<string, unknown>> = [];
  for (const code of asjcCodeSet) {
    orFilters.push({ asjcCodes: { contains: String(code) } });
  }
  for (const term of significantTerms) {
    orFilters.push({ titleLower: { contains: term } });
  }

  const candidates =
    orFilters.length > 0
      ? await db.journal.findMany({
          where: { OR: orFilters, sourceType: { in: ["Journal", "Trade Journal"] } },
          take: CANDIDATE_POOL_LIMIT,
        })
      : await db.journal.findMany({ where: { sourceType: "Journal" }, take: CANDIDATE_POOL_LIMIT });

  const matches: JournalMatch[] = candidates.map((journal) => {
    const titleTokens = new Set(tokenize(journal.title));
    const publisherTokens = new Set(tokenize(journal.publisher ?? ""));

    const topicSimilarity = jaccard(queryTokens, titleTokens);
    const keywordSimilarity = keywordTokens.size > 0 ? jaccard(keywordTokens, new Set([...titleTokens, ...publisherTokens])) : 0;

    const journalAsjcCodes = (journal.asjcCodes ?? "")
      .split(";")
      .map((c) => parseInt(c.trim(), 10))
      .filter((n) => !Number.isNaN(n));
    const asjcOverlap = journalAsjcCodes.filter((c) => asjcCodeSet.has(c));
    const asjcMatch = asjcCodeSet.size > 0 ? asjcOverlap.length / Math.min(asjcCodeSet.size, 3) : 0;

    const activeStatusConfidence = journal.status === "Active" ? 1 : journal.status === "Newly Accepted" ? 0.55 : journal.status === "Unknown" ? 0.3 : 0;

    const oaPreference =
      input.oaPreferred === undefined ? 0.6 : input.oaPreferred ? (journal.oaStatus ? 1 : 0.1) : 0.8;

    const other = (journal.sourceType === "Journal" ? 0.7 : 0.3) + (journal.publisher ? 0.3 : 0);

    const breakdown = {
      topicSimilarity: Math.min(1, topicSimilarity) * 0.35,
      keywordSimilarity: Math.min(1, keywordSimilarity) * 0.2,
      asjcMatch: Math.min(1, asjcMatch) * 0.2,
      activeStatusConfidence: activeStatusConfidence * 0.15,
      oaPreference: oaPreference * 0.05,
      other: Math.min(1, other) * 0.05,
    };

    const totalScore = Object.values(breakdown).reduce((a, b) => a + b, 0);
    const matchedTerms = overlapCount(queryTokens, titleTokens);
    const matchedAsjc = asjcOverlap.map((c) => ({ code: c, description: asjcDescByCode.get(c) ?? `ASJC ${c}` }));

    const whyParts: string[] = [];
    if (matchedTerms.length > 0) whyParts.push(`shares thematic terms (${matchedTerms.slice(0, 4).join(", ")})`);
    if (matchedAsjc.length > 0) whyParts.push(`classified under ${matchedAsjc.map((a) => a.description).slice(0, 2).join(", ")}`);
    if (journal.status === "Active") whyParts.push("currently active in the imported Scopus dataset");
    else if (journal.status === "Newly Accepted") whyParts.push("newly accepted — verify processing status before submission");
    else if (journal.status === "Inactive") whyParts.push("flagged inactive/discontinued in the imported dataset — high caution advised");

    const why = whyParts.length > 0 ? `This journal ${whyParts.join("; ")}.` : "General disciplinary compatibility based on limited signal.";

    return { journal, totalScore, breakdown, matchedTerms, matchedAsjc, why };
  });

  return matches.sort((a, b) => b.totalScore - a.totalScore).slice(0, RESULT_LIMIT);
}
