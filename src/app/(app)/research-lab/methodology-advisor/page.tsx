import { requireUser } from "@/lib/auth";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/Card";
import { Badge } from "@/components/ui/Badge";
import { SampleSizeCalculator } from "./SampleSizeCalculator";
import { FlaskConical } from "lucide-react";

const TOPICS: { title: string; options: { name: string; explanation: string }[] }[] = [
  {
    title: "Research Philosophy",
    options: [
      { name: "Positivism", explanation: "Assumes an objective reality measurable through observation; typically pairs with quantitative, deductive designs." },
      { name: "Interpretivism", explanation: "Assumes reality is socially constructed; suited to qualitative, inductive exploration of meaning and experience." },
      { name: "Pragmatism", explanation: "Focuses on practical outcomes; commonly underpins mixed-methods designs that combine both traditions." },
      { name: "Critical Realism", explanation: "Accepts an objective reality but acknowledges it is filtered through perception; often used in case-based, explanatory designs." },
    ],
  },
  {
    title: "Research Approach",
    options: [
      { name: "Deductive", explanation: "Theory → hypotheses → data → confirmation/rejection. Suited to testing existing theory quantitatively." },
      { name: "Inductive", explanation: "Data → patterns → theory building. Suited to under-researched or emerging phenomena, typically qualitative." },
      { name: "Abductive", explanation: "Iterates between data and theory; common in pragmatic, mixed-methods, or grounded theory research." },
    ],
  },
  {
    title: "Research Design",
    options: [
      { name: "Cross-sectional", explanation: "Data collected at a single point in time — efficient, but limited for causal claims." },
      { name: "Longitudinal", explanation: "Data collected over multiple time points — supports change and causality claims, more resource-intensive." },
      { name: "Experimental", explanation: "Manipulates variables under controlled conditions — strongest for causal inference, weaker in ecological validity." },
      { name: "Case Study", explanation: "In-depth examination of one or few cases — rich contextual insight, limited generalisability." },
      { name: "Action Research", explanation: "Iterative cycles of intervention and reflection with practitioners — suited to applied, participatory research." },
    ],
  },
  {
    title: "Sampling",
    options: [
      { name: "Probability sampling", explanation: "Random/stratified/systematic — every unit has a known chance of selection; supports statistical generalisation." },
      { name: "Purposive sampling", explanation: "Deliberately selects information-rich cases; common in qualitative research where generalisation is not the goal." },
      { name: "Convenience sampling", explanation: "Selects readily accessible participants; fastest but weakest for generalisability — justify explicitly if used." },
      { name: "Snowball sampling", explanation: "Existing participants refer further participants; useful for hard-to-reach populations." },
    ],
  },
  {
    title: "Instrument, Reliability & Validity",
    options: [
      { name: "Adapted/validated scales", explanation: "Prefer previously validated instruments over newly created items where available; report the original source." },
      { name: "Reliability (Cronbach's Alpha / CR)", explanation: "α or Composite Reliability ≥ .70 is commonly considered acceptable internal consistency." },
      { name: "Convergent validity (AVE)", explanation: "Average Variance Extracted ≥ .50 indicates the construct explains more variance than error." },
      { name: "Discriminant validity (HTMT)", explanation: "Heterotrait-Monotrait ratio below .85 (conservative) or .90 (liberal) supports construct distinctiveness." },
    ],
  },
  {
    title: "Data Analysis",
    options: [
      { name: "Descriptive statistics", explanation: "Summarise sample characteristics — means, frequencies, standard deviations." },
      { name: "Regression / ANOVA", explanation: "Test relationships or group differences between variables." },
      { name: "CFA / SEM / PLS-SEM", explanation: "Test measurement and structural models simultaneously; PLS-SEM suits smaller samples and formative constructs." },
      { name: "Thematic analysis", explanation: "Systematic coding of qualitative data into themes — report coding process and inter-coder reliability where used." },
    ],
  },
];

export default async function MethodologyAdvisorPage() {
  await requireUser();

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <div className="rounded-lg bg-royal-600/10 p-2.5 text-royal-600">
          <FlaskConical className="h-6 w-6" />
        </div>
        <div>
          <h1 className="font-serif-heading text-2xl font-semibold text-navy-950">AI Research Methodology Advisor</h1>
          <p className="mt-0.5 text-sm text-slate-500">Alternatives are explained, not prescribed — the final methodological decision remains yours.</p>
        </div>
      </div>

      {TOPICS.map((topic) => (
        <Card key={topic.title}>
          <CardHeader>
            <CardTitle>{topic.title}</CardTitle>
          </CardHeader>
          <CardContent className="grid gap-3 sm:grid-cols-2">
            {topic.options.map((o) => (
              <div key={o.name} className="rounded-lg border border-slate-200 p-3">
                <Badge tone="royal">{o.name}</Badge>
                <p className="mt-1.5 text-xs leading-relaxed text-slate-600">{o.explanation}</p>
              </div>
            ))}
          </CardContent>
        </Card>
      ))}

      <SampleSizeCalculator />

      <Card>
        <CardHeader>
          <CardTitle>Data & Analysis Interpretation</CardTitle>
          <CardDescription>Record and interpret results in the Data &amp; Analysis workspace.</CardDescription>
        </CardHeader>
        <CardContent className="text-sm text-slate-600">
          Once your instrument and design are finalised, use{" "}
          <a href="/data-analysis" className="text-royal-600 hover:underline">
            Data &amp; Analysis
          </a>{" "}
          to record results and get interpretation assistance that clearly separates the statistical result from your research
          interpretation.
        </CardContent>
      </Card>
    </div>
  );
}
