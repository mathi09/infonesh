import { requireUser } from "@/lib/auth";
import { db } from "@/lib/db";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/Card";
import { Input, Label, Select, Textarea } from "@/components/ui/Form";
import { Button, LinkButton } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { ProgressBar } from "@/components/ui/ProgressBar";
import { EmptyState } from "@/components/ui/Empty";
import { Notice } from "@/components/ui/Notice";
import { updateDataCollection, addQuestionnaireItem, updateEthics, addAnalysisRecord } from "./actions";
import { BarChart3 } from "lucide-react";

const ANALYSIS_TYPES = ["Descriptive", "Reliability", "Regression", "ANOVA", "Mediation", "Moderation", "CFA", "SEM", "PLS-SEM", "Thematic"];

export default async function DataAnalysisPage({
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

  if (!activeProjectId) {
    return (
      <div className="space-y-6">
        <Header />
        <EmptyState title="Create a research project first" action={<LinkButton href="/projects/new">New Project</LinkButton>} />
      </div>
    );
  }

  const [tracker, ethics, questionnaireItems, analysisRecords] = await Promise.all([
    db.dataCollectionTracker.findUnique({ where: { projectId: activeProjectId } }),
    db.ethicsApproval.findUnique({ where: { projectId: activeProjectId } }),
    db.questionnaireItem.findMany({ where: { projectId: activeProjectId }, orderBy: { createdAt: "asc" } }),
    db.analysisRecord.findMany({ where: { projectId: activeProjectId }, orderBy: { createdAt: "desc" } }),
  ]);

  const responseRate = tracker && tracker.targetSample > 0 ? Math.round((tracker.validResponses / tracker.targetSample) * 100) : 0;

  return (
    <div className="space-y-6">
      <Header />

      <form action="/data-analysis" method="get" className="flex items-end gap-2">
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
          <CardTitle>Data Collection Tracker</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="mb-4">
            <div className="flex items-center justify-between text-xs text-slate-500">
              <span>Target: {tracker?.targetSample ?? 0}</span>
              <span>
                Valid responses: {tracker?.validResponses ?? 0} · {responseRate}% Complete
              </span>
            </div>
            <ProgressBar value={responseRate} className="mt-1" />
          </div>
          <form action={updateDataCollection} className="grid gap-3 sm:grid-cols-5">
            <input type="hidden" name="projectId" value={activeProjectId} />
            <TrackerField name="population" label="Population" defaultValue={tracker?.population ?? ""} isText />
            <TrackerField name="targetSample" label="Target sample" defaultValue={tracker?.targetSample ?? 0} />
            <TrackerField name="invitationsSent" label="Invitations sent" defaultValue={tracker?.invitationsSent ?? 0} />
            <TrackerField name="responses" label="Responses" defaultValue={tracker?.responses ?? 0} />
            <TrackerField name="validResponses" label="Valid responses" defaultValue={tracker?.validResponses ?? 0} />
            <TrackerField name="rejectedResponses" label="Rejected responses" defaultValue={tracker?.rejectedResponses ?? 0} />
            <Button type="submit" size="sm" className="sm:col-span-5 sm:w-fit">
              Update Tracker
            </Button>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Research Ethics</CardTitle>
          <CardDescription>This module supports record-keeping only — it never replaces institutional ethics review.</CardDescription>
        </CardHeader>
        <CardContent>
          <form action={updateEthics} className="grid gap-3 sm:grid-cols-3">
            <input type="hidden" name="projectId" value={activeProjectId} />
            <div>
              <Label htmlFor="approvalNumber">Approval number</Label>
              <Input id="approvalNumber" name="approvalNumber" defaultValue={ethics?.approvalNumber ?? ""} />
            </div>
            <div>
              <Label htmlFor="approvalDate">Approval date</Label>
              <Input id="approvalDate" name="approvalDate" type="date" defaultValue={ethics?.approvalDate?.toISOString().slice(0, 10) ?? ""} />
            </div>
            <div>
              <Label htmlFor="expiryDate">Expiry date</Label>
              <Input id="expiryDate" name="expiryDate" type="date" defaultValue={ethics?.expiryDate?.toISOString().slice(0, 10) ?? ""} />
            </div>
            <div className="sm:col-span-3">
              <Label htmlFor="notes">Notes</Label>
              <Textarea id="notes" name="notes" rows={2} defaultValue={ethics?.notes ?? ""} />
            </div>
            <label className="flex items-center gap-2 text-sm text-slate-600">
              <input type="checkbox" name="consentFormOnFile" defaultChecked={ethics?.consentFormOnFile} /> Consent forms on file
            </label>
            <label className="flex items-center gap-2 text-sm text-slate-600">
              <input type="checkbox" name="participantInfoSheetOnFile" defaultChecked={ethics?.participantInfoSheetOnFile} /> Participant information sheet on file
            </label>
            <Button type="submit" size="sm" variant="secondary" className="sm:col-span-3 sm:w-fit">
              Save Ethics Record
            </Button>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Questionnaire Builder</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          {questionnaireItems.length > 0 ? (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[600px] text-xs">
                <thead>
                  <tr className="border-b border-slate-200 text-left text-slate-500">
                    <th className="py-2 pr-3">Construct</th>
                    <th className="py-2 pr-3">Item</th>
                    <th className="py-2 pr-3">Source</th>
                    <th className="py-2 pr-3">Scale</th>
                  </tr>
                </thead>
                <tbody>
                  {questionnaireItems.map((q) => (
                    <tr key={q.id} className="border-b border-slate-100">
                      <td className="py-2 pr-3 font-medium text-navy-950">{q.construct}</td>
                      <td className="py-2 pr-3">{q.item}</td>
                      <td className="py-2 pr-3">{q.source || "—"}</td>
                      <td className="py-2 pr-3">{q.scale}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <EmptyState title="No items yet" />
          )}
          <form action={addQuestionnaireItem} className="grid gap-2 sm:grid-cols-5">
            <input type="hidden" name="projectId" value={activeProjectId} />
            <Input name="construct" placeholder="Construct" required />
            <Input name="item" placeholder="Measurement item" required className="sm:col-span-2" />
            <Input name="source" placeholder="Source (e.g. Davis, 1989)" />
            <Select name="scale" defaultValue="5-point Likert">
              <option>5-point Likert</option>
              <option>7-point Likert</option>
              <option>Custom</option>
            </Select>
            <Button type="submit" size="sm" variant="secondary" className="sm:col-span-5 sm:w-fit">
              Add Item
            </Button>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Data Analysis Assistant</CardTitle>
          <CardDescription>Record results — the assistant clearly separates the statistical result from research interpretation.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          <form action={addAnalysisRecord} className="space-y-2">
            <input type="hidden" name="projectId" value={activeProjectId} />
            <div className="grid gap-2 sm:grid-cols-4">
              <Select name="analysisType" className="sm:col-span-1">
                {ANALYSIS_TYPES.map((t) => (
                  <option key={t} value={t}>
                    {t}
                  </option>
                ))}
              </Select>
              <Textarea name="resultSummary" rows={2} required placeholder="Paste or summarise the statistical result…" className="sm:col-span-3" />
            </div>
            <Button type="submit" size="sm">
              Add Result
            </Button>
          </form>

          <div className="space-y-2">
            {analysisRecords.map((r) => (
              <div key={r.id} className="rounded-lg border border-slate-200 p-3">
                <Badge tone="royal">{r.analysisType}</Badge>
                <p className="mt-1.5 text-xs">
                  <strong className="text-navy-900">Statistical result: </strong>
                  {r.resultSummary}
                </p>
                {r.interpretationNote ? (
                  <p className="mt-1 text-xs text-slate-500">
                    <strong className="text-slate-600">Interpretation guidance: </strong>
                    {r.interpretationNote}
                  </p>
                ) : null}
              </div>
            ))}
          </div>
          <Notice tone="verify">
            Statistical output shown above is exactly what you entered. Interpretation guidance is general methodological
            context, not a claim about your specific findings — your research interpretation remains your own.
          </Notice>
        </CardContent>
      </Card>
    </div>
  );
}

function Header() {
  return (
    <div className="flex items-center gap-3">
      <div className="rounded-lg bg-royal-600/10 p-2.5 text-royal-600">
        <BarChart3 className="h-6 w-6" />
      </div>
      <div>
        <h1 className="font-serif-heading text-2xl font-semibold text-navy-950">Data & Analysis</h1>
        <p className="mt-0.5 text-sm text-slate-500">Data collection tracking, ethics records, instrument design and analysis interpretation.</p>
      </div>
    </div>
  );
}

function TrackerField({ name, label, defaultValue, isText }: { name: string; label: string; defaultValue: string | number; isText?: boolean }) {
  return (
    <div>
      <Label htmlFor={name}>{label}</Label>
      <Input id={name} name={name} type={isText ? "text" : "number"} min={isText ? undefined : 0} defaultValue={defaultValue} />
    </div>
  );
}
