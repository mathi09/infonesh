import { requireUser } from "@/lib/auth";
import { db } from "@/lib/db";
import { Card, CardContent } from "@/components/ui/Card";
import { Badge } from "@/components/ui/Badge";
import { LinkButton } from "@/components/ui/Button";
import { ProgressBar } from "@/components/ui/ProgressBar";
import { EmptyState } from "@/components/ui/Empty";
import { PROJECT_STATUS_LABELS } from "@/lib/constants";
import { FolderKanban, Plus } from "lucide-react";
import Link from "next/link";

export default async function ProjectsPage() {
  const user = await requireUser();
  const projects = await db.researchProject.findMany({
    where: { OR: [{ leaderId: user.id }, { members: { some: { userId: user.id } } }] },
    include: { leader: { include: { profile: true } }, _count: { select: { members: true, manuscripts: true, milestones: true } } },
    orderBy: { updatedAt: "desc" },
  });

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="font-serif-heading text-2xl font-semibold text-navy-950">My Research</h1>
          <p className="mt-1 text-sm text-slate-500">{projects.length} research project(s)</p>
        </div>
        <LinkButton href="/projects/new">
          <Plus className="h-4 w-4" /> New Research Project
        </LinkButton>
      </div>

      {projects.length === 0 ? (
        <EmptyState icon={FolderKanban} title="No research projects yet" description="Create your first project to start tracking the full research lifecycle." action={<LinkButton href="/projects/new">Create Project</LinkButton>} />
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {projects.map((p) => (
            <Link key={p.id} href={`/projects/${p.id}`}>
              <Card className="h-full p-5 transition-colors hover:border-royal-400">
                <div className="flex items-start justify-between gap-2">
                  <h3 className="text-sm font-semibold text-navy-950">{p.title}</h3>
                  <Badge tone="royal">{PROJECT_STATUS_LABELS[p.status] ?? p.status}</Badge>
                </div>
                <p className="mt-1 line-clamp-2 text-xs text-slate-500">{p.description || "No description yet."}</p>
                <div className="mt-4">
                  <div className="flex items-center justify-between text-[10px] text-slate-500">
                    <span>Project Completion</span>
                    <span>{p.completion}%</span>
                  </div>
                  <ProgressBar value={p.completion} className="mt-1" />
                </div>
                <div className="mt-3 flex gap-3 text-[10px] text-slate-400">
                  <span>{p._count.members + 1} member(s)</span>
                  <span>{p._count.milestones} milestone(s)</span>
                  <span>{p._count.manuscripts} manuscript(s)</span>
                </div>
              </Card>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
