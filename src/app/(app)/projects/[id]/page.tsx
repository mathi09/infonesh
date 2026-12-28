import { requireUser } from "@/lib/auth";
import { db } from "@/lib/db";
import { notFound } from "next/navigation";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { Badge } from "@/components/ui/Badge";
import { Button, LinkButton } from "@/components/ui/Button";
import { Input, Select } from "@/components/ui/Form";
import { ProgressBar } from "@/components/ui/ProgressBar";
import { EmptyState } from "@/components/ui/Empty";
import { PROJECT_STATUSES, PROJECT_STATUS_LABELS, MANUSCRIPT_STATUS_LABELS } from "@/lib/constants";
import { updateProjectStatus, updateCompletion, addMilestone, toggleMilestone, addMemberByEmail } from "../actions";
import { CheckCircle2, Circle, Plus } from "lucide-react";
import Link from "next/link";

export default async function ProjectDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const user = await requireUser();
  const { id } = await params;

  const project = await db.researchProject.findFirst({
    where: { id, OR: [{ leaderId: user.id }, { members: { some: { userId: user.id } } }] },
    include: {
      leader: { include: { profile: true } },
      members: { include: { user: { include: { profile: true } } } },
      milestones: { orderBy: { dueDate: "asc" } },
      manuscripts: true,
      grants: true,
      _count: { select: { literatureItems: true, frameworks: true, gapAnalyses: true } },
    },
  });
  if (!project) notFound();

  return (
    <div className="max-w-5xl space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <Badge tone="royal">{PROJECT_STATUS_LABELS[project.status] ?? project.status}</Badge>
          <h1 className="mt-2 font-serif-heading text-2xl font-semibold text-navy-950">{project.title}</h1>
          <p className="mt-1 max-w-2xl text-sm text-slate-500">{project.description || "No description yet."}</p>
        </div>
        <div className="flex flex-col gap-2 sm:flex-row">
          <form action={updateProjectStatus} className="flex gap-2">
            <input type="hidden" name="projectId" value={project.id} />
            <Select name="status" defaultValue={project.status} className="w-44">
              {PROJECT_STATUSES.map((s) => (
                <option key={s} value={s}>
                  {PROJECT_STATUS_LABELS[s]}
                </option>
              ))}
            </Select>
            <Button type="submit" size="sm" variant="secondary">
              Update
            </Button>
          </form>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Project Completion</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="flex items-center gap-3">
              <ProgressBar value={project.completion} className="flex-1" />
              <span className="text-sm font-semibold text-navy-950">{project.completion}%</span>
            </div>
            <form action={updateCompletion} className="mt-3 flex items-center gap-2">
              <input type="hidden" name="projectId" value={project.id} />
              <Input type="range" name="completion" min={0} max={100} defaultValue={project.completion} className="flex-1 p-0" />
              <Button type="submit" size="sm" variant="secondary">
                Save
              </Button>
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Linked Work</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            <LinkedRow label="Literature items" count={project._count.literatureItems} href="/literature" />
            <LinkedRow label="Frameworks" count={project._count.frameworks} href="/research-lab/framework-builder" />
            <LinkedRow label="Gap analyses" count={project._count.gapAnalyses} href="/research-lab/gap-analyzer" />
            <LinkedRow label="Manuscripts" count={project.manuscripts.length} href="/manuscripts" />
            <LinkedRow label="Grants" count={project.grants.length} href="/grants" />
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Milestones</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2">
          {project.milestones.length === 0 ? (
            <EmptyState title="No milestones yet" />
          ) : (
            project.milestones.map((m) => (
              <form key={m.id} action={toggleMilestone} className="flex items-center gap-3 rounded-lg border border-slate-200 px-3 py-2">
                <input type="hidden" name="milestoneId" value={m.id} />
                <input type="hidden" name="projectId" value={project.id} />
                <button type="submit" className="text-royal-600">
                  {m.completed ? <CheckCircle2 className="h-5 w-5" /> : <Circle className="h-5 w-5 text-slate-300" />}
                </button>
                <span className={`flex-1 text-sm ${m.completed ? "text-slate-400 line-through" : "text-navy-950"}`}>{m.title}</span>
                {m.dueDate ? <span className="text-xs text-slate-400">{m.dueDate.toLocaleDateString()}</span> : null}
              </form>
            ))
          )}
          <form action={addMilestone} className="flex gap-2 pt-2">
            <input type="hidden" name="projectId" value={project.id} />
            <Input name="title" placeholder="New milestone…" required className="flex-1" />
            <Input name="dueDate" type="date" className="w-auto" />
            <Button type="submit" size="sm" variant="secondary">
              <Plus className="h-4 w-4" /> Add
            </Button>
          </form>
        </CardContent>
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Team</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            <div className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2 text-sm">
              <span>{project.leader.profile?.fullName ?? project.leader.email}</span>
              <Badge tone="gold">Project Leader</Badge>
            </div>
            {project.members.map((m) => (
              <div key={m.id} className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2 text-sm">
                <span>{m.user.profile?.fullName ?? m.user.email}</span>
                <Badge tone="slate">{m.role}</Badge>
              </div>
            ))}
            {project.leaderId === user.id ? (
              <form action={addMemberByEmail} className="flex gap-2 pt-2">
                <input type="hidden" name="projectId" value={project.id} />
                <Input name="email" type="email" placeholder="colleague@university.edu" required className="flex-1" />
                <Select name="role" className="w-40">
                  <option>Co-Researcher</option>
                  <option>Research Assistant</option>
                  <option>Student</option>
                </Select>
                <Button type="submit" size="sm" variant="secondary">
                  Add
                </Button>
              </form>
            ) : null}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Manuscripts</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            {project.manuscripts.length === 0 ? (
              <EmptyState title="No manuscripts linked yet" action={<LinkButton href="/manuscripts" size="sm">Go to Manuscripts</LinkButton>} />
            ) : (
              project.manuscripts.map((m) => (
                <Link key={m.id} href="/manuscripts" className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2 text-sm hover:border-royal-400">
                  <span className="truncate">{m.title}</span>
                  <Badge tone="royal">{MANUSCRIPT_STATUS_LABELS[m.status] ?? m.status}</Badge>
                </Link>
              ))
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

function LinkedRow({ label, count, href }: { label: string; count: number; href: string }) {
  return (
    <Link href={href} className="flex items-center justify-between rounded-lg px-2 py-1.5 hover:bg-slate-50">
      <span className="text-slate-600">{label}</span>
      <span className="font-medium text-navy-950">{count}</span>
    </Link>
  );
}
