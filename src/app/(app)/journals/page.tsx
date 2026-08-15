import { db } from "@/lib/db";
import { requireUser } from "@/lib/auth";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/Card";
import { Input, Select } from "@/components/ui/Form";
import { Button, LinkButton } from "@/components/ui/Button";
import { Notice } from "@/components/ui/Notice";
import { JournalStatusBadge } from "@/components/journals/JournalStatusBadge";
import { EmptyState } from "@/components/ui/Empty";
import { DATASET_LABEL, DATASET_UPDATE_DATE, SCOPUS_RECONFIRM_NOTICE } from "@/lib/constants";
import { Search, Library } from "lucide-react";
import Link from "next/link";
import type { Prisma } from "@prisma/client";

const PAGE_SIZE = 20;

export default async function JournalCheckerPage({
  searchParams,
}: {
  searchParams: Promise<{ q?: string; field?: string; status?: string; page?: string }>;
}) {
  await requireUser();
  const sp = await searchParams;
  const q = (sp.q ?? "").trim();
  const field = sp.field ?? "title";
  const status = sp.status ?? "";
  const page = Math.max(1, parseInt(sp.page ?? "1", 10) || 1);

  const where: Prisma.JournalWhereInput = {};
  if (q) {
    if (field === "issn") where.issn = { contains: q.replace(/[^0-9Xx]/g, "") };
    else if (field === "eissn") where.eissn = { contains: q.replace(/[^0-9Xx]/g, "") };
    else if (field === "publisher") where.publisher = { contains: q };
    else where.titleLower = { contains: q.toLowerCase() };
  }
  if (status) where.status = status;

  const [total, results, totalActive, totalInactive, totalNew] = q || status
    ? await Promise.all([
        db.journal.count({ where }),
        db.journal.findMany({ where, orderBy: { title: "asc" }, skip: (page - 1) * PAGE_SIZE, take: PAGE_SIZE }),
        db.journal.count({ where: { status: "Active" } }),
        db.journal.count({ where: { status: "Inactive" } }),
        db.journal.count({ where: { status: "Newly Accepted" } }),
      ])
    : await Promise.all([
        Promise.resolve(0),
        Promise.resolve([]),
        db.journal.count({ where: { status: "Active" } }),
        db.journal.count({ where: { status: "Inactive" } }),
        db.journal.count({ where: { status: "Newly Accepted" } }),
      ]);

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-serif-heading text-2xl font-semibold text-navy-950">Check Scopus Journal</h1>
        <p className="mt-1 text-sm text-slate-500">
          Search {(totalActive + totalInactive + totalNew).toLocaleString()} imported Scopus source records by title, ISSN, EISSN or publisher.
        </p>
      </div>

      <div className="grid grid-cols-3 gap-3 sm:max-w-md">
        <Card className="p-3 text-center">
          <p className="text-lg font-semibold text-success-600">{totalActive.toLocaleString()}</p>
          <p className="text-[10px] text-slate-500">🟢 Active</p>
        </Card>
        <Card className="p-3 text-center">
          <p className="text-lg font-semibold text-danger-600">{totalInactive.toLocaleString()}</p>
          <p className="text-[10px] text-slate-500">🔴 Discontinued</p>
        </Card>
        <Card className="p-3 text-center">
          <p className="text-lg font-semibold text-warning-600">{totalNew.toLocaleString()}</p>
          <p className="text-[10px] text-slate-500">🟡 Newly Accepted</p>
        </Card>
      </div>

      <Card>
        <CardContent className="pt-5">
          <form className="flex flex-col gap-3 sm:flex-row" action="/journals">
            <div className="flex-1">
              <Input name="q" defaultValue={q} placeholder="Search journal title, ISSN, EISSN or publisher…" />
            </div>
            <Select name="field" defaultValue={field} className="sm:w-40">
              <option value="title">Title</option>
              <option value="issn">ISSN</option>
              <option value="eissn">EISSN</option>
              <option value="publisher">Publisher</option>
            </Select>
            <Select name="status" defaultValue={status} className="sm:w-44">
              <option value="">Any status</option>
              <option value="Active">Active</option>
              <option value="Inactive">Discontinued</option>
              <option value="Newly Accepted">Newly Accepted</option>
            </Select>
            <Button type="submit">
              <Search className="h-4 w-4" /> Search
            </Button>
          </form>
        </CardContent>
      </Card>

      {q || status ? (
        <Card>
          <CardHeader>
            <CardTitle>{total.toLocaleString()} result(s)</CardTitle>
            <CardDescription>
              Data source: {DATASET_LABEL} · Last database update: {DATASET_UPDATE_DATE}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-2">
            {results.length === 0 ? (
              <EmptyState icon={Library} title="No journals matched your search" description="Try a broader term or a different field." />
            ) : (
              results.map((j) => (
                <Link
                  key={j.id}
                  href={`/journals/${j.id}`}
                  className="flex flex-col gap-2 rounded-lg border border-slate-200 px-4 py-3 hover:border-royal-400 hover:bg-royal-600/5 sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-navy-950">{j.title}</p>
                    <p className="text-xs text-slate-500">
                      {j.publisher ?? "Publisher not recorded"} {j.issn ? `· ISSN ${j.issn}` : ""} {j.sourceType ? `· ${j.sourceType}` : ""}
                    </p>
                  </div>
                  <JournalStatusBadge status={j.status} />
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
                      href={`/journals?q=${encodeURIComponent(q)}&field=${field}&status=${status}&page=${p}`}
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
      ) : (
        <EmptyState
          icon={Search}
          title="Search the imported Scopus dataset"
          description="Enter a journal title, ISSN, EISSN or publisher above to check its indexing status."
        />
      )}

      <Notice tone="verify">{SCOPUS_RECONFIRM_NOTICE}</Notice>
    </div>
  );
}
