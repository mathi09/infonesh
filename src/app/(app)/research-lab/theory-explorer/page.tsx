import { requireUser } from "@/lib/auth";
import { db } from "@/lib/db";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { Input, Textarea, Select } from "@/components/ui/Form";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { EmptyState } from "@/components/ui/Empty";
import { suggestTheories } from "@/lib/heuristics/theories";
import { Landmark, Sparkles } from "lucide-react";
import type { Prisma } from "@prisma/client";

export default async function TheoryExplorerPage({
  searchParams,
}: {
  searchParams: Promise<{ q?: string; field?: string; problem?: string }>;
}) {
  await requireUser();
  const sp = await searchParams;

  const where: Prisma.TheoryWhereInput = {};
  if (sp.q) where.name = { contains: sp.q };
  if (sp.field) where.field = sp.field;

  const [theories, fields, recommended] = await Promise.all([
    db.theory.findMany({ where, orderBy: { name: "asc" } }),
    db.theory.findMany({ distinct: ["field"], select: { field: true } }),
    sp.problem ? suggestTheories(sp.problem) : Promise.resolve([]),
  ]);

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <div className="rounded-lg bg-royal-600/10 p-2.5 text-royal-600">
          <Landmark className="h-6 w-6" />
        </div>
        <div>
          <h1 className="font-serif-heading text-2xl font-semibold text-navy-950">Research Theory Library</h1>
          <p className="mt-0.5 text-sm text-slate-500">{theories.length} theories across management, IS, psychology and related fields.</p>
        </div>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-royal-600" /> Recommend Theories for My Research Problem
          </CardTitle>
        </CardHeader>
        <CardContent>
          <form action="/research-lab/theory-explorer" className="flex gap-2">
            <Textarea name="problem" rows={2} defaultValue={sp.problem} placeholder="Describe your research problem…" className="flex-1" />
            <Button type="submit">Recommend</Button>
          </form>
          {recommended.length > 0 ? (
            <div className="mt-4 space-y-2">
              {recommended.map(({ theory, score }) => (
                <div key={theory.id} className="flex items-center justify-between rounded-lg border border-royal-400/30 bg-royal-600/5 px-3 py-2">
                  <span className="text-sm font-medium text-navy-950">{theory.name}</span>
                  <Badge tone="royal">{Math.round(score * 100)}% relevance</Badge>
                </div>
              ))}
            </div>
          ) : null}
        </CardContent>
      </Card>

      <form action="/research-lab/theory-explorer" className="flex gap-2">
        <Input name="q" defaultValue={sp.q} placeholder="Search theory name…" className="flex-1" />
        <Select name="field" defaultValue={sp.field ?? ""}>
          <option value="">All fields</option>
          {fields.map((f) => (f.field ? <option key={f.field} value={f.field}>{f.field}</option> : null))}
        </Select>
        <Button type="submit" variant="secondary">
          Filter
        </Button>
      </form>

      {theories.length === 0 ? (
        <EmptyState title="No theories matched" />
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {theories.map((t) => (
            <Card key={t.id} className="p-5">
              <div className="flex items-start justify-between">
                <h3 className="text-sm font-semibold text-navy-950">{t.name}</h3>
                <Badge tone="slate">{t.field}</Badge>
              </div>
              <p className="mt-1 text-xs text-slate-500">
                {t.author} {t.year ? `(${t.year})` : ""}
              </p>
              <p className="mt-2 text-xs leading-relaxed text-slate-600">{t.explanation}</p>
              <dl className="mt-3 space-y-1.5 text-xs">
                <Detail label="Key constructs" value={t.constructs} />
                <Detail label="Common applications" value={t.applications} />
                <Detail label="Strengths" value={t.strengths} />
                <Detail label="Limitations" value={t.limitations} />
                <Detail label="Suitable contexts" value={t.contexts} />
              </dl>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}

function Detail({ label, value }: { label: string; value: string | null }) {
  if (!value) return null;
  return (
    <div>
      <dt className="font-medium text-slate-400">{label}</dt>
      <dd className="text-slate-700">{value}</dd>
    </div>
  );
}
