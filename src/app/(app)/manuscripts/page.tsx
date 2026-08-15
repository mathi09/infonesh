import { requireUser } from "@/lib/auth";
import { db } from "@/lib/db";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { Input, Label, Select, Textarea } from "@/components/ui/Form";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { EmptyState } from "@/components/ui/Empty";
import { createManuscript } from "./actions";
import { MANUSCRIPT_STATUSES, MANUSCRIPT_STATUS_LABELS } from "@/lib/constants";
import { ClipboardList } from "lucide-react";
import Link from "next/link";

export default async function ManuscriptsPage() {
  const user = await requireUser();
  const [manuscripts, projects] = await Promise.all([
    db.manuscript.findMany({ where: { correspondingAuthorId: user.id }, orderBy: { updatedAt: "desc" } }),
    db.researchProject.findMany({ where: { OR: [{ leaderId: user.id }, { members: { some: { userId: user.id } } }] }, select: { id: true, title: true } }),
  ]);

  const columns = MANUSCRIPT_STATUSES;

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <div className="rounded-lg bg-royal-600/10 p-2.5 text-royal-600">
          <ClipboardList className="h-6 w-6" />
        </div>
        <div>
          <h1 className="font-serif-heading text-2xl font-semibold text-navy-950">Manuscript Management</h1>
          <p className="mt-0.5 text-sm text-slate-500">{manuscripts.length} manuscript(s) in your pipeline.</p>
        </div>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>New Manuscript</CardTitle>
        </CardHeader>
        <CardContent>
          <form action={createManuscript} className="grid gap-3 sm:grid-cols-3">
            <Input name="title" placeholder="Manuscript title" required className="sm:col-span-3" />
            {projects.length > 0 ? (
              <Select name="projectId" defaultValue="">
                <option value="">No linked project</option>
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.title}
                  </option>
                ))}
              </Select>
            ) : null}
            <Textarea name="abstract" placeholder="Abstract (optional)" rows={2} className="sm:col-span-3" />
            <Button type="submit" className="sm:col-span-3 sm:w-fit">
              Add Manuscript
            </Button>
          </form>
        </CardContent>
      </Card>

      {manuscripts.length === 0 ? (
        <EmptyState title="No manuscripts yet" />
      ) : (
        <div className="overflow-x-auto">
          <div className="flex gap-3 pb-2" style={{ minWidth: `${columns.length * 220}px` }}>
            {columns.map((status) => (
              <div key={status} className="w-56 shrink-0">
                <div className="mb-2 flex items-center justify-between">
                  <p className="text-xs font-medium text-slate-500">{MANUSCRIPT_STATUS_LABELS[status]}</p>
                  <Badge tone="slate">{manuscripts.filter((m) => m.status === status).length}</Badge>
                </div>
                <div className="space-y-2">
                  {manuscripts
                    .filter((m) => m.status === status)
                    .map((m) => (
                      <Link key={m.id} href={`/manuscripts/${m.id}`}>
                        <Card className="p-3 hover:border-royal-400">
                          <p className="text-xs font-medium text-navy-950 line-clamp-3">{m.title}</p>
                          {m.revisionDeadline ? <p className="mt-1 text-[10px] text-danger-600">Due {m.revisionDeadline.toLocaleDateString()}</p> : null}
                        </Card>
                      </Link>
                    ))}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
