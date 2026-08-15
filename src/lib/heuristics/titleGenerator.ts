export interface TitleInput {
  topic: string;
  variables?: string;
  population?: string;
  country?: string;
  context?: string;
  method?: string;
}

export interface GeneratedTitle {
  title: string;
  suitableFor: string;
  qualityScore: number;
  scoreBreakdown: { clarity: number; specificity: number; novelty: number; academicTone: number; researchability: number };
}

function scoreTitle(title: string, input: TitleInput) {
  const words = title.split(/\s+/).filter(Boolean);
  const clarity = words.length >= 8 && words.length <= 24 ? 90 : words.length < 8 ? 60 : 70;
  const specificity = (input.population ? 20 : 0) + (input.country ? 20 : 0) + (input.context ? 15 : 0) + 45;
  const novelty = (input.variables && input.variables.split(",").length >= 2 ? 25 : 10) + 65;
  const informalWords = /\b(cool|awesome|amazing|huge|great)\b/i;
  const academicTone = informalWords.test(title) ? 55 : 92;
  const researchability = input.method ? 88 : 72;

  const scoreBreakdown = {
    clarity,
    specificity: Math.min(100, specificity),
    novelty: Math.min(100, novelty),
    academicTone,
    researchability,
  };
  const qualityScore = Math.round(
    (scoreBreakdown.clarity + scoreBreakdown.specificity + scoreBreakdown.novelty + scoreBreakdown.academicTone + scoreBreakdown.researchability) / 5
  );
  return { qualityScore, scoreBreakdown };
}

export function generateTitles(input: TitleInput): GeneratedTitle[] {
  const topic = input.topic.trim();
  const vars = input.variables?.trim();
  const pop = input.population?.trim() || "organisations";
  const country = input.country?.trim() || "";
  const context = input.context?.trim() || "";
  const method = input.method?.trim() || "";

  const suffix = [country ? `in ${country}` : "", context].filter(Boolean).join(": ").trim();

  const templates: { title: string; suitableFor: string }[] = [
    {
      title: `${vars ? `${vars}: ` : ""}A Study of ${topic} Among ${pop}${suffix ? ` ${suffix}` : ""}`,
      suitableFor: "PhD Research",
    },
    {
      title: `Examining ${topic} Among ${pop}${country ? `: Evidence from ${country}` : ""}`,
      suitableFor: "Master Research",
    },
    {
      title: `${vars ? `The Effect of ${vars} on ` : ""}${topic}: A ${method || "Quantitative"} Study of ${pop}`,
      suitableFor: "Journal Article",
    },
    {
      title: `${topic}: Trends, Challenges and Future Directions`,
      suitableFor: "Conference Paper",
    },
    {
      title: `Rethinking ${topic}: Towards an Integrated Conceptual Framework`,
      suitableFor: "Conceptual Paper",
    },
    {
      title: `${topic}: A Systematic Literature Review${country ? ` in the Context of ${country}` : ""}`,
      suitableFor: "Systematic Literature Review",
    },
    {
      title: `Mapping the Intellectual Structure of ${topic} Research: A Bibliometric Analysis`,
      suitableFor: "Bibliometric Study",
    },
    {
      title: `Understanding ${topic} Through the Lived Experience of ${pop}: A Qualitative Inquiry`,
      suitableFor: "Qualitative Study",
    },
    {
      title: `${vars ? `${vars} and ` : ""}${topic}: A Quantitative Analysis Among ${pop}${country ? ` in ${country}` : ""}`,
      suitableFor: "Quantitative Study",
    },
  ];

  return templates
    .filter((t) => t.title.trim().length > 0)
    .map((t) => {
      const { qualityScore, scoreBreakdown } = scoreTitle(t.title, input);
      return { title: t.title.replace(/\s+/g, " ").trim(), suitableFor: t.suitableFor, qualityScore, scoreBreakdown };
    })
    .sort((a, b) => b.qualityScore - a.qualityScore);
}
