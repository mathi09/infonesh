import { requireUser } from "@/lib/auth";
import { db } from "@/lib/db";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/Card";
import { Select } from "@/components/ui/Form";
import { Button, LinkButton } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { EmptyState } from "@/components/ui/Empty";
import { FrameworkEditor, type Construct } from "./FrameworkEditor";
import { FrameworkDiagram } from "./FrameworkDiagram";
import type { FrameworkConnection } from "../actions";
import { Workflow } from "lucide-react";

export default async function FrameworkBuilderPage({
  searchParams,
}: {
  searchParams: Promise<{ projectId?: string; frameworkId?: string }>;
}) {
  const user = await requireUser();
  const sp = await searchParams;

  const [projects, theories] = await Promise.all([
    db.researchProject.findMany({
      where: { OR: [{ leaderId: user.id }, { members: { some: { userId: user.id } } }] },
      orderBy: { updatedAt: "desc" },
    }),
    db.theory.findMany({ orderBy: { name: "asc" }, select: { id: true, name: true } }),
  ]);
  const activeProjectId = sp.projectId || projects[0]?.id;

  const framework = activeProjectId
    ? sp.frameworkId
      ? await db.framework.findUnique({ where: { id: sp.frameworkId }, include: { hypotheses: true } })
      : await db.framework.findFirst({ where: { projectId: activeProjectId }, orderBy: { createdAt: "desc" }, include: { hypotheses: true } })
    : null;

  return (
    <div className="max-w-4xl space-y-6">
      <div className="flex items-center gap-3">
        <div className="rounded-lg bg-royal-600/10 p-2.5 text-royal-600">
          <Workflow className="h-6 w-6" />
        </div>
        <div>
          <h1 className="font-serif-heading text-2xl font-semibold text-navy-950">Conceptual Framework Builder</h1>
          <p className="mt-0.5 text-sm text-slate-500">Define constructs and generate a framework diagram with hypotheses.</p>
        </div>
      </div>

      {projects.length === 0 ? (
        <EmptyState title="Create a research project first" action={<LinkButton href="/projects/new">New Project</LinkButton>} />
      ) : (
        <>
          <form action="/research-lab/framework-builder" method="get" className="flex items-end gap-2">
            <div className="flex-1">
              <label className="mb-1 block text-xs font-medium text-slate-600">Research project</label>
              <Select name="projectId" defaultValue={activeProjectId}>
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.title}
                  </option>
                ))}
              </Select>
            </div>
            <Button type="submit" variant="secondary" size="sm">
              Switch
            </Button>
          </form>

          <Card>
            <CardHeader>
              <CardTitle>Build Constructs</CardTitle>
              <CardDescription>Add independent, dependent, mediating, moderating and control variables.</CardDescription>
            </CardHeader>
            <CardContent>
              <FrameworkEditor projectId={activeProjectId!} theories={theories} />
            </CardContent>
          </Card>

          {framework ? (
            <>
              <Card>
                <CardHeader>
                  <CardTitle>Framework Diagram</CardTitle>
                  {framework.theoryBasis ? <CardDescription>Theoretical basis: {framework.theoryBasis}</CardDescription> : null}
                </CardHeader>
                <CardContent>
                  <FrameworkDiagram
                    constructs={JSON.parse(framework.constructs) as Construct[]}
                    connections={JSON.parse(framework.connections) as FrameworkConnection[]}
                  />
                  <p className="mt-2 text-xs text-slate-400">
                    Diagram rendered as inline SVG — right-click and &quot;Save image as…&quot; or screenshot to export.
                  </p>
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle>Generated Hypotheses</CardTitle>
                </CardHeader>
                <CardContent className="space-y-2">
                  {framework.hypotheses.map((h) => (
                    <div key={h.id} className="rounded-lg border border-slate-200 px-4 py-3">
                      <div className="flex items-center gap-2">
                        <Badge tone="royal">{h.code}</Badge>
                        <Badge tone="slate">{h.type}</Badge>
                      </div>
                      <p className="mt-1.5 text-sm text-navy-950">{h.statement}</p>
                      {h.reasoning ? <p className="mt-1 text-xs text-slate-500">{h.reasoning}</p> : null}
                    </div>
                  ))}
                </CardContent>
              </Card>
            </>
          ) : null}
        </>
      )}
    </div>
  );
}
