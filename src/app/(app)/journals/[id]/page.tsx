import { db } from "@/lib/db";
import { requireUser } from "@/lib/auth";
import { notFound } from "next/navigation";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/Card";
import { Badge } from "@/components/ui/Badge";
import { Notice } from "@/components/ui/Notice";
import { Button } from "@/components/ui/Button";
import { Input, Select } from "@/components/ui/Form";
import { JournalStatusBadge } from "@/components/journals/JournalStatusBadge";
import { assessJournalSafety } from "@/lib/heuristics/journalSafety";
import { addToWatchlist, removeFromWatchlist } from "../actions";
import { DATASET_LABEL, DATASET_UPDATE_DATE, SCOPUS_RECONFIRM_NOTICE } from "@/lib/constants";
import { Bookmark, BookmarkCheck } from "lucide-react";

export default async function JournalDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const user = await requireUser();
  const { id } = await params;

  const journal = await db.journal.findUnique({
    where: { id },
    include: { statusHistory: { orderBy: { changedAt: "desc" } } },
  });
  if (!journal) notFound();

  const asjcCodes = (journal.asjcCodes ?? "")
    .split(";")
    .map((c) => parseInt(c.trim(), 10))
    .filter((n) => !Number.isNaN(n));
  const asjcCategories = asjcCodes.length
    ? await db.asjcCategory.findMany({ where: { code: { in: asjcCodes } } })
    : [];

  const watchlisted = await db.journalWatchlist.findUnique({
    where: { userId_journalId: { userId: user.id, journalId: journal.id } },
  });

  const safety = assessJournalSafety(journal);

  return (
    <div className="max-w-4xl space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <JournalStatusBadge status={journal.status} />
            {journal.sourceType ? <Badge tone="slate">{journal.sourceType}</Badge> : null}
          </div>
          <h1 className="mt-2 font-serif-heading text-2xl font-semibold text-navy-950">{journal.title}</h1>
          <p className="mt-1 text-sm text-slate-500">{journal.publisher ?? "Publisher not recorded"}</p>
        </div>
        <form action={watchlisted ? removeFromWatchlist : addToWatchlist} className="flex items-center gap-2">
          <input type="hidden" name="journalId" value={journal.id} />
          {!watchlisted ? (
            <Select name="category" className="w-40" defaultValue="">
              <option value="">General</option>
              <option value="AI Research">AI Research</option>
              <option value="Entrepreneurship">Entrepreneurship</option>
              <option value="Technology Management">Technology Management</option>
              <option value="Education">Education</option>
              <option value="Marketing">Marketing</option>
              <option value="Sustainability">Sustainability</option>
            </Select>
          ) : null}
          <Button type="submit" variant={watchlisted ? "secondary" : "gold"} size="sm">
            {watchlisted ? (
              <>
                <BookmarkCheck className="h-4 w-4" /> Watchlisted
              </>
            ) : (
              <>
                <Bookmark className="h-4 w-4" /> Add to Watchlist
              </>
            )}
          </Button>
        </form>
      </div>

      <div className="grid gap-6 md:grid-cols-3">
        <Card className="md:col-span-2">
          <CardHeader>
            <CardTitle>Journal Details</CardTitle>
          </CardHeader>
          <CardContent>
            <dl className="grid grid-cols-2 gap-x-4 gap-y-3 text-sm">
              <Detail label="ISSN" value={journal.issn ?? "—"} />
              <Detail label="EISSN" value={journal.eissn ?? "—"} />
              <Detail label="Coverage" value={journal.coverage ?? "—"} />
              <Detail label="Open Access" value={journal.oaStatus ?? "Not recorded"} />
              <Detail label="Title History" value={journal.titleHistory ?? "—"} />
              <Detail label="Related Title" value={journal.relatedTitle ?? "—"} />
              {journal.status === "Inactive" ? (
                <>
                  <Detail label="Final Coverage Year" value={journal.finalYear ?? "—"} />
                  <Detail label="Final Volume / Issue" value={`${journal.finalVolume ?? "—"} / ${journal.finalIssue ?? "—"}`} />
                </>
              ) : null}
              {journal.status === "Newly Accepted" && journal.acceptedDate ? (
                <Detail label="Date of Acceptance" value={journal.acceptedDate.toLocaleDateString()} />
              ) : null}
            </dl>

            {asjcCategories.length > 0 ? (
              <div className="mt-5">
                <p className="text-xs font-medium text-slate-500 mb-2">ASJC Subject Classification</p>
                <div className="flex flex-wrap gap-1.5">
                  {asjcCategories.map((c) => (
                    <Badge key={c.code} tone="royal">
                      {c.code} · {c.description}
                    </Badge>
                  ))}
                </div>
              </div>
            ) : null}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>MJ Journal Safety Score</CardTitle>
          </CardHeader>
          <CardContent>
            <Badge tone={safety.tone} className="text-sm px-3 py-1">
              {safety.tone === "success" ? "🟢" : safety.tone === "warning" ? "🟡" : "🔴"} {safety.level}
            </Badge>
            <ul className="mt-3 space-y-1.5 text-xs text-slate-600">
              {safety.reasons.map((r, i) => (
                <li key={i} className="flex gap-1.5">
                  <span className="text-slate-400">•</span> {r}
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      </div>

      {journal.statusHistory.length > 0 ? (
        <Card>
          <CardHeader>
            <CardTitle>Status History</CardTitle>
            <CardDescription>Historical status is preserved — never silently overwritten.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-2">
            {journal.statusHistory.map((h) => (
              <div key={h.id} className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2 text-xs">
                <span>
                  {h.previousStatus ?? "—"} &rarr; <strong>{h.newStatus}</strong>
                </span>
                <span className="text-slate-400">
                  {h.datasetLabel} · {h.changedAt.toLocaleDateString()}
                </span>
              </div>
            ))}
          </CardContent>
        </Card>
      ) : null}

      <Notice tone="verify">
        {SCOPUS_RECONFIRM_NOTICE} Data source: {DATASET_LABEL} · Last database update: {DATASET_UPDATE_DATE}
      </Notice>
    </div>
  );
}

function Detail({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-xs text-slate-400">{label}</dt>
      <dd className="text-navy-950">{value}</dd>
    </div>
  );
}
