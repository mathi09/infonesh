import { requireUser } from "@/lib/auth";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/Card";
import { Input, Textarea, Select, Label } from "@/components/ui/Form";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { Notice } from "@/components/ui/Notice";
import { ProgressBar } from "@/components/ui/ProgressBar";
import { EmptyState } from "@/components/ui/Empty";
import { matchJournals } from "@/lib/heuristics/journalMatcher";
import { JournalStatusBadge } from "@/components/journals/JournalStatusBadge";
import { Target, Sparkles } from "lucide-react";
import Link from "next/link";
import { AI_VERIFICATION_NOTICE } from "@/lib/constants";

export default async function JournalMatcherPage({
  searchParams,
}: {
  searchParams: Promise<{
    title?: string;
    abstract?: string;
    keywords?: string;
    discipline?: string;
    method?: string;
    country?: string;
    oa?: string;
  }>;
}) {
  await requireUser();
  const sp = await searchParams;
  const hasQuery = Boolean(sp.title || sp.abstract);

  const matches = hasQuery
    ? await matchJournals({
        title: sp.title ?? "",
        abstract: sp.abstract,
        keywords: sp.keywords,
        discipline: sp.discipline,
        method: sp.method,
        country: sp.country,
        oaPreferred: sp.oa === "yes" ? true : sp.oa === "no" ? false : undefined,
      })
    : [];

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <div className="rounded-lg bg-gold-500/15 p-2.5 text-gold-500">
          <Target className="h-6 w-6" />
        </div>
        <div>
          <h1 className="font-serif-heading text-2xl font-semibold text-navy-950">AI Journal Matcher</h1>
          <p className="mt-0.5 text-sm text-slate-500">Rank Scopus-imported journals against your manuscript, with an explainable score breakdown.</p>
        </div>
      </div>

      <Card>
        <CardContent className="pt-5">
          <form action="/journals/matcher" className="space-y-4">
            <div>
              <Label htmlFor="title">Manuscript title</Label>
              <Input id="title" name="title" defaultValue={sp.title} required placeholder="e.g. AI Adoption Readiness Among SMEs in Emerging Markets" />
            </div>
            <div>
              <Label htmlFor="abstract">Abstract</Label>
              <Textarea id="abstract" name="abstract" rows={4} defaultValue={sp.abstract} placeholder="Paste your abstract…" />
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <Label htmlFor="keywords">Keywords (comma separated)</Label>
                <Input id="keywords" name="keywords" defaultValue={sp.keywords} placeholder="artificial intelligence, SME, technology adoption" />
              </div>
              <div>
                <Label htmlFor="discipline">Discipline</Label>
                <Input id="discipline" name="discipline" defaultValue={sp.discipline} placeholder="Information Systems, Management…" />
              </div>
            </div>
            <div className="grid gap-3 sm:grid-cols-3">
              <div>
                <Label htmlFor="method">Research methodology</Label>
                <Select id="method" name="method" defaultValue={sp.method ?? ""}>
                  <option value="">Any</option>
                  <option value="quantitative">Quantitative</option>
                  <option value="qualitative">Qualitative</option>
                  <option value="mixed">Mixed Method</option>
                  <option value="conceptual">Conceptual / Review</option>
                </Select>
              </div>
              <div>
                <Label htmlFor="country">Country / context</Label>
                <Input id="country" name="country" defaultValue={sp.country} placeholder="Malaysia, ASEAN…" />
              </div>
              <div>
                <Label htmlFor="oa">Open Access preference</Label>
                <Select id="oa" name="oa" defaultValue={sp.oa ?? ""}>
                  <option value="">No preference</option>
                  <option value="yes">Prefer Open Access</option>
                  <option value="no">Prefer Subscription</option>
                </Select>
              </div>
            </div>
            <Button type="submit">
              <Sparkles className="h-4 w-4" /> Find Matching Journals
            </Button>
          </form>
        </CardContent>
      </Card>

      {hasQuery ? (
        <div className="space-y-3">
          {matches.length === 0 ? (
            <EmptyState title="No strong matches found" description="Try broadening keywords or discipline terms." />
          ) : (
            matches.map((m) => (
              <Card key={m.journal.id}>
                <CardContent className="pt-5">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <JournalStatusBadge status={m.journal.status} />
                        {m.journal.oaStatus ? <Badge tone="gold">Open Access</Badge> : null}
                      </div>
                      <Link href={`/journals/${m.journal.id}`} className="mt-1 block text-sm font-semibold text-navy-950 hover:text-royal-600">
                        {m.journal.title}
                      </Link>
                      <p className="text-xs text-slate-500">{m.journal.publisher ?? "Publisher not recorded"}</p>
                    </div>
                    <div className="text-right">
                      <p className="text-2xl font-semibold text-royal-600">{Math.round(m.totalScore * 100)}%</p>
                      <p className="text-[10px] text-slate-400">Journal Match Score</p>
                    </div>
                  </div>

                  <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-6">
                    <ScoreBar label="Topic" pct={m.breakdown.topicSimilarity / 0.35} weight="35%" />
                    <ScoreBar label="Keyword" pct={m.breakdown.keywordSimilarity / 0.2} weight="20%" />
                    <ScoreBar label="ASJC" pct={m.breakdown.asjcMatch / 0.2} weight="20%" />
                    <ScoreBar label="Active status" pct={m.breakdown.activeStatusConfidence / 0.15} weight="15%" />
                    <ScoreBar label="OA fit" pct={m.breakdown.oaPreference / 0.05} weight="5%" />
                    <ScoreBar label="Other" pct={m.breakdown.other / 0.05} weight="5%" />
                  </div>

                  <p className="mt-4 rounded-lg bg-royal-600/5 px-3 py-2 text-xs text-navy-900">
                    <strong>Why this journal? </strong>
                    {m.why}
                  </p>
                </CardContent>
              </Card>
            ))
          )}
          <Notice tone="verify">{AI_VERIFICATION_NOTICE} Match scores indicate thematic and classification compatibility only — they never represent acceptance probability.</Notice>
        </div>
      ) : null}
    </div>
  );
}

function ScoreBar({ label, pct, weight }: { label: string; pct: number; weight: string }) {
  return (
    <div>
      <p className="text-[10px] text-slate-500">
        {label} <span className="text-slate-300">({weight})</span>
      </p>
      <ProgressBar value={Math.round(pct * 100)} className="mt-1" />
    </div>
  );
}
