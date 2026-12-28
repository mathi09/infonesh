import { requireUser } from "@/lib/auth";
import { db } from "@/lib/db";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/Card";
import { Textarea, Label, Select } from "@/components/ui/Form";
import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/Empty";
import { saveProblemStatement } from "../actions";
import { Puzzle } from "lucide-react";
import { LinkButton } from "@/components/ui/Button";

export default async function ProblemBuilderPage({
  searchParams,
}: {
  searchParams: Promise<{ projectId?: string }>;
}) {
  const user = await requireUser();
  const sp = await searchParams;

  const projects = await db.researchProject.findMany({
    where: { OR: [{ leaderId: user.id }, { members: { some: { userId: user.id } } }] },
    orderBy: { updatedAt: "desc" },
  });

  const activeProjectId = sp.projectId || projects[0]?.id;
  const existing = activeProjectId ? await db.problemStatement.findFirst({ where: { projectId: activeProjectId } }) : null;

  return (
    <div className="max-w-3xl space-y-6">
      <div className="flex items-center gap-3">
        <div className="rounded-lg bg-royal-600/10 p-2.5 text-royal-600">
          <Puzzle className="h-6 w-6" />
        </div>
        <div>
          <h1 className="font-serif-heading text-2xl font-semibold text-navy-950">Research Problem Builder</h1>
          <p className="mt-0.5 text-sm text-slate-500">Work through the ideal-vs-actual gap to build a structured problem statement.</p>
        </div>
      </div>

      {projects.length === 0 ? (
        <EmptyState title="Create a research project first" action={<LinkButton href="/projects/new">New Project</LinkButton>} />
      ) : (
        <>
          <form action="/research-lab/problem-builder" method="get" className="flex items-end gap-2">
            <div className="flex-1">
              <Label htmlFor="projectId">Research project</Label>
              <Select id="projectId" name="projectId" defaultValue={activeProjectId}>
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
              <CardTitle>Guided Builder</CardTitle>
            </CardHeader>
            <CardContent>
              <form action={saveProblemStatement} className="space-y-4">
                <input type="hidden" name="projectId" value={activeProjectId} />
                <BuilderField name="idealSituation" label="Ideal situation" hint="What should theoretically or practically happen?" defaultValue={existing?.idealSituation ?? ""} />
                <BuilderField name="currentSituation" label="Current situation" hint="What is actually happening?" defaultValue={existing?.currentSituation ?? ""} />
                <BuilderField name="evidence" label="Evidence" hint="What empirical evidence demonstrates the issue?" defaultValue={existing?.evidence ?? ""} />
                <BuilderField name="knowledgeGap" label="Knowledge gap" hint="What does existing literature fail to explain?" defaultValue={existing?.knowledgeGap ?? ""} />
                <BuilderField name="consequence" label="Consequence" hint="Why does this problem matter?" defaultValue={existing?.consequence ?? ""} />
                <BuilderField name="researchResponse" label="Research response" hint="How will the proposed study address the issue?" defaultValue={existing?.researchResponse ?? ""} />
                <Button type="submit">Generate Problem Statement</Button>
              </form>
            </CardContent>
          </Card>

          {existing?.generatedStatement ? (
            <Card>
              <CardHeader>
                <CardTitle>Structured Problem Statement</CardTitle>
                <CardDescription>Draft — review and refine before use in your manuscript.</CardDescription>
              </CardHeader>
              <CardContent>
                <p className="text-sm leading-relaxed text-navy-900">{existing.generatedStatement}</p>
              </CardContent>
            </Card>
          ) : null}
        </>
      )}
    </div>
  );
}

function BuilderField({ name, label, hint, defaultValue }: { name: string; label: string; hint: string; defaultValue: string }) {
  return (
    <div>
      <Label htmlFor={name}>{label}</Label>
      <p className="mb-1 text-xs text-slate-400">{hint}</p>
      <Textarea id={name} name={name} rows={2} defaultValue={defaultValue} />
    </div>
  );
}
