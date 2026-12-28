import { requireUser } from "@/lib/auth";
import { db } from "@/lib/db";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/Card";
import { Textarea, Label, Select } from "@/components/ui/Form";
import { Button, LinkButton } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { EmptyState } from "@/components/ui/Empty";
import { Notice } from "@/components/ui/Notice";
import { analyzeGaps } from "../actions";
import { SearchCode } from "lucide-react";
import { AI_VERIFICATION_NOTICE } from "@/lib/constants";

interface GapRow {
  study: string;
  context: string;
  theory: string;
  method: string;
  variables: string;
  findings: string;
  limitation: string;
  gapTypes: string[];
}

export default async function GapAnalyzerPage({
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

  const latest = activeProjectId
    ? await db.gapAnalysis.findFirst({ where: { projectId: activeProjectId }, orderBy: { createdAt: "desc" } })
    : null;
  const rows: GapRow[] = latest ? JSON.parse(latest.gapMatrix) : [];

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <div className="rounded-lg bg-royal-600/10 p-2.5 text-royal-600">
          <SearchCode className="h-6 w-6" />
        </div>
        <div>
          <h1 className="font-serif-heading text-2xl font-semibold text-navy-950">AI Research Gap Analyzer</h1>
          <p className="mt-0.5 text-sm text-slate-500">Turn a literature summary into a structured Research Gap Matrix.</p>
        </div>
      </div>

      {projects.length === 0 ? (
        <EmptyState title="Create a research project first" action={<LinkButton href="/projects/new">New Project</LinkButton>} />
      ) : (
        <>
          <form action="/research-lab/gap-analyzer" method="get" className="flex items-end gap-2">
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
              <CardTitle>Paste Literature Summary</CardTitle>
              <CardDescription>
                One study per line, pipe-separated:{" "}
                <code className="rounded bg-slate-100 px-1 py-0.5">Study | Context | Theory | Method | Variables | Findings | Limitation</code>
              </CardDescription>
            </CardHeader>
            <CardContent>
              <form action={analyzeGaps} className="space-y-3">
                <input type="hidden" name="projectId" value={activeProjectId} />
                <Textarea
                  name="sourceText"
                  rows={8}
                  required
                  placeholder={
                    "Tan (2022) | Malaysian SMEs | TAM | Quantitative survey | Perceived usefulness, adoption intention | Positive effect on adoption | Small sample size, single country context\nLee & Wong (2021) | Singapore banking | UTAUT | Mixed methods | Trust, behavioural intention | Trust partially mediates | Findings inconsistent across age groups"
                  }
                />
                <Button type="submit">Analyse Gaps</Button>
              </form>
            </CardContent>
          </Card>

          {rows.length > 0 ? (
            <Card>
              <CardHeader>
                <CardTitle>Research Gap Matrix</CardTitle>
              </CardHeader>
              <CardContent className="overflow-x-auto">
                <table className="w-full min-w-[900px] text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 text-left text-slate-500">
                      <th className="py-2 pr-3">Previous Study</th>
                      <th className="py-2 pr-3">Context</th>
                      <th className="py-2 pr-3">Theory</th>
                      <th className="py-2 pr-3">Method</th>
                      <th className="py-2 pr-3">Variables</th>
                      <th className="py-2 pr-3">Findings</th>
                      <th className="py-2 pr-3">Limitation</th>
                      <th className="py-2 pr-3">Identified Gap</th>
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map((r, i) => (
                      <tr key={i} className="border-b border-slate-100 align-top">
                        <td className="py-2 pr-3 font-medium text-navy-950">{r.study}</td>
                        <td className="py-2 pr-3">{r.context}</td>
                        <td className="py-2 pr-3">{r.theory}</td>
                        <td className="py-2 pr-3">{r.method}</td>
                        <td className="py-2 pr-3">{r.variables}</td>
                        <td className="py-2 pr-3">{r.findings}</td>
                        <td className="py-2 pr-3">{r.limitation}</td>
                        <td className="py-2 pr-3">
                          <div className="flex flex-wrap gap-1">
                            {r.gapTypes.map((g) => (
                              <Badge key={g} tone="warning">
                                {g}
                              </Badge>
                            ))}
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </CardContent>
            </Card>
          ) : null}

          <Notice tone="verify">{AI_VERIFICATION_NOTICE} Gap classification is keyword-based and indicative only — confirm each gap against the original sources.</Notice>
        </>
      )}
    </div>
  );
}
