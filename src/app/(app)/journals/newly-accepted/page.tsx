import { db } from "@/lib/db";
import { requireUser } from "@/lib/auth";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/Card";
import { Input } from "@/components/ui/Form";
import { Button, LinkButton } from "@/components/ui/Button";
import { Notice } from "@/components/ui/Notice";
import { EmptyState } from "@/components/ui/Empty";
import { Sparkles, Search } from "lucide-react";
import Link from "next/link";
import type { Prisma } from "@prisma/client";
import { DATASET_LABEL, DATASET_UPDATE_DATE } from "@/lib/constants";

const PAGE_SIZE = 20;

export default async function NewlyAcceptedPage({
  searchParams,
}: {
  searchParams: Promise<{ q?: string; publisher?: string; page?: string }>;
}) {
  await requireUser();
  const sp = await searchParams;
  const q = (sp.q ?? "").trim();
  const publisher = (sp.publisher ?? "").trim();
  const page = Math.max(1, parseInt(sp.page ?? "1", 10) || 1);

  const where: Prisma.JournalWhereInput = { status: "Newly Accepted" };
  if (q) where.titleLower = { contains: q.toLowerCase() };
  if (publisher) where.publisher = { contains: publisher };

  const [total, results] = await Promise.all([
    db.journal.count({ where }),
    db.journal.findMany({ where, orderBy: { acceptedDate: "desc" }, skip: (page - 1) * PAGE_SIZE, take: PAGE_SIZE }),
  ]);
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <div className="rounded-lg bg-warning-100 p-2.5 text-warning-600">
          <Sparkles className="h-6 w-6" />
        </div>
        <div>
          <h1 className="font-serif-heading text-2xl font-semibold text-navy-950">New Scopus Opportunities</h1>
          <p className="mt-0.5 text-sm text-slate-500">{total.toLocaleString()} newly accepted titles in the process of being added to Scopus.</p>
        </div>
      </div>

      <Card>
        <CardContent className="pt-5">
          <form action="/journals/newly-accepted" className="grid gap-3 sm:grid-cols-4">
            <Input name="q" defaultValue={q} placeholder="Journal title…" className="sm:col-span-3" />
            <Input name="publisher" defaultValue={publisher} placeholder="Publisher…" />
            <Button type="submit" className="sm:col-span-4 sm:w-fit">
              <Search className="h-4 w-4" /> Filter
            </Button>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Newly Accepted Titles</CardTitle>
          <CardDescription>
            Data source: {DATASET_LABEL} · Last database update: {DATASET_UPDATE_DATE}
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-2">
          {results.length === 0 ? (
            <EmptyState title="No newly accepted titles matched your filters" />
          ) : (
            results.map((j) => (
              <Link
                key={j.id}
                href={`/journals/${j.id}`}
                className="flex flex-col gap-1 rounded-lg border border-warning-600/20 bg-warning-100/30 px-4 py-3 hover:border-warning-600/50 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="min-w-0">
                  <p className="truncate text-sm font-medium text-navy-950">🟡 {j.title}</p>
                  <p className="text-xs text-slate-500">{j.publisher ?? "Publisher not recorded"}</p>
                </div>
                <p className="text-xs text-warning-600 whitespace-nowrap">
                  Accepted {j.acceptedDate ? j.acceptedDate.toLocaleDateString() : "date not recorded"}
                </p>
              </Link>
            ))
          )}
          {totalPages > 1 ? (
            <div className="flex items-center justify-center gap-2 pt-4 text-xs">
              {Array.from({ length: totalPages }, (_, i) => i + 1)
                .slice(Math.max(0, page - 3), page + 2)
                .map((p) => (
                  <LinkButton
                    key={p}
                    href={`/journals/newly-accepted?q=${encodeURIComponent(q)}&publisher=${encodeURIComponent(publisher)}&page=${p}`}
                    variant={p === page ? "primary" : "secondary"}
                    size="sm"
                  >
                    {p}
                  </LinkButton>
                ))}
            </div>
          ) : null}
        </CardContent>
      </Card>

      <Notice tone="info">
        Newly accepted titles are still being processed for full Scopus indexing. Confirm live status before relying on
        indexing claims.
      </Notice>
    </div>
  );
}
