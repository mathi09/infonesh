import { requireRole } from "@/lib/auth";
import { db } from "@/lib/db";
import { notFound } from "next/navigation";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { Select, Textarea } from "@/components/ui/Form";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { EmptyState } from "@/components/ui/Empty";
import { updateStage, addComment } from "../actions";
import { SUPERVISION_STAGES, SUPERVISION_STAGE_LABELS } from "@/lib/constants";

export default async function SupervisionDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const user = await requireRole(["SUPERVISOR", "FACULTY_ADMIN", "UNIVERSITY_ADMIN", "SYSTEM_ADMIN"]);
  const { id } = await params;

  const supervision = await db.supervision.findFirst({
    where: { id, supervisorId: user.id },
    include: { student: { include: { profile: true } }, comments: { orderBy: { createdAt: "desc" } } },
  });
  if (!supervision) notFound();

  return (
    <div className="max-w-3xl space-y-6">
      <div>
        <h1 className="font-serif-heading text-2xl font-semibold text-navy-950">{supervision.student.profile?.fullName ?? supervision.student.email}</h1>
        <p className="mt-1 text-sm text-slate-500">
          {supervision.programme} {supervision.thesisTitle ? `· ${supervision.thesisTitle}` : ""}
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Research Milestone Stage</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="mb-4 flex flex-wrap gap-1.5">
            {SUPERVISION_STAGES.map((stage) => (
              <Badge key={stage} tone={stage === supervision.stage ? "royal" : "slate"}>
                {SUPERVISION_STAGE_LABELS[stage]}
              </Badge>
            ))}
          </div>
          <form action={updateStage} className="flex gap-2">
            <input type="hidden" name="id" value={supervision.id} />
            <Select name="stage" defaultValue={supervision.stage} className="w-56">
              {SUPERVISION_STAGES.map((s) => (
                <option key={s} value={s}>
                  {SUPERVISION_STAGE_LABELS[s]}
                </option>
              ))}
            </Select>
            <Button type="submit" size="sm" variant="secondary">
              Update Stage
            </Button>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Supervisor Comments</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          {supervision.comments.length === 0 ? (
            <EmptyState title="No comments yet" />
          ) : (
            supervision.comments.map((c) => (
              <div key={c.id} className="rounded-lg border border-slate-200 px-3 py-2 text-sm">
                <p className="text-navy-900">{c.comment}</p>
                <p className="mt-1 text-[10px] text-slate-400">{c.createdAt.toLocaleString()}</p>
              </div>
            ))
          )}
          <form action={addComment} className="flex gap-2 pt-2">
            <input type="hidden" name="supervisionId" value={supervision.id} />
            <Textarea name="comment" rows={2} placeholder="Add a comment on this student's progress…" required className="flex-1" />
            <Button type="submit" size="sm">
              Post
            </Button>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
