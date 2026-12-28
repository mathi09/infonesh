import { requireUser } from "@/lib/auth";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { Input, Label } from "@/components/ui/Form";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { ProgressBar } from "@/components/ui/ProgressBar";
import { generateTitles } from "@/lib/heuristics/titleGenerator";
import { Type, Sparkles } from "lucide-react";

export default async function TitleGeneratorPage({
  searchParams,
}: {
  searchParams: Promise<{ topic?: string; variables?: string; population?: string; country?: string; context?: string; method?: string }>;
}) {
  await requireUser();
  const sp = await searchParams;
  const titles = sp.topic ? generateTitles({ topic: sp.topic, variables: sp.variables, population: sp.population, country: sp.country, context: sp.context, method: sp.method }) : [];

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <div className="rounded-lg bg-royal-600/10 p-2.5 text-royal-600">
          <Type className="h-6 w-6" />
        </div>
        <div>
          <h1 className="font-serif-heading text-2xl font-semibold text-navy-950">Smart Research Title Generator</h1>
          <p className="mt-0.5 text-sm text-slate-500">Generate and score alternative titles for different research output types.</p>
        </div>
      </div>

      <Card>
        <CardContent className="pt-5">
          <form action="/research-lab/title-generator" className="grid gap-3 sm:grid-cols-3">
            <div className="sm:col-span-3">
              <Label htmlFor="topic">Topic</Label>
              <Input id="topic" name="topic" defaultValue={sp.topic} required placeholder="AI adoption in SMEs" />
            </div>
            <Field name="variables" label="Variables (comma separated)" defaultValue={sp.variables} />
            <Field name="population" label="Population" defaultValue={sp.population} />
            <Field name="country" label="Country" defaultValue={sp.country} />
            <Field name="context" label="Context" defaultValue={sp.context} />
            <Field name="method" label="Method" defaultValue={sp.method} />
            <Button type="submit" className="sm:col-span-3 sm:w-fit">
              <Sparkles className="h-4 w-4" /> Generate Titles
            </Button>
          </form>
        </CardContent>
      </Card>

      {titles.length > 0 ? (
        <div className="space-y-3">
          {titles.map((t, i) => (
            <Card key={i}>
              <CardContent className="pt-5">
                <div className="flex items-start justify-between gap-4">
                  <div>
                    <Badge tone="slate">{t.suitableFor}</Badge>
                    <p className="mt-2 text-sm font-medium text-navy-950">{t.title}</p>
                  </div>
                  <div className="text-right shrink-0">
                    <p className="text-xl font-semibold text-royal-600">{t.qualityScore}</p>
                    <p className="text-[10px] text-slate-400">Quality Score</p>
                  </div>
                </div>
                <div className="mt-3 grid grid-cols-5 gap-2">
                  {Object.entries(t.scoreBreakdown).map(([k, v]) => (
                    <div key={k}>
                      <p className="text-[10px] capitalize text-slate-500">{k}</p>
                      <ProgressBar value={v} className="mt-1" />
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      ) : null}
    </div>
  );
}

function Field({ name, label, defaultValue }: { name: string; label: string; defaultValue?: string }) {
  return (
    <div>
      <Label htmlFor={name}>{label}</Label>
      <Input id={name} name={name} defaultValue={defaultValue} />
    </div>
  );
}
