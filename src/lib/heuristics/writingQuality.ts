export interface ParagraphQuality {
  score: number;
  checks: { label: string; passed: boolean; detail: string }[];
}

const TRANSITIONS = /\b(however|therefore|furthermore|moreover|nevertheless|in contrast|consequently|thus|in addition|although)\b/i;
const CITATION_PATTERN = /\([A-Z][a-zA-Z]+(?:\s(?:&|and)\s[A-Z][a-zA-Z]+)?,?\s?\d{4}\)/;
const GAP_WORDS = /\b(gap|however|limited|unclear|lack of|remains unexplored|little is known|has not been)\b/i;
const COMPARISON_WORDS = /\b(unlike|whereas|in contrast|compared to|conversely|on the other hand)\b/i;
const INFORMAL_WORDS = /\b(a lot|kind of|sort of|stuff|things|basically|really|very|huge|awesome|great)\b/i;
const CONTRACTIONS = /\b(don't|doesn't|can't|won't|isn't|it's|didn't)\b/i;

export function analyzeParagraph(text: string): ParagraphQuality {
  const sentences = text.split(/(?<=[.!?])\s+/).filter((s) => s.trim().length > 0);
  const words = text.split(/\s+/).filter(Boolean);
  const wordFreq = new Map<string, number>();
  for (const w of words) {
    const key = w.toLowerCase().replace(/[^a-z]/g, "");
    if (key.length < 4) continue;
    wordFreq.set(key, (wordFreq.get(key) ?? 0) + 1);
  }
  const maxRepeat = Math.max(0, ...wordFreq.values());
  const redundancyOk = words.length === 0 || maxRepeat / words.length < 0.08;

  const avgSentenceLength = sentences.length > 0 ? words.length / sentences.length : 0;

  const checks = [
    { label: "Has a clear topic sentence", passed: sentences.length > 0 && sentences[0].split(" ").length >= 6, detail: "First sentence should introduce the paragraph's main idea." },
    { label: "Includes supporting evidence / citation", passed: CITATION_PATTERN.test(text), detail: "Look for an in-text citation, e.g. (Author, Year)." },
    { label: "Shows critical comparison", passed: COMPARISON_WORDS.test(text), detail: "Compare/contrast language strengthens critical analysis." },
    { label: "Signals a research gap", passed: GAP_WORDS.test(text), detail: "Useful in literature review / introduction paragraphs." },
    { label: "Uses logical flow / transition words", passed: TRANSITIONS.test(text), detail: "Transition words connect ideas across sentences." },
    { label: "Maintains academic tone", passed: !INFORMAL_WORDS.test(text) && !CONTRACTIONS.test(text), detail: "Avoid informal phrasing and contractions in academic writing." },
    { label: "Avoids excessive repetition", passed: redundancyOk, detail: "No single word should dominate the paragraph." },
    { label: "Sentence length is readable", passed: avgSentenceLength > 0 && avgSentenceLength < 35, detail: "Aim for an average under ~30 words per sentence." },
  ];

  const score = Math.round((checks.filter((c) => c.passed).length / checks.length) * 100);
  return { score, checks };
}
