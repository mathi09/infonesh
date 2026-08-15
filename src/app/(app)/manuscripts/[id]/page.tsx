import { requireUser } from "@/lib/auth";
import { db } from "@/lib/db";
import { notFound } from "next/navigation";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/Card";
import { Input, Label, Select, Textarea } from "@/components/ui/Form";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { EmptyState } from "@/components/ui/Empty";
import { MANUSCRIPT_STATUSES, MANUSCRIPT_STATUS_LABELS } from "@/lib/constants";
import { updateManuscriptStatus, updateManuscriptDetails, addReviewerComment, respondToComment } from "../actions";

export default async function ManuscriptDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const user = await requireUser();
  const { id } = await params;

  const manuscript = await db.manuscript.findFirst({
    where: { id, correspondingAuthorId: user.id },
    include: { reviews: { orderBy: { reviewerNo: "asc" } }, project: true },
  });
  if (!manuscript) notFound();

  return (
    <div className="max-w-4xl space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <Badge tone="royal">{MANUSCRIPT_STATUS_LABELS[manuscript.status]}</Badge>
          <h1 className="mt-2 font-serif-heading text-2xl font-semibold text-navy-950">{manuscript.title}</h1>
          {manuscript.project ? <p className="mt-1 text-sm text-slate-500">Linked project: {manuscript.project.title}</p> : null}
        </div>
        <form action={updateManuscriptStatus} className="flex gap-2">
          <input type="hidden" name="id" value={manuscript.id} />
          <Select name="status" defaultValue={manuscript.status} className="w-48">
            {MANUSCRIPT_STATUSES.map((s) => (
              <option key={s} value={s}>
                {MANUSCRIPT_STATUS_LABELS[s]}
              </option>
            ))}
          </Select>
          <Button type="submit" size="sm" variant="secondary">
            Update
          </Button>
        </form>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Submission Details</CardTitle>
        </CardHeader>
        <CardContent>
          <form action={updateManuscriptDetails} className="grid gap-3 sm:grid-cols-3">
            <input type="hidden" name="id" value={manuscript.id} />
            <div>
              <Label htmlFor="manuscriptRef">Manuscript ID</Label>
              <Input id="manuscriptRef" name="manuscriptRef" defaultValue={manuscript.manuscriptRef ?? ""} />
            </div>
            <div>
              <Label htmlFor="doi">DOI</Label>
              <Input id="doi" name="doi" defaultValue={manuscript.doi ?? ""} />
            </div>
            <div>
              <Label htmlFor="revisionDeadline">Revision deadline</Label>
              <Input id="revisionDeadline" name="revisionDeadline" type="date" defaultValue={manuscript.revisionDeadline?.toISOString().slice(0, 10) ?? ""} />
            </div>
            <Button type="submit" size="sm" variant="secondary" className="sm:col-span-3 sm:w-fit">
              Save Details
            </Button>
          </form>
          <dl className="mt-4 grid grid-cols-3 gap-3 text-xs text-slate-500">
            <div>
              <dt>Submitted</dt>
              <dd className="text-navy-900">{manuscript.submissionDate?.toLocaleDateString() ?? "—"}</dd>
            </div>
            <div>
              <dt>Accepted</dt>
              <dd className="text-navy-900">{manuscript.acceptanceDate?.toLocaleDateString() ?? "—"}</dd>
            </div>
            <div>
              <dt>Published</dt>
              <dd className="text-navy-900">{manuscript.publicationDate?.toLocaleDateString() ?? "—"}</dd>
            </div>
          </dl>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Reviewer Response Workspace</CardTitle>
          <CardDescription>Generate a response-to-reviewers table as you address each comment.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {manuscript.reviews.length === 0 ? (
            <EmptyState title="No reviewer comments recorded yet" />
          ) : (
            manuscript.reviews.map((r) => (
              <div key={r.id} className="rounded-lg border border-slate-200 p-3">
                <div className="flex items-center justify-between">
                  <Badge tone="navy">Reviewer {r.reviewerNo}</Badge>
                  <Badge tone={r.status === "Addressed" ? "success" : "warning"}>{r.status}</Badge>
                </div>
                <p className="mt-2 text-xs text-slate-600">
                  <strong className="text-navy-900">Comment: </strong>
                  {r.comment}
                </p>
                {r.status === "Addressed" ? (
                  <div className="mt-2 space-y-1 text-xs">
                    <p>
                      <strong className="text-navy-900">Author response: </strong>
                      {r.authorResponse}
                    </p>
                    <p>
                      <strong className="text-navy-900">Revision made: </strong>
                      {r.revisionMade} {r.pageNumber ? `(p. ${r.pageNumber})` : ""}
                    </p>
                  </div>
                ) : (
                  <form action={respondToComment} className="mt-2 grid gap-2 sm:grid-cols-3">
                    <input type="hidden" name="commentId" value={r.id} />
                    <input type="hidden" name="manuscriptId" value={manuscript.id} />
                    <Textarea name="authorResponse" placeholder="Author response" rows={2} className="sm:col-span-2" />
                    <Textarea name="revisionMade" placeholder="Revision made" rows={2} />
                    <Input name="pageNumber" placeholder="Page no." />
                    <Button type="submit" size="sm" variant="secondary" className="sm:col-span-4 sm:w-fit">
                      Mark Addressed
                    </Button>
                  </form>
                )}
              </div>
            ))
          )}
          <form action={addReviewerComment} className="flex gap-2 pt-2">
            <input type="hidden" name="manuscriptId" value={manuscript.id} />
            <Input name="reviewerNo" type="number" min={1} defaultValue={1} className="w-24" />
            <Textarea name="comment" rows={1} placeholder="New reviewer comment…" required className="flex-1" />
            <Button type="submit" size="sm">
              Add
            </Button>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
