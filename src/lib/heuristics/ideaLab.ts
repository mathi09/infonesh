export interface IdeaLabInput {
  discipline?: string;
  topic?: string;
  industry?: string;
  country?: string;
  population?: string;
  problem?: string;
  technology?: string;
  sdg?: string;
  method?: string;
}

export interface GeneratedIdea {
  title: string;
  problem: string;
  questions: string[];
  objectives: string[];
  variables: string[];
  theories: string[];
  context: string;
  population: string;
  contribution: string;
  novelty: string;
  whyWorthStudying: string;
}

function pick(v: string | undefined, fallback: string) {
  return v && v.trim() ? v.trim() : fallback;
}

export function generateIdeas(input: IdeaLabInput): GeneratedIdea[] {
  const discipline = pick(input.discipline, "Management");
  const topic = pick(input.topic, "digital transformation");
  const industry = pick(input.industry, "the services sector");
  const country = pick(input.country, "an emerging economy");
  const population = pick(input.population, "organisational decision-makers");
  const technology = pick(input.technology, "artificial intelligence");
  const sdg = pick(input.sdg, "SDG 9: Industry, Innovation and Infrastructure");
  const method = pick(input.method, "quantitative survey");
  const problem = pick(
    input.problem,
    `limited empirical understanding of how ${topic} is adopted and sustained in ${industry}`
  );

  const angles = [
    {
      lens: "adoption and readiness",
      dv: "adoption intention",
      iv: "perceived readiness",
    },
    {
      lens: "organisational performance outcomes",
      dv: "organisational performance",
      iv: "capability maturity",
    },
    {
      lens: "barriers and enablers",
      dv: "implementation success",
      iv: "perceived barriers",
    },
  ];

  return angles.map((angle, i) => {
    const title = `The Influence of ${capitalize(angle.iv)} on ${capitalize(angle.dv)} in ${capitalize(topic)}: Evidence from ${capitalize(industry)} in ${capitalize(country)}`;
    return {
      title,
      problem: `Despite growing interest in ${topic}, there remains ${problem}, particularly regarding ${angle.lens} among ${population} in ${country}.`,
      questions: [
        `What is the relationship between ${angle.iv} and ${angle.dv} in the context of ${topic}?`,
        `To what extent does ${technology} moderate this relationship among ${population}?`,
        `What contextual factors specific to ${country} shape this relationship?`,
      ],
      objectives: [
        `To examine the influence of ${angle.iv} on ${angle.dv} in ${industry}.`,
        `To assess the moderating role of ${technology} readiness in this relationship.`,
        `To provide contextualised recommendations for ${population} in ${country}.`,
      ],
      variables: [capitalize(angle.iv), capitalize(angle.dv), capitalize(technology) + " readiness (moderator)"],
      theories: i === 0 ? ["Technology Acceptance Model (TAM)", "UTAUT"] : i === 1 ? ["Resource-Based View", "Dynamic Capabilities Theory"] : ["Diffusion of Innovation Theory", "Institutional Theory"],
      context: `${industry} in ${country}`,
      population,
      contribution: `Extends ${discipline.toLowerCase()} literature by contextualising ${angle.lens} within ${country}, an under-researched setting relative to developed-economy studies.`,
      novelty: `Integrates ${technology} readiness as a boundary condition — a relationship rarely tested together with ${angle.iv} in prior ${discipline.toLowerCase()} literature.`,
      whyWorthStudying: `This angle is worth studying because it links ${angle.lens} to a measurable outcome (${angle.dv}), aligns with ${sdg}, and is well suited to a ${method} design that can be executed within a typical postgraduate research timeline.`,
    };
  });
}

function capitalize(s: string) {
  return s.charAt(0).toUpperCase() + s.slice(1);
}
