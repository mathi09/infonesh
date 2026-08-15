import { requireUser } from "@/lib/auth";
import { db } from "@/lib/db";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/Card";
import { Input, Label } from "@/components/ui/Form";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { Notice } from "@/components/ui/Notice";
import { generateIdeas } from "@/lib/heuristics/ideaLab";
import { saveIdeaLabResult } from "../actions";
import { Lightbulb, Sparkles } from "lucide-react";
import { AI_VERIFICATION_NOTICE } from "@/lib/constants";

export default async function IdeaLabPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | undefined>>;
}) {
  const user = await requireUser();
  const sp = await searchParams;
  const hasQuery = Boolean(sp.topic || sp.discipline || sp.problem);
  const ideas = hasQuery ? generateIdeas(sp) : [];

  const saveWithInput = saveIdeaLabResult.bind(null, {
    discipline: sp.discipline,
    topic: sp.topic,
    country: sp.country,
    population: sp.population,
    method: sp.method,
    sdg: sp.sdg,
    industry: sp.industry,
    problem: sp.problem,
    technology: sp.technology,
  });

  const recent = await db.aiIdea.findMany({ where: { userId: user.id }, orderBy: { createdAt: "desc" }, take: 3 });

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <div className="rounded-lg bg-gold-500/15 p-2.5 text-gold-500">
          <Lightbulb className="h-6 w-6" />
        </div>
        <div>
          <h1 className="font-serif-heading text-2xl font-semibold text-navy-950">AI Research Idea Lab</h1>
          <p className="mt-0.5 text-sm text-slate-500">Generate explainable research angles from your discipline and context.</p>
        </div>
      </div>

      <Card>
        <CardContent className="pt-5">
          <form action="/research-lab/idea-lab" className="grid gap-3 sm:grid-cols-3">
            <Field name="discipline" label="Discipline" defaultValue={sp.discipline} placeholder="Management, IS…" />
            <Field name="topic" label="Topic" defaultValue={sp.topic} placeholder="digital transformation" />
            <Field name="industry" label="Industry" defaultValue={sp.industry} placeholder="banking, manufacturing…" />
            <Field name="country" label="Country" defaultValue={sp.country} placeholder="Malaysia" />
            <Field name="population" label="Population" defaultValue={sp.population} placeholder="SME owners" />
            <Field name="problem" label="Research problem (optional)" defaultValue={sp.problem} placeholder="low adoption rates" />
            <Field name="technology" label="Emerging technology" defaultValue={sp.technology} placeholder="generative AI" />
            <Field name="sdg" label="SDG focus" defaultValue={sp.sdg} placeholder="SDG 9" />
            <Field name="method" label="Method preference" defaultValue={sp.method} placeholder="quantitative survey" />
            <Button type="submit" className="sm:col-span-3 sm:w-fit">
              <Sparkles className="h-4 w-4" /> Generate Research Ideas
            </Button>
          </form>
        </CardContent>
      </Card>

      {hasQuery ? (
        <div className="space-y-4">
          {ideas.map((idea, i) => (
            <Card key={i}>
              <CardHeader>
                <CardTitle>{idea.title}</CardTitle>
                <CardDescription>{idea.problem}</CardDescription>
              </CardHeader>
              <CardContent className="space-y-3 text-sm">
                <Section label="Research Questions" items={idea.questions} />
                <Section label="Research Objectives" items={idea.objectives} />
                <div className="flex flex-wrap gap-1.5">
                  {idea.variables.map((v) => (
                    <Badge key={v} tone="royal">
                      {v}
                    </Badge>
                  ))}
                  {idea.theories.map((t) => (
                    <Badge key={t} tone="gold">
                      {t}
                    </Badge>
                  ))}
                </div>
                <p>
                  <strong className="text-navy-900">Contribution: </strong>
                  {idea.contribution}
                </p>
                <p>
                  <strong className="text-navy-900">Novelty: </strong>
                  {idea.novelty}
                </p>
                <p className="rounded-lg bg-royal-600/5 px-3 py-2 text-xs text-navy-900">
                  <strong>Why worth studying? </strong>
                  {idea.whyWorthStudying}
                </p>
              </CardContent>
            </Card>
          ))}
          <form action={saveWithInput}>
            <Button type="submit" variant="gold">
              Save these ideas to my Research Lab
            </Button>
          </form>
          <Notice tone="verify">{AI_VERIFICATION_NOTICE}</Notice>
        </div>
      ) : null}

      {recent.length > 0 ? (
        <Card>
          <CardHeader>
            <CardTitle>Recently Saved Idea Sets</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            {recent.map((r) => (
              <div key={r.id} className="rounded-lg border border-slate-200 px-3 py-2 text-xs text-slate-600">
                <span className="font-medium text-navy-900">{r.topic || "Untitled topic"}</span> · {r.discipline || "—"} ·{" "}
                {r.createdAt.toLocaleDateString()}
              </div>
            ))}
          </CardContent>
        </Card>
      ) : null}
    </div>
  );
}

function Field({ name, label, defaultValue, placeholder }: { name: string; label: string; defaultValue?: string; placeholder?: string }) {
  return (
    <div>
      <Label htmlFor={name}>{label}</Label>
      <Input id={name} name={name} defaultValue={defaultValue} placeholder={placeholder} />
    </div>
  );
}

function Section({ label, items }: { label: string; items: string[] }) {
  return (
    <div>
      <p className="text-xs font-medium text-slate-500">{label}</p>
      <ul className="mt-1 space-y-0.5">
        {items.map((it, i) => (
          <li key={i} className="text-navy-900">
            {it}
          </li>
        ))}
      </ul>
    </div>
  );
}
