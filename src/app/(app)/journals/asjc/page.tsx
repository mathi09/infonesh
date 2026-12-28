import { db } from "@/lib/db";
import { requireUser } from "@/lib/auth";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/Card";
import { Textarea } from "@/components/ui/Form";
import { Button, LinkButton } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { EmptyState } from "@/components/ui/Empty";
import { suggestAsjcCodes } from "@/lib/heuristics/asjc";
import { Network, ChevronRight, Sparkles } from "lucide-react";
import Link from "next/link";
import { AI_VERIFICATION_NOTICE } from "@/lib/constants";
import { Notice } from "@/components/ui/Notice";

const PAGE_SIZE = 20;

export default async function AsjcExplorerPage({
  searchParams,
}: {
  searchParams: Promise<{ supergroup?: string; code?: string; page?: string; analyze?: string }>;
}) {
  await requireUser();
  const sp = await searchParams;

  if (sp.analyze) {
    const suggestions = await suggestAsjcCodes(sp.analyze, 8);
    return (
      <div className="space-y-6">
        <Header />
        <AnalyzerForm defaultValue={sp.analyze} />
        <Card>
          <CardHeader>
            <CardTitle>Suggested ASJC Categories</CardTitle>
            <CardDescription>Based on term overlap between your text and ASJC category descriptions.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-2">
            {suggestions.length === 0 ? (
              <EmptyState title="No confident matches" description="Try adding more discipline-specific terminology." />
            ) : (
              suggestions.map((s) => (
                <Link
                  key={s.code}
                  href={`/journals/asjc?code=${s.code}`}
                  className="flex items-center justify-between rounded-lg border border-slate-200 px-4 py-2.5 hover:border-royal-400 hover:bg-royal-600/5"
                >
                  <span className="text-sm text-navy-950">
                    {s.code} · {s.description}
                  </span>
                  <Badge tone="royal">{Math.round(s.score * 100)}% match</Badge>
                </Link>
              ))
            )}
          </CardContent>
        </Card>
        <Notice tone="verify">{AI_VERIFICATION_NOTICE}</Notice>
      </div>
    );
  }

  if (sp.code) {
    const code = parseInt(sp.code, 10);
    const category = await db.asjcCategory.findUnique({ where: { code } });
    const page = Math.max(1, parseInt(sp.page ?? "1", 10) || 1);
    const where = { asjcCodes: { contains: String(code) } };
    const [total, journals] = await Promise.all([
      db.journal.count({ where }),
      db.journal.findMany({ where, orderBy: { title: "asc" }, skip: (page - 1) * PAGE_SIZE, take: PAGE_SIZE }),
    ]);
    const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

    return (
      <div className="space-y-6">
        <Header />
        <Breadcrumb supergroup={category?.supergroup} code={category?.code} description={category?.description} />
        <Card>
          <CardHeader>
            <CardTitle>
              {code} · {category?.description ?? "Unknown category"}
            </CardTitle>
            <CardDescription>{total.toLocaleString()} journal(s) classified under this ASJC code.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-2">
            {journals.map((j) => (
              <Link key={j.id} href={`/journals/${j.id}`} className="flex items-center justify-between rounded-lg border border-slate-200 px-4 py-2.5 hover:border-royal-400 hover:bg-royal-600/5">
                <span className="truncate text-sm text-navy-950">{j.title}</span>
                <Badge tone={j.status === "Active" ? "success" : j.status === "Inactive" ? "danger" : "warning"}>{j.status}</Badge>
              </Link>
            ))}
            {totalPages > 1 ? (
              <div className="flex items-center justify-center gap-2 pt-4 text-xs">
                {Array.from({ length: totalPages }, (_, i) => i + 1)
                  .slice(Math.max(0, page - 3), page + 2)
                  .map((p) => (
                    <LinkButton key={p} href={`/journals/asjc?code=${code}&page=${p}`} variant={p === page ? "primary" : "secondary"} size="sm">
                      {p}
                    </LinkButton>
                  ))}
              </div>
            ) : null}
          </CardContent>
        </Card>
      </div>
    );
  }

  if (sp.supergroup) {
    const categories = await db.asjcCategory.findMany({ where: { supergroup: sp.supergroup }, orderBy: { code: "asc" } });
    return (
      <div className="space-y-6">
        <Header />
        <Breadcrumb supergroup={sp.supergroup} />
        <Card>
          <CardHeader>
            <CardTitle>{sp.supergroup}</CardTitle>
            <CardDescription>{categories.length} subject categories</CardDescription>
          </CardHeader>
          <CardContent className="grid gap-2 sm:grid-cols-2">
            {categories.map((c) => (
              <Link key={c.code} href={`/journals/asjc?code=${c.code}`} className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2 text-sm hover:border-royal-400 hover:bg-royal-600/5">
                <span className="text-navy-950">
                  {c.code} · {c.description}
                </span>
                <ChevronRight className="h-4 w-4 text-slate-300" />
              </Link>
            ))}
          </CardContent>
        </Card>
      </div>
    );
  }

  const supergroups = await db.asjcCategory.groupBy({ by: ["supergroup"], _count: { code: true } });
  const known = supergroups.filter((s) => s.supergroup).sort((a, b) => (a.supergroup! > b.supergroup! ? 1 : -1));

  return (
    <div className="space-y-6">
      <Header />
      <AnalyzerForm />
      <Card>
        <CardHeader>
          <CardTitle>Browse by Subject Area</CardTitle>
          <CardDescription>Subject Area &rarr; Subject Category &rarr; Journals</CardDescription>
        </CardHeader>
        <CardContent className="grid gap-3 sm:grid-cols-2">
          {known.map((s) => (
            <Link
              key={s.supergroup}
              href={`/journals/asjc?supergroup=${encodeURIComponent(s.supergroup!)}`}
              className="flex items-center justify-between rounded-lg border border-slate-200 px-4 py-3 hover:border-royal-400 hover:bg-royal-600/5"
            >
              <span className="text-sm font-medium text-navy-950">{s.supergroup}</span>
              <Badge tone="royal">{s._count.code} categories</Badge>
            </Link>
          ))}
        </CardContent>
      </Card>
    </div>
  );
}

