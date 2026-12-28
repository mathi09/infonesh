import { db } from "@/lib/db";
import { requireUser } from "@/lib/auth";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/Card";
import { Input } from "@/components/ui/Form";
import { Button, LinkButton } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/Empty";
import { JournalStatusBadge } from "@/components/journals/JournalStatusBadge";
import { assessJournalSafety } from "@/lib/heuristics/journalSafety";
import { Scale, Search, X } from "lucide-react";
import Link from "next/link";
import { Notice } from "@/components/ui/Notice";

export default async function CompareJournalsPage({
  searchParams,
}: {
  searchParams: Promise<{ ids?: string; q?: string }>;
}) {
  await requireUser();
  const sp = await searchParams;
  const ids = (sp.ids ?? "").split(",").filter(Boolean).slice(0, 5);
  const q = (sp.q ?? "").trim();

  const [journals, searchResults] = await Promise.all([
    ids.length > 0 ? db.journal.findMany({ where: { id: { in: ids } } }) : Promise.resolve([]),
    q ? db.journal.findMany({ where: { titleLower: { contains: q.toLowerCase() } }, take: 8 }) : Promise.resolve([]),
  ]);
  const ordered = ids.map((id) => journals.find((j) => j.id === id)).filter(Boolean) as typeof journals;

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <div className="rounded-lg bg-royal-600/10 p-2.5 text-royal-600">
          <Scale className="h-6 w-6" />
        </div>
        <div>
          <h1 className="font-serif-heading text-2xl font-semibold text-navy-950">Compare Journals</h1>
          <p className="mt-0.5 text-sm text-slate-500">Compare up to 5 journals side by side.</p>
        </div>
      </div>

      <Card>
        <CardContent className="pt-5">
          <form action="/journals/compare" className="flex gap-2">
            <input type="hidden" name="ids" value={ids.join(",")} />
            <Input name="q" defaultValue={q} placeholder="Search a journal to add…" />
            <Button type="submit" variant="secondary">
              <Search className="h-4 w-4" /> Search
            </Button>
          </form>
          {searchResults.length > 0 ? (
            <div className="mt-3 space-y-1.5">
              {searchResults.map((j) => (
                <div key={j.id} className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2 text-sm">
                  <span className="truncate">{j.title}</span>
                  {ids.includes(j.id) ? (
                    <span className="text-xs text-slate-400">Added</span>
                  ) : ids.length >= 5 ? (
                    <span className="text-xs text-slate-400">Max 5</span>
                  ) : (
                    <LinkButton href={`/journals/compare?ids=${[...ids, j.id].join(",")}`} size="sm" variant="secondary">
                      + Add
                    </LinkButton>
                  )}
                </div>
              ))}
            </div>
          ) : null}
        </CardContent>
      </Card>

      {ordered.length === 0 ? (
        <EmptyState icon={Scale} title="No journals selected yet" description="Search above to add journals to your comparison." />
      ) : (
        <Card>
          <CardContent className="overflow-x-auto pt-5">
            <table className="w-full min-w-[600px] text-sm">
              <tbody>
                <Row label="" cells={ordered.map((j) => (
                  <div key={j.id} className="flex items-start justify-between gap-2">
                    <Link href={`/journals/${j.id}`} className="font-medium text-navy-950 hover:text-royal-600">
                      {j.title}
                    </Link>
                    <LinkButton href={`/journals/compare?ids=${ids.filter((id) => id !== j.id).join(",")}`} variant="ghost" size="sm">
                      <X className="h-3.5 w-3.5" />
                    </LinkButton>
                  </div>
                ))} />
                <Row label="Scopus Status" cells={ordered.map((j) => <JournalStatusBadge key={j.id} status={j.status} />)} />
                <Row label="Coverage" cells={ordered.map((j) => j.coverage ?? "—")} />
                <Row label="Publisher" cells={ordered.map((j) => j.publisher ?? "—")} />
                <Row label="Source Type" cells={ordered.map((j) => j.sourceType ?? "—")} />
                <Row label="Open Access" cells={ordered.map((j) => j.oaStatus ?? "Not recorded")} />
                <Row label="ISSN / EISSN" cells={ordered.map((j) => `${j.issn ?? "—"} / ${j.eissn ?? "—"}`)} />
                <Row label="Safety Score" cells={ordered.map((j) => {
                  const s = assessJournalSafety(j);
                  return <span key={j.id} className={s.tone === "success" ? "text-success-600" : s.tone === "warning" ? "text-warning-600" : "text-danger-600"}>{s.level}</span>;
                })} />
                <Row label="CiteScore / SJR / SNIP / Quartile / APC" cells={ordered.map(() => (
                  <span className="text-xs text-slate-400 italic">Not available in imported dataset</span>
                ))} />
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}

      <Notice tone="info">
        CiteScore, SJR, SNIP, Quartile and APC figures require authorised external data sources not present in the imported
        Scopus source list — these fields are intentionally left blank rather than fabricated.
      </Notice>
    </div>
  );
}

function Row({ label, cells }: { label: string; cells: React.ReactNode[] }) {
  return (
    <tr className="border-b border-slate-100 align-top">
      <td className="w-40 shrink-0 py-2.5 pr-4 text-xs font-medium text-slate-500">{label}</td>
      {cells.map((c, i) => (
        <td key={i} className="py-2.5 pr-6 text-xs">
          {c}
        </td>
      ))}
    </tr>
  );
}