function Header() {
  return (
    <div className="flex items-center gap-3">
      <div className="rounded-lg bg-royal-600/10 p-2.5 text-royal-600">
        <Network className="h-6 w-6" />
      </div>
      <div>
        <h1 className="font-serif-heading text-2xl font-semibold text-navy-950">ASJC Classification Explorer</h1>
        <p className="mt-0.5 text-sm text-slate-500">All Science Journal Classification codes across the imported Scopus dataset.</p>
      </div>
    </div>
  );
}

function Breadcrumb({ supergroup, code, description }: { supergroup?: string | null; code?: number; description?: string }) {
  return (
    <div className="flex flex-wrap items-center gap-1 text-xs text-slate-500">
      <Link href="/journals/asjc" className="hover:text-royal-600">
        ASJC
      </Link>
      {supergroup ? (
        <>
          <ChevronRight className="h-3 w-3" />
          <Link href={`/journals/asjc?supergroup=${encodeURIComponent(supergroup)}`} className="hover:text-royal-600">
            {supergroup}
          </Link>
        </>
      ) : null}
      {code ? (
        <>
          <ChevronRight className="h-3 w-3" />
          <span className="text-navy-900">
            {code} · {description}
          </span>
        </>
      ) : null}
    </div>
  );
}

function AnalyzerForm({ defaultValue }: { defaultValue?: string }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Sparkles className="h-4 w-4 text-royal-600" /> Suggest ASJC from Abstract
        </CardTitle>
        <CardDescription>Paste a manuscript title/abstract to get suggested ASJC subject categories.</CardDescription>
      </CardHeader>
      <CardContent>
        <form action="/journals/asjc" className="space-y-2">
          <Textarea name="analyze" rows={3} defaultValue={defaultValue} placeholder="Paste your manuscript title and abstract…" />
          <Button type="submit" size="sm">
            Analyse
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}
